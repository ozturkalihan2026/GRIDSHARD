"""Targeted AI diagnostics for unresolved CARD-01 balance questions; no admission."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import itertools
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'));sys.path.insert(0,str(ROOT/'tools'))
from app.game.ai import enqueue_ai_actions,should_use_core_power
from app.game.engine import BattleEngine,INACTIVITY_FORFEIT_MS
from app.game.models import BattleState,BattleCommand,ModuleStatus
from app.game.talents import TALENT_LEVELS,talent_cost
from app.meta_progression import rarity_upgrade_cost
from app.module_roster import MODULE_SPECS
from balance_recoil_cannon import SUPPORTS,DECKS,CORES,rarity
from recoil_cannon_candidate import candidate_catalog

OUTPUT=ROOT/'docs/planning/recoil-cannon-counterplay-v1.json'
SOURCES=('tools/recoil_counterplay_review.py','tools/recoil_cannon_candidate.py',
         'tools/balance_recoil_cannon.py','tools/probe_main_roster_v2.py',
         'server/app/meta_progression.py','server/data/module_roster_v2.json','server/data/module_talents_v7.json')
SOURCES=(*SOURCES,*(str(p.relative_to(ROOT)).replace('\\','/') for p in sorted((ROOT/'server/app/game').glob('*.py'))))


def matrix():
    rows=[]
    def add(axis,support='control',counter='pierce',side='a',level=15,core=CORES[0],
            core_path=None,signature=None,slot='recoil_cannon',replacement=None,afk=True,full=False):
        rows.append(dict(axis=axis,support=support,counter=counter,side=side,level=level,core=core,
            core_path=core_path,signature=signature,slot=slot,replacement=replacement,afk=afk,full=full))
    for support,counter,side in itertools.product(('no-repair','repair-reflection','repair-protection'),('pierce','repeat'),('a','b')):
        for slot in ('recoil_cannon','pulse_cannon','railgun'):
            add('closure',support,counter,side,slot=slot)
        add('afk-control',support,counter,side,afk=False)
        for replacement in ('railgun','missile_launcher'):
            add('deck-answer',support,counter,side,replacement=replacement)
    for support,counter,level,side,signature in itertools.product(
            ('control','no-repair','repair-protection'),('pierce','repeat'),(9,15),('a','b'),('power','resilience')):
        add('signature',support,counter,side,level,signature=signature,full=True)
    for core,path,side,signature in itertools.product(CORES,('energy','charge'),('a','b'),('power','resilience')):
        add('core-extremes',side=side,core=core,core_path=path,signature=signature,full=True)
    return rows


def picks(key,level,enabled):
    return {str(i):'power' for i,threshold in enumerate(TALENT_LEVELS[rarity(key)]) if enabled and level>=threshold}


def ledger(deck,levels,selections):
    result=dict(circuit_credits=0,flux=0,bound_fragments={})
    for key in deck:
        upgrade=[rarity_upgrade_cost(rarity(key),i) for i in range(levels[key]-1)]
        result['circuit_credits']+=sum(c['circuit_credits'] for c in upgrade)
        result['flux']+=sum(c['flux_shards'] for c in upgrade)
        result['bound_fragments'][key]=sum(c['shards'] for c in upgrade)
        for tier in selections[key]:
            cost=talent_cost(rarity(key),int(tier))
            result['circuit_credits']+=cost['circuit_credits_cost'];result['flux']+=cost['flux_cost']
    return result


def run(case):
    side=case['side'];enemy='b' if side=='a' else 'a'
    support=list(SUPPORTS[case['support']])
    if case['replacement']:
        removed={'no-repair':'armor','repair-reflection':'reflector','repair-protection':'guardian_dome'}[case['support']]
        support[support.index(removed)]=case['replacement']
    decks={side:(case['slot'],*support),enemy:DECKS[case['counter']]}
    cores={side:case['core'],enemy:CORES[(CORES.index(case['core'])+3)%len(CORES)]}
    # Paired variants share placement seed/ID. Recoil vs old card IDs still
    # legitimately influence the normal placement hash and downstream AI.
    seed=f"counterplay-v1-{case['support']}-{case['counter']}-{case['side']}-{case['level']}-{case['core']}-{case['core_path']}"
    e=BattleEngine(BattleState(battle_id=seed),inactivity_forfeit_ms=INACTIVITY_FORFEIT_MS if case['afk'] else None)
    ledgers={};selected={}
    for owner in ('a','b'):
        p=e.add_player(owner);p.core_type=cores[owner];p.core_level=case['level']
        if case['core_path']:
            p.core_skills=tuple(f'{i}_{case["core_path"]}' for i in range(3))
        levels={key:case['level'] for key in decks[owner]}
        selected[owner]={key:picks(key,case['level'],case['full']) for key in decks[owner]}
        if owner==side and case['signature']:
            selected[owner][case['slot']]['1']=case['signature']
        e.state.player_upgrade_levels[owner]={key:level-1 for key,level in levels.items()}
        e.state.player_module_talents[owner]=selected[owner]
        ledgers[owner]=ledger(decks[owner],levels,selected[owner])
        e.set_battle_pool(owner,decks[owner]);e.grant_module(owner,owner+'-core','core');e.set_initial_active_module(owner,owner+'-core',2,1)
    e.start();cursor=0;samples=[];total=Counter();tail=Counter();targets=Counter();core_changed={'a':0,'b':0}
    old_core={s:p.modules[s+'-core'].hp for s,p in e.state.players.items()}
    candidate_ids=set();instance_damage=Counter();instance_shots=Counter();life=[];births={}
    def owner_of_unit(owner,identity):return e.state.players[owner].modules.get(identity)
    for _ in range(9000):
        if e.state.tick%5==0:
            for owner,other in (('a','b'),('b','a')):
                if should_use_core_power(e.state.players[owner],e.state.players[other]):
                    e.enqueue_command(BattleCommand(owner,'use_core_power',{'request_id':f'{owner}:{e.state.tick}'}))
                enqueue_ai_actions(e,owner,other)
        e.step()
        for event in e.state.events[cursor:]:
            d=event.data;updates=Counter()
            if event.type=='module_placed' and d['player_id']==side and d['definition_id']==case['slot']:
                candidate_ids.add(d['module_id']);births[d['module_id']]=event.at_ms
            if event.type=='attack_performed':
                updates['all_shots']=1
                target=owner_of_unit(d['target_player_id'],d['target_module_id'])
                if event.at_ms>=600000 and target:targets[target.definition.id]+=d['damage']
                if d['attacker_player_id']==side and d['attacker_module_id'] in candidate_ids:
                    updates['slot_shots']=1;updates['slot_damage']=d['damage']
                    instance_shots[d['attacker_module_id']]+=1;instance_damage[d['attacker_module_id']]+=d['damage']
            if event.type=='module_damaged':
                target=owner_of_unit(d['player_id'],d['module_id'])
                if target and target.definition.id=='core':updates['core_damage']+=d['damage']
            if event.type=='module_recoil' and d['player_id']==side:
                updates['self_hp_spent']+=d['hp_loss'];updates['floor_shots']+=d['hp_after']==1
                updates['zero_cost_shots']+=d['hp_loss']==0
                if d['hp_after']<1 or d['counts_as_enemy_damage'] is not False:raise ValueError('Own HP contract failed')
            if event.type=='module_repaired':
                updates['all_repairs']+=d['repair']
                if d['player_id']==side and d['module_id'] in candidate_ids:updates['slot_repair_received']+=d['repair']
            if event.type=='module_destroyed':
                updates['all_deaths']=1
                if d['player_id']==side and d['module_id'] in candidate_ids:
                    updates['slot_deaths']=1;life.append((event.at_ms-births[d['module_id']])/1000)
            total.update(updates)
            if event.at_ms>=600000:tail.update(updates)
        cursor=len(e.state.events)
        for owner,p in e.state.players.items():
            hp=p.modules[owner+'-core'].hp
            if hp!=old_core[owner]:core_changed[owner]=e.state.elapsed_ms;old_core[owner]=hp
        if e.state.elapsed_ms%60000==0 or e.state.status.value=='finished':
            samples.append(dict(at_ms=e.state.elapsed_ms,core_hp=dict(old_core),
                active={s:dict(Counter(u.definition.id for u in p.modules.values() if u.status==ModuleStatus.ACTIVE)) for s,p in e.state.players.items()},
                total=dict(total)))
        if e.state.status.value=='finished':break
    return dict(case=case,decks=decks,module_costs=ledgers,selected=selected,
        core_skills={s:list(p.core_skills) for s,p in e.state.players.items()},
        finished=e.state.status.value=='finished',reason=e.state.finish_reason,winner=e.state.winner_player_id,
        slot_won=e.state.winner_player_id==side,seconds=e.state.elapsed_ms/1000,
        total=dict(total),tail_from_600s=dict(tail),tail_damage_targets=dict(targets),
        core_hp=dict(old_core),core_unchanged_seconds={s:(e.state.elapsed_ms-t)/1000 for s,t in core_changed.items()},
        slot_deployments=len(candidate_ids),slot_destroyed_life_seconds=life,
        damage_per_slot_instance=dict(instance_damage),shots_per_slot_instance=dict(instance_shots),samples=samples)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true');parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    if args.limit is not None and (args.limit<1 or args.write):parser.error('limit must be positive and cannot write durable evidence')
    original=deepcopy(MODULE_SPECS);cases=matrix();rows=[]
    if args.limit:cases=cases[:args.limit]
    with candidate_catalog():
        for index,case in enumerate(cases):
            rows.append(run(case))
            if (index+1)%8==0:print(f'{index+1}/{len(cases)} matches complete',flush=True)
    if MODULE_SPECS!=original:raise ValueError('Production roster changed')
    report=dict(schema_version=1,release='2.5.0',release_accepted=False,human_win_rate=False,
        protocol='Fixed AI, shared paired seed, 900s observation ceiling; no artificial battle finish. AFK rule on except explicit control. Synthetic fully owned profiles, not a time-to-earn claim. Core upgrade/skill costs common to each signature pair are excluded from the module ledger.',
        source_hashes={p:hashlib.sha256((ROOT/p).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in SOURCES},matches=rows)
    destination=OUTPUT if args.write else ROOT/'qa_reports/card01-counterplay-smoke.json'
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(matches=len(rows),finished=sum(r['finished'] for r in rows),axes=dict(Counter(r['case']['axis'] for r in rows)))),flush=True)


if __name__=='__main__':main()
