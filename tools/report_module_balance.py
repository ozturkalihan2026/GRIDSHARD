"""Arena/level/opponent diagnostics. A simulation is never a human win rate."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import argparse
import json
from pathlib import Path
import statistics
import sys
import re

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'));sys.path.insert(0,str(ROOT/'tools'))
from app.game.engine import BattleEngine
from app.game.models import BattleState,BattleCommand
from app.game.ai import enqueue_ai_actions,should_use_core_power
from app.arena_canon import ARENA_FLOOR_RATINGS,unlocked_module_ids
from app.module_roster import MODULE_SPECS
from recoil_cannon_candidate import candidate_catalog

OUTPUT=ROOT/'docs/planning/module-balance-250-v1.json'
DECKS={3:('laser','pulse_cannon','shield','armor','repair','amplifier'),
       6:('laser','railgun','armor','guardian_dome','reflector','repair'),
       9:('arc_cannon','plasma_mortar','guardian_dome','buffer_shield','cleanser','amplifier')}
SUPPORT=('laser','barrier','repair','emp','cleanser')

def sources():
    files=[Path(__file__),ROOT/'tools/recoil_cannon_candidate.py',ROOT/'server/app/arena_canon.py',
        ROOT/'server/data/arena_progression_v1.json',ROOT/'server/data/module_roster_v2.json']
    files.extend(sorted((ROOT/'server/app/game').glob('*.py')))
    return {str(p.relative_to(ROOT)).replace('\\','/'):sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in files}

def matrix():
    for arena in (3,6,9):
        allowed=set(unlocked_module_ids(ARENA_FLOOR_RATINGS[arena-1]))
        if not set(DECKS[arena]+SUPPORT)<=allowed:raise ValueError('Arena-illegal diagnostic deck')
        for delta in (-2,0,2):
            for side in ('a','b'):
                for card in ('recoil_cannon','pulse_cannon'):
                    yield {'arena':arena,'level_delta':delta,'own_level':6,'side':side,'card_id':card}

def simulate(case):
    own=case['side'];other='b' if own=='a' else 'a'
    identity=f"balance250-A{case['arena']}-D{case['level_delta']}-{own}"
    e=BattleEngine(BattleState(battle_id=identity))
    decks={own:(case['card_id'],*SUPPORT),other:DECKS[case['arena']]}
    for side in ('a','b'):
        p=e.add_player(side);p.core_type='core_resonance';p.core_level=6
        level=6 if side==own else 6-case['level_delta']
        e.state.player_upgrade_levels[side]={m:level-1 for m in decks[side]}
        e.set_battle_pool(side,decks[side]);e.grant_module(side,side+'-core','core');e.set_initial_active_module(side,side+'-core',2,1)
    e.start();cursor=0;placed=0
    for _ in range(9000):
        if e.state.tick%5==0:
            for side,enemy in (('a','b'),('b','a')):
                if should_use_core_power(e.state.players[side],e.state.players[enemy]):
                    e.enqueue_command(BattleCommand(side,'use_core_power',{'request_id':f'{side}:{e.state.tick}'}))
                enqueue_ai_actions(e,side,enemy)
        e.step()
        placed+=sum(ev.type=='module_placed' and ev.data.get('player_id')==own and ev.data.get('definition_id')==case['card_id'] for ev in e.state.events[cursor:])
        cursor=len(e.state.events)
        if e.state.status.value=='finished':break
    finished=e.state.status.value=='finished'
    outcome='censored' if not finished else 'draw' if e.state.is_draw else 'win' if e.state.winner_player_id==own else 'loss'
    return {**case,'observation_id':sha256(json.dumps(case,sort_keys=True).encode()).hexdigest()[:32],
        'origin':'ai_simulation','selection_context':'prescribed_deck','outcome':outcome,
        'seconds':e.state.elapsed_ms/1000,'deployments':placed}

def summarize(rows):
    groups=defaultdict(list)
    seen=set()
    for row in rows:
        keys={'arena','level_delta','own_level','side','card_id','origin','selection_context','outcome','seconds','deployments','observation_id'}
        if set(row)!=keys or row['origin'] not in {'ai_simulation','manual_pvp'} or row['selection_context'] not in {'prescribed_deck','free_choice'}:
            raise ValueError('Unknown fields or provenance; no identity/free text accepted')
        if not isinstance(row['observation_id'],str) or not re.fullmatch('[a-f0-9]{32}',row['observation_id']) or row['observation_id'] in seen:
            raise ValueError('Invalid or duplicate observation')
        seen.add(row['observation_id'])
        if type(row['arena']) is not int or not 1<=row['arena']<=12 or type(row['level_delta']) is not int or not -14<=row['level_delta']<=14:
            raise ValueError('Invalid arena/level segmentation')
        if row['side'] not in {'a','b'} or row['outcome'] not in {'win','loss','draw','censored'} or row['card_id'] not in {*MODULE_SPECS,'recoil_cannon'}:
            raise ValueError('Invalid card/result')
        if type(row['own_level']) is not int or not 1<=row['own_level']<=15 or type(row['deployments']) is not int or row['deployments']<0 or type(row['seconds']) not in (int,float) or not 0<=row['seconds']<=900:
            raise ValueError('Invalid observation')
        groups[(row['origin'],row['arena'],row['level_delta'],row['card_id'])].append(row)
    result=[]
    for (origin,arena,gap,card),values in sorted(groups.items()):
        n=len(values);censored=sum(v['outcome']=='censored' for v in values)
        wins=sum(v['outcome']=='win' for v in values)
        result.append({'origin':origin,'arena':arena,'level_delta':gap,'card_id':card,'samples':n,
            'wins':wins,'censored':censored,'observed_win_fraction':wins/n,'finished_only_win_fraction':wins/(n-censored) if n>censored else None,
            'small_sample':n<20,'statistical_population_claim':False,'human_win_rate':None if origin=='ai_simulation' or n<20 else wins/n,
            'selection_rate':None,'selection_note':'No all-player opportunity denominator; prescribed picks cannot estimate popularity',
            'median_seconds':statistics.median(v['seconds'] for v in values),'deployments':sum(v['deployments'] for v in values)})
    return result

def build(rows):
    return {'schema_version':1,'release':'2.5.0','release_accepted':False,'production_changed':False,
        'source_hashes':sources(),'protocol':{'arenas':[3,6,9],'own_level':6,'own_minus_opponent_levels':[-2,0,2],
            'core_levels':[6,6],'max_seconds':900,'sides':['a','b'],'controlled_pair_seed':True,'normal_current_bonus':'100/50 immediate, unchanged',
            'interpretation':'Fixed AI policies and prescribed decks; no population pick rate or human causal power claim'},
        'matches':rows,'summary':summarize(rows),'manual_pvp_status':'recorded' if any(r['origin']=='manual_pvp' for r in rows) else 'no_data',
        'counterplay_evidence':['recoil-cannon-counterplay-review.md','recoil-cannon-balance-v2.md','long-battle-investigation.md'],
        'remaining_gate':'Manual PvP counterplay and final native acceptance; no auto-admission'}

def validate(report):
    if report.get('release_accepted') is not False or report.get('production_changed') is not False:raise ValueError('Diagnostics cannot approve a release')
    if report['source_hashes']!=sources():raise ValueError('Stale diagnostic sources')
    if report['summary']!=summarize(report['matches']):raise ValueError('Altered aggregate')
    actual=[{k:r[k] for k in ('arena','level_delta','own_level','side','card_id')} for r in report['matches'] if r['origin']=='ai_simulation']
    if actual!=list(matrix()):raise ValueError('Incomplete or duplicated arena/level matrix')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write',action='store_true');args=p.parse_args()
    if args.write:
        rows=[];before=deepcopy(MODULE_SPECS)
        with candidate_catalog():
            for case in matrix():
                rows.append(simulate(case));print(f"{len(rows)}/36 A{case['arena']} gap{case['level_delta']} {case['card_id']}",flush=True)
        if before!=MODULE_SPECS:raise ValueError('Candidate leaked into the live roster')
        report=build(rows);validate(report);OUTPUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    else:
        report=json.loads(OUTPUT.read_text(encoding='utf-8'));validate(report)
    print(json.dumps({'matches':len(report['matches']),'manual_pvp_status':report['manual_pvp_status'],'release_accepted':False}))
