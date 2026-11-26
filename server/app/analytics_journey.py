"""Bounded, consented journey measurements; not an economic receipt ledger."""
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
from uuid import uuid4
from .challenge_rules import BY_ID as DAILY_CHALLENGE_PROBLEMS

DAY=86_400_000
HEARTBEAT=90*60*1000
INTERNAL_SUBJECT='0'*32
CATEGORIES=frozenset({'new_player','existing_player','late_opt_in'})
FLOWS=frozenset({'training','arena','returning'})
STEPS=('match_requested','battle_started','battle_completed','deck_changed','changed_deck_battle_started')
V2_DIMENSIONS={
    'cohort_started':{'category':CATEGORIES},
    'journey_transition':{'step':frozenset(STEPS),'flow':FLOWS,'opponent':frozenset({'human','ai','none'}),'completion':frozenset({'normal','forfeit','none'})},
    'journey_view':{'step':frozenset({'strategy_shown','strategy_confirmed','postbattle_editor','daily_target'}),'flow':FLOWS},
    'offer_viewed':{'surface':frozenset({'shop','season','weekly_event','team_event'})},
    'choice_interaction':{'stage':frozenset({'opened','confirmed'})},
    'cosmetic_previewed':{'scope':frozenset({'player','team'})},
    'cosmetic_equipped':{'scope':frozenset({'player','team'})},
    'reward_delivered':{'source':frozenset({'shop','mission','season','weekly_event','team_event','choice'})},
    'daily_challenge':{'problem':frozenset(DAILY_CHALLENGE_PROBLEMS),
        'stage':frozenset({'started','first_success','replay','failed','cancelled'}),
        'duration':frozenset({'none','0_3s','3_8s','8s_plus'})},
    'measurement_health':{'state':frozenset({'heartbeat','capacity_loss','write_failure'})},
}
SERVER_ONLY=frozenset({'cohort_started','journey_transition','cosmetic_equipped','reward_delivered','daily_challenge','measurement_health'})

def health_event(now_ms,state='heartbeat'):
    return {'id':uuid4().hex,'subject':INTERNAL_SUBJECT,'type':'measurement_health',
            'at_ms':now_ms,'dimensions':{'state':state}}

def bounded(events,now_ms,limit):
    if len(events)<=limit:return events
    # Keep a current loss marker even when the previous marker is evicted.
    # Conservatively invalidate the entire retained window after any eviction.
    return [*events[-(limit-1):],health_event(now_ms,'capacity_loss')]

class JourneyMeasurements:
    def begin_cohort(self,player_id,category):
        if category not in CATEGORIES:raise ValueError('Unknown server cohort')
        return self.record(player_id,'cohort_started',{'category':category},client=False)

    def transition(self,player_id,step,flow,opponent='none',completion='none',*,transition_id,_epoch=None):
        # Internal keyed token cannot expose a match, module or deck identifier.
        token=hashlib.sha256(f'{self._subject(player_id)}:{step}:{transition_id}'.encode()).hexdigest()[:32]
        return self.record(player_id,'journey_transition',{'step':step,'flow':flow,'opponent':opponent,'completion':completion},
            request_id=token,client=False,_epoch=_epoch)

    def _journey_accept(self,events,subject,event_type,dimensions):
        own=[e for e in events if e['subject']==subject]
        cohort=next((e for e in own if e['type']=='cohort_started'),None)
        if event_type=='cohort_started':return cohort is None
        if event_type!='journey_transition':return True
        if cohort is None:return False
        step=dimensions['step'];flow=dimensions['flow']
        previous={e['dimensions']['step'] for e in own if e['type']=='journey_transition' and e['dimensions']['flow']==flow}
        if step in previous:return False
        required={'battle_started':'match_requested','battle_completed':'battle_started',
                  'deck_changed':'battle_completed','changed_deck_battle_started':'deck_changed'}
        return step not in required or required[step] in previous

    def measurement_heartbeat(self):
        now_ms=round(self._now()*1000)
        with self._lock,self._file_lock():
            events=self._retained(self._read(),now_ms)
            recent=next((e for e in reversed(events) if e['type']=='measurement_health' and e['dimensions']['state']=='heartbeat'),None)
            if recent and now_ms-recent['at_ms']<30*60*1000:return False
            additions=[health_event(now_ms)]
            if self._measurement_write_failed:additions.append(health_event(now_ms,'write_failure'))
            try:self._write(bounded([*events,*additions],now_ms,20_000))
            except Exception:
                self._measurement_write_failed=True
                raise
            self._measurement_write_failed=False
        return True

    def aggregate_snapshot(self):
        # PG uses the same transaction/row lock implementation. No JSON mirror
        # is read by this method when the service is backed by PostgreSQL.
        now_ms=round(self._now()*1000)
        with self._lock,self._file_lock():
            events=self._retained(self._read(),now_ms)
            return aggregate_journeys(events,now_ms=now_ms)

def covered(events,start,end,now_ms):
    if start<now_ms-30*DAY or end>now_ms:return False
    if any(e['type']=='measurement_health' and e['dimensions']['state']!='heartbeat' for e in events):return False
    times=sorted(e['at_ms'] for e in events if e['type']=='measurement_health' and e['dimensions']['state']=='heartbeat')
    if not times:return False
    before=[t for t in times if t<=start]
    after=[t for t in times if t>=end]
    if not before or not after:return False
    points=[before[-1],*(t for t in times if start<t<end),after[0]]
    return all(b-a<=HEARTBEAT for a,b in zip(points,points[1:]))

def private_fraction(numerator,denominator):
    # Both the small numerator and its complement are protected, including 0.
    if min(numerator,denominator-numerator)<5:
        return {'status':'suppressed','eligible':None,'returned':None,'rate':None}
    return {'status':'measured','eligible':denominator,'returned':numerator,'rate':numerator/denominator}

def aggregate_journeys(events,*,now_ms):
    # Validate using the shared strict schema before calling this routine.
    events=[e for e in events if now_ms-30*DAY<=e['at_ms']<=now_ms]
    by_subject=defaultdict(list)
    for index,e in enumerate(events):
        if e['subject']!=INTERNAL_SUBJECT:by_subject[e['subject']].append((e['at_ms'],index,e))
    groups=defaultdict(list)
    for rows in by_subject.values():
        rows.sort(key=lambda r:(r[0],r[1])) # append order resolves equal clock ticks
        cohorts=[e for _,_,e in rows if e['type']=='cohort_started']
        if len(cohorts)!=1:continue
        cohort=cohorts[0];day=cohort['at_ms']//DAY
        groups[(cohort['dimensions']['category'],day)].append((cohort,rows))
    retention=[];funnels=[]
    for (category,day),members in sorted(groups.items()):
        date=datetime.fromtimestamp(day*DAY/1000,timezone.utc).date().isoformat()
        for n in (1,7,28):
            end=(day+n+1)*DAY
            status='immature' if end>now_ms else 'incomplete_coverage' if not covered(events,day*DAY,end,now_ms) else 'ready'
            row={'category':category,'cohort_utc_day':date,'day':n}
            if status!='ready':row.update(status=status,eligible=None,returned=None,rate=None)
            else:
                returned=sum(any(e['type']=='session_started' and e['at_ms']//DAY==day+n for _,_,e in rows) for _,rows in members)
                row.update(private_fraction(returned,len(members)))
            retention.append(row)
        for flow in sorted(FLOWS):
            eligible=[(cohort,rows) for cohort,rows in members if cohort['at_ms']+DAY<=now_ms]
            coverage=bool(eligible) and all(covered(events,c['at_ms'],c['at_ms']+DAY,now_ms) for c,_ in eligible)
            # First strategy views are presentation signals, not prerequisites
            # fabricated for a player who skipped training. Each flow is separate.
            counts=[0]*len(STEPS)
            for cohort,rows in eligible:
                cursor=0
                for at,_,e in rows:
                    if at<cohort['at_ms'] or at>=cohort['at_ms']+DAY:continue
                    if e['type']=='journey_transition' and e['dimensions']['flow']==flow and cursor<len(STEPS) and e['dimensions']['step']==STEPS[cursor]:
                        counts[cursor]+=1;cursor+=1
            cells=[private_fraction(v,len(eligible)) for v in counts]
            # Also suppress the whole partition if an adjacent step loss is
            # small: published step totals must not reveal a rare drop-off.
            safe=coverage and all(c['status']=='measured' for c in cells) and all(a-b>=5 for a,b in zip([len(eligible),*counts],counts))
            funnels.append({'category':category,'cohort_utc_day':date,'flow':flow,
                'status':'measured' if safe else 'incomplete_coverage' if not coverage else 'suppressed',
                'steps':{step:counts[i] if safe else None for i,step in enumerate(STEPS)},
                'eligible':len(eligible) if safe else None})
    people=set(by_subject)
    loss=any(e['type']=='measurement_health' and e['dimensions']['state']!='heartbeat' for e in events)
    health=sorted(e['at_ms'] for e in events if e['type']=='measurement_health' and e['dimensions']['state']=='heartbeat')
    gaps=bool(health) and (now_ms-health[-1]>HEARTBEAT or any(b-a>HEARTBEAT for a,b in zip(health,health[1:])))
    def disclose(subset):
        return len(subset) if not loss and min(len(subset),len(people-subset))>=5 else None
    interactions={}
    for name,key in (('offer_viewed','surface'),('choice_interaction','stage'),('cosmetic_previewed','scope'),('cosmetic_equipped','scope'),('reward_delivered','source')):
        interactions[name]={value:disclose({e['subject'] for e in events if e['type']==name and e['dimensions'][key]==value})
            for value in sorted(V2_DIMENSIONS[name][key])}
    challenges={}
    for event in events:
        if event['type'] != 'daily_challenge':continue
        data=event['dimensions']
        groups=challenges.setdefault(data['problem'],defaultdict(set))
        groups[data['stage']].add(event['subject'])
        if data['stage'] in {'first_success','replay'}:
            groups[data['duration']].add(event['subject'])
    challenge_report={problem:{key:disclose(subjects) for key,subjects in groups.items()}
                      for problem,groups in challenges.items()}
    contexts={}
    for flow in sorted(FLOWS):
        contexts[flow]={f'{opponent}:{completion}':disclose({e['subject'] for e in events
            if e['type']=='journey_transition' and e['dimensions']['step']=='battle_completed'
            and e['dimensions']['flow']==flow and e['dimensions']['opponent']==opponent and e['dimensions']['completion']==completion})
            for opponent in ('human','ai') for completion in ('normal','forfeit')}
    return {'schema_version':2,'source':'retained_consented_measurements','retention_days':30,
        'minimum_group':5,'utc_exact_day_return':True,'retention':retention,'ordered_24h_funnels':funnels,
        'interaction_unique_players':interactions,'battle_context_unique_players':contexts,
        'daily_challenge_unique_players':challenge_report,
        'coverage':{'status':'degraded' if loss or gaps else 'observed_only' if health else 'unverified',
                    'capacity_or_write_loss':loss,'heartbeat_gap_detected':gaps,
                    'counts_scope':'observed_retained_events_not_complete_population_totals'},
        'raw_subjects_included':False,'no_install_or_population_retention_claim':True}
