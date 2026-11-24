from copy import deepcopy
import json
import pytest
from app.analytics_journey import aggregate_journeys,health_event,DAY,private_fraction
from app.product_analytics import ProductAnalyticsService,ProductAnalyticsError,validate_product_events
from test_postgres_product_analytics import _Pool
from app.postgres_product_analytics import PostgresProductAnalyticsService

START=1_800_057_600_000//DAY*DAY

def event(subject,kind,at,dimensions):
    if kind=='journey_transition':dimensions={'completion':'none',**dimensions}
    return {'id':f'{at:032x}'[-32:],'subject':f'{subject:032x}','type':kind,'at_ms':at,'dimensions':dimensions}

def measured(days=30,returned=6):
    events=[health_event(START+i*3_600_000) for i in range(days*24+1)]
    for i in range(1,13):
        events.append(event(i,'cohort_started',START+1000,{'category':'new_player'}))
        if i<=returned:
            for n in (1,7,28):events.append(event(i,'session_started',START+n*DAY+1000,{}))
    return events

def test_mature_exact_utc_d1_d7_d28_and_complementary_suppression():
    report=aggregate_journeys(measured(),now_ms=START+29*DAY)
    assert [(r['day'],r['eligible'],r['returned']) for r in report['retention']]==[(1,12,6),(7,12,6),(28,12,6)]
    assert 'subject"' not in json.dumps(report)
    for returned in (0,1,4,8,12):
        report=aggregate_journeys(measured(returned=returned),now_ms=START+29*DAY)
        assert all(r['status']=='suppressed' and r['eligible'] is None and r['rate'] is None for r in report['retention'])

def test_immature_days_capacity_loss_downtime_and_expiry_are_not_zero_returns():
    events=measured();now=START+DAY+DAY//2
    report=aggregate_journeys(events,now_ms=now)
    assert all(r['status']=='immature' for r in report['retention'])
    events.append(health_event(START+DAY,'capacity_loss'))
    assert all(r['status']=='incomplete_coverage' for r in aggregate_journeys(events,now_ms=START+29*DAY)['retention'])
    events=[e for e in measured() if not (e['type']=='measurement_health' and START+DAY<e['at_ms']<START+2*DAY)]
    assert all(r['status']=='incomplete_coverage' for r in aggregate_journeys(events,now_ms=START+29*DAY)['retention'])
    assert aggregate_journeys(measured(),now_ms=START+31*DAY)['retention']==[]

def test_separate_categories_and_no_guessing_a_cohort_from_old_sessions():
    events=measured()
    events.append(event(99,'session_started',START+1000,{}))
    for e in events:
        if e['type']=='cohort_started':e['dimensions']['category']='late_opt_in'
    rows=aggregate_journeys(events,now_ms=START+29*DAY)['retention']
    assert {r['category'] for r in rows}=={'late_opt_in'}

def test_ordered_24h_flow_dedup_and_small_dropoffs():
    events=[health_event(START+i*3_600_000) for i in range(49)]
    steps=('match_requested','battle_started','battle_completed','deck_changed','changed_deck_battle_started')
    for i in range(1,36):
        events.append(event(i,'cohort_started',START+1000,{'category':'existing_player'}))
        for n,step in enumerate(steps):
            if i<=30-5*n:events.append(event(i,'journey_transition',START+2000+n,{'step':step,'flow':'arena','opponent':'human'}))
    report=aggregate_journeys(events,now_ms=START+2*DAY)
    arena=next(r for r in report['ordered_24h_funnels'] if r['flow']=='arena')
    assert arena['status']=='measured' and list(arena['steps'].values())==[30,25,20,15,10]
    # A duplicate cannot complete a later step; training cannot fill arena gaps.
    events.append(deepcopy(next(e for e in events if e['type']=='journey_transition')));events[-1]['dimensions']['flow']='training'
    arena2=next(r for r in aggregate_journeys(events,now_ms=START+2*DAY)['ordered_24h_funnels'] if r['flow']=='arena')
    assert arena2==arena

@pytest.mark.parametrize('postgres',[False,True])
def test_server_only_single_cohort_transitions_erasure_and_default_off(tmp_path,postgres):
    consent={'p':False};clock=[START/1000]
    args=(tmp_path/'a.json',b'test-only-signing-key',lambda p:consent.get(p,False))
    service=PostgresProductAnalyticsService(_Pool(),*args,now_func=lambda:clock[0]) if postgres else ProductAnalyticsService(*args,now_func=lambda:clock[0])
    assert not service.begin_cohort('p','new_player')
    consent['p']=True
    with pytest.raises(ProductAnalyticsError):service.record('p','cohort_started',{'category':'new_player'})
    assert service.begin_cohort('p','existing_player')
    assert not service.begin_cohort('p','new_player')
    assert not service.transition('p','deck_changed','arena',transition_id='early')
    for step in ('match_requested','battle_started','battle_completed','deck_changed','changed_deck_battle_started'):
        assert service.transition('p',step,'arena',transition_id=step)
        assert not service.transition('p',step,'arena',transition_id='another-request')
    consent['p']=False
    assert not service.record('p','offer_viewed',{'surface':'shop'})
    assert service.erase_player('p')==6
    assert service.events_for('p')==[]
    consent['p']=True
    assert service.begin_cohort('p','late_opt_in')
    assert service.events_for('p')[0]['dimensions']=={'category':'late_opt_in'}
    if postgres:assert not service.path.exists()

def test_capacity_is_bounded_and_visible_and_unknown_fields_fail(tmp_path,monkeypatch):
    from app import product_analytics as m
    monkeypatch.setattr(m,'MAX_EVENTS',40)
    service=ProductAnalyticsService(tmp_path/'a.json',b'key',lambda _:True,now_func=lambda:START/1000)
    for i in range(45):service.record('p','session_started',{})
    events=json.loads(service.path.read_text())['events']
    assert len(events)==40 and any(e['type']=='measurement_health' and e['dimensions']['state']=='capacity_loss' for e in events)
    validate_product_events(events)
    with pytest.raises(ProductAnalyticsError):service.record('p','offer_viewed',{'surface':'shop','offer_id':'secret'})
    with pytest.raises(ProductAnalyticsError):service.record('p','measurement_health',{'state':'heartbeat'})

def test_collection_heartbeat_and_snapshot_use_same_backend_and_no_raw_subjects(tmp_path):
    service=ProductAnalyticsService(tmp_path/'a.json',b'key',lambda _:True,now_func=lambda:START/1000)
    assert service.measurement_heartbeat()
    assert not service.measurement_heartbeat()
    assert service.events_for('p')==[]
    assert '0'*32 not in json.dumps(service.aggregate_snapshot())
    assert private_fraction(6,12)['rate']==.5

def test_queued_pre_erasure_event_cannot_reappear_after_erasure(tmp_path):
    service=ProductAnalyticsService(tmp_path/'a.json',b'key',lambda _:True,now_func=lambda:START/1000)
    service.begin_cohort('p','existing_player');epoch=service._measurement_epoch
    service.erase_player('p')
    assert not service.record('p','cosmetic_equipped',{'scope':'player'},client=False,_epoch=epoch)
    assert service.events_for('p')==[]

def test_interactions_and_game_context_use_small_complement_suppression():
    events=measured()
    for i in range(1,7):
        events.append(event(i,'cosmetic_equipped',START+2000,{'scope':'player'}))
        events.append(event(i,'journey_transition',START+3000,{'step':'battle_completed','flow':'arena','opponent':'human','completion':'normal'}))
    report=aggregate_journeys(events,now_ms=START+29*DAY)
    assert report['interaction_unique_players']['cosmetic_equipped']=={'player':6,'team':None}
    assert report['battle_context_unique_players']['arena']['human:normal']==6
    assert report['battle_context_unique_players']['arena']['ai:normal'] is None

def test_storage_loss_marks_coverage_but_bad_client_fields_cannot_poison_it(tmp_path,monkeypatch):
    service=ProductAnalyticsService(tmp_path/'a.json',b'key',lambda _:True,now_func=lambda:START/1000)
    with pytest.raises(ProductAnalyticsError):service.record('p','offer_viewed',{'email':'bad'})
    assert not service._measurement_write_failed
    with monkeypatch.context() as patch:
        patch.setattr(service,'_read',lambda:(_ for _ in ()).throw(OSError('injected outage')))
        with pytest.raises(OSError):service.record('p','session_started',{})
    assert service._measurement_write_failed
    service.record('p','session_started',{})
    report=service.aggregate_snapshot()
    assert report['coverage']['status']=='degraded' and report['coverage']['capacity_or_write_loss']
