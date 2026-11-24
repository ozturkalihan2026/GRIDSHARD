"""Offline paired full-engine balance matrix; never admits a production card.

Run from the repository root: python tools/balance_recoil_cannon.py --write
AI results are diagnostics, not human win rates or a release approval.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import itertools
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
sys.path.insert(0, str(ROOT / 'tools'))
from app.game.ai import enqueue_ai_actions, should_use_core_power
from app.game.engine import BattleEngine
from app.game.models import BattleCommand, BattleState
from app.game.recoil_cannon import IDENTITY, stats
from app.game.talents import talent_cost
from app.meta_progression import rarity_upgrade_cost
from app.module_roster import MODULE_SPECS
from probe_main_roster_v2 import CORES, DECKS
from recoil_cannon_candidate import candidate_catalog

OUTPUT = ROOT / 'docs/planning/recoil-cannon-balance-v2.json'
SUPPORTS = {
    'control': ('laser', 'barrier', 'repair', 'emp', 'cleanser'),
    'no-repair': ('laser', 'barrier', 'armor', 'emp', 'cleanser'),
    'repair-protection': ('repair', 'barrier', 'guardian_dome', 'buffer_shield', 'cleanser'),
    'haste-amplifier': ('laser', 'repair', 'speed_relay', 'amplifier', 'barrier'),
    'repair-reflection': ('laser', 'repair', 'reflector', 'armor', 'barrier'),
}
SOURCES = (
    'tools/balance_recoil_cannon.py', 'tools/recoil_cannon_candidate.py', 'tools/probe_main_roster_v2.py',
    'server/app/game/recoil_cannon.py', 'server/app/game/battle_actions_v2.py',
    'server/app/game/engine.py', 'server/app/game/ai.py',
    'server/app/game/module_talents_v3.py', 'server/app/game/module_effects_v7.py',
    'server/app/game/core_actions_v5.py', 'server/app/game/pressure_current.py',
    'server/app/meta_progression.py', 'server/app/game/talents.py',
    'server/data/module_roster_v2.json', 'server/data/module_talents_v7.json',
    'docs/planning/free-economy-250-report.json',
)


def rarity(key):
    return 'rare' if key == IDENTITY else MODULE_SPECS[key]['rarity']


def funded_levels(deck, credits, pieces):
    """One shared earned-credit wallet, item-bound fragments, no paid shortcut.

    Synthetic stock by rarity is a sensitivity input, not a drop-rate promise.
    Core level is fixed separately on both sides and excluded from this wallet.
    """
    levels = {key: 1 for key in deck}
    stock = {key: pieces[rarity(key)] for key in deck}
    initial = credits
    while True:
        changed = False
        for key in deck:
            if levels[key] == 15:
                continue
            cost = rarity_upgrade_cost(rarity(key), levels[key] - 1)
            if cost['flux_shards'] or cost['circuit_credits'] > credits or cost['shards'] > stock[key]:
                continue
            credits -= cost['circuit_credits']
            stock[key] -= cost['shards']
            levels[key] += 1
            changed = True
        if not changed:
            break
    return dict(levels=levels, initial_credits=initial, spent_credits=initial-credits,
                remaining_credits=credits, initial_fragments={k: pieces[rarity(k)] for k in deck},
                remaining_fragments=stock, flux_spent=0, talent_spend=0)


def cases(seeds):
    rows = []
    def add(axis, label, level=15, core=CORES[0], counter='pierce', support='control',
            picks=None, seed=0, budget=None):
        for side in ('a', 'b'):
            rows.append(dict(axis=axis, label=label, level=level, core=core, counter=counter,
                             support=support, picks=picks or {}, seed=seed, slot_side=side, budget=budget))
    for core, level, seed in itertools.product(CORES, (1, 15), range(seeds)):
        add('cores', f'{core}/L{level}', level=level, core=core, seed=seed)
    for support, counter, seed in itertools.product(SUPPORTS, ('starter', 'pierce', 'repeat', 'control'), range(seeds)):
        add('synergies', f'{support}/{counter}', support=support, counter=counter, seed=seed)
    for choices, counter in itertools.product(itertools.product(('power', 'resilience'), repeat=4), ('pierce', 'repeat')):
        picks = dict(zip(map(str, range(4)), choices))
        add('talents', ''.join('P' if p == 'power' else 'R' for p in choices)+'/'+counter,
            picks=picks, counter=counter)
    # Actual 28-day ECON-01 credit expectations; fragment stock is explicitly synthetic.
    economy = json.loads((ROOT/'docs/planning/free-economy-250-report.json').read_text(encoding='utf-8'))
    credits_by_profile = {row['id']: int(row['candidate']['total_expected']['circuit_credits'])
                          for row in economy['scenarios'] if row['days'] == 28}
    for profile, common, rare in (('login_only', 24, 12), ('casual_2', 72, 36), ('regular_4', 144, 72)):
        credits = credits_by_profile[profile]
        for counter in ('starter', 'pierce', 'control'):
            add('budget', str(credits)+'/'+counter, level=4, counter=counter,
                budget=dict(profile=profile, credits=credits, pieces={'common': common, 'rare': rare, 'epic': 0, 'legendary': 0}))
    return rows


def run_case(case, slot):
    """Identical opponent/core/AI/seed pair, with only one tested deck slot changed."""
    slot_side = case['slot_side']; enemy = 'b' if slot_side == 'a' else 'a'
    decks = {slot_side: (slot, *SUPPORTS[case['support']]), enemy: DECKS[case['counter']]}
    # Keep the tested core attached to its deck when swapping board sides.
    cores = {slot_side: case['core'], enemy: CORES[(CORES.index(case['core'])+3) % len(CORES)]}
    battle_id = f"card01-v2-{case['axis']}-{case['label']}-{case['seed']}-{slot_side}"
    engine = BattleEngine(BattleState(battle_id=battle_id))
    budgets = {}
    for side in ('a', 'b'):
        deck = decks[side]; player = engine.add_player(side)
        player.core_type = cores[side]; player.core_level = case['level']
        if case['budget']:
            budgets[side] = funded_levels(deck, case['budget']['credits'], case['budget']['pieces'])
            levels = budgets[side]['levels']
        else:
            levels = {key: case['level'] for key in deck}
        engine.state.player_upgrade_levels[side] = {key: value-1 for key, value in levels.items()}
        # Only the tested slot gets the selected talents. Supports/opponent remain unchanged.
        if side == slot_side and case['picks']:
            engine.state.player_module_talents[side] = {slot: dict(case['picks'])}
        engine.set_battle_pool(side, deck)
        engine.grant_module(side, side+'-core', 'core')
        engine.set_initial_active_module(side, side+'-core', 2, 1)
    engine.start()
    cursor = 0; instances = set(); counts = Counter(); hp_floor_violations = 0
    raw = damage = own_loss = repaired = 0; deaths = 0; births = {}; life_seconds = []
    for _ in range(9000):
        if engine.state.tick % 5 == 0:
            for side, opponent in (('a', 'b'), ('b', 'a')):
                if should_use_core_power(engine.state.players[side], engine.state.players[opponent]):
                    engine.enqueue_command(BattleCommand(side, 'use_core_power', {'request_id': f'{side}:{engine.state.tick}'}))
                enqueue_ai_actions(engine, side, opponent)
        engine.step()
        for event in engine.state.events[cursor:]:
            d = event.data
            if event.type == 'module_placed' and d['player_id'] == slot_side and d['definition_id'] == slot:
                instances.add(d['module_id']); births[d['module_id']] = event.at_ms
            if event.type == 'attack_performed' and d['attacker_player_id'] == slot_side and d['attacker_module_id'] in instances:
                counts['shots'] += 1; raw += d['raw_damage']; damage += d['damage']
                counts['zero_damage_shots'] += d['damage'] == 0
            if event.type == 'module_recoil' and d['player_id'] == slot_side:
                counts['recoil_events'] += 1; own_loss += d['hp_loss']
                counts['floor_shots'] += d['hp_after'] == 1
                counts['zero_cost_shots'] += d['hp_loss'] == 0
                hp_floor_violations += d['hp_after'] < 1 or d['counts_as_enemy_damage'] is not False
            if event.type == 'module_repaired' and d['player_id'] == slot_side and d['module_id'] in instances:
                repaired += d['repair']
            if event.type == 'module_destroyed' and d['player_id'] == slot_side and d['module_id'] in instances:
                deaths += 1; life_seconds.append((event.at_ms-births[d['module_id']])/1000)
        cursor = len(engine.state.events)
        if engine.state.status.value == 'finished':
            break
    selected_rarity = rarity(slot)
    talent_price = {unit: sum(talent_cost(selected_rarity, int(t))[unit] for t in case['picks'])
                    for unit in ('circuit_credits_cost', 'flux_cost')}
    return dict(slot=slot, winner=engine.state.winner_player_id, slot_won=engine.state.winner_player_id == slot_side,
                finished=engine.state.status.value == 'finished', seconds=engine.state.elapsed_ms/1000,
                deployed=len(instances), deaths=deaths,
                median_destroyed_life_seconds=statistics.median(life_seconds) if life_seconds else None,
                shots=counts['shots'], zero_damage_shots=counts['zero_damage_shots'], raw_damage=raw, actual_damage=damage,
                recoil_events=counts['recoil_events'], self_hp_spent=own_loss, repair_received=repaired,
                floor_shots=counts['floor_shots'], zero_cost_shots=counts['zero_cost_shots'],
                hp_floor_violations=hp_floor_violations,
                total_current={s: p.total_circuit_credits_earned for s, p in engine.state.players.items()},
                damage_current={s: p.damage_current_earned for s, p in engine.state.players.items()},
                budgets=budgets, talent_cost=talent_price)


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups['all'].append(row)
        groups[row['case']['axis']].append(row)
        groups[row['case']['axis']+':'+row['case']['label']].append(row)
    result = {}
    for key, values in sorted(groups.items()):
        candidates = [v['candidate'] for v in values]; refs = [v['reference'] for v in values]
        result[key] = dict(pairs=len(values), candidate_wins=sum(v['slot_won'] for v in candidates),
            reference_wins=sum(v['slot_won'] for v in refs),
            changed_results=sum(a['winner'] != b['winner'] for a, b in zip(candidates, refs)),
            candidate_timeouts=sum(not v['finished'] for v in candidates), reference_timeouts=sum(not v['finished'] for v in refs),
            candidate_median_seconds=statistics.median(v['seconds'] for v in candidates),
            reference_median_seconds=statistics.median(v['seconds'] for v in refs),
            candidate_max_seconds=max(v['seconds'] for v in candidates),
            candidate_shots=sum(v['shots'] for v in candidates),
            candidate_deployments=sum(v['deployed'] for v in candidates),
            candidate_deaths=sum(v['deaths'] for v in candidates),
            candidate_hp_spent=sum(v['self_hp_spent'] for v in candidates),
            candidate_repair=sum(v['repair_received'] for v in candidates),
            candidate_floor_shots=sum(v['floor_shots'] for v in candidates),
            hp_floor_violations=sum(v['hp_floor_violations'] for v in candidates))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Write the durable report')
    parser.add_argument('--seeds', type=int, choices=range(1, 5), default=2)
    parser.add_argument('--limit', type=int, help='Smoke run only; cannot overwrite the durable report')
    args = parser.parse_args()
    if args.limit is not None and (args.limit < 1 or args.write):
        parser.error('--limit must be positive and cannot be used with --write')
    matrix = cases(args.seeds)
    if args.limit:
        matrix = matrix[:args.limit]
    before = deepcopy(MODULE_SPECS); rows = []
    with candidate_catalog():
        for index, case in enumerate(matrix):
            # Pulse is a simpler common direct-attack reference, not an assumed equal-power card.
            rows.append(dict(case=case, candidate=run_case(case, IDENTITY), reference=run_case(case, 'pulse_cannon')))
            if (index+1) % 10 == 0:
                print(f'{index+1}/{len(matrix)} paired cases complete', flush=True)
    if before != MODULE_SPECS:
        raise RuntimeError('Offline diagnostic modified the runtime roster')
    from app.game.catalog import BASIC_MODULE_DEFINITIONS
    from app.game.battle_pool import PLAYER_SELECTABLE_MODULE_IDS
    if IDENTITY in BASIC_MODULE_DEFINITIONS or IDENTITY in PLAYER_SELECTABLE_MODULE_IDS:
        raise RuntimeError('Candidate registry was not restored')
    report = dict(schema_version=2, release='2.5.0', planning_only=True, production_changed=False,
        release_accepted=False, seed_count=args.seeds, matches=len(rows)*2,
        protocol=dict(tick_ms=100, decision_every_ticks=5, max_seconds=900,
            cores='Seven core identities; no core skills purchased. Same assignment retained on side swap.',
            talents='All sixteen candidate-slot branches at level15; same IDs on Pulse. Other modules have no purchased talents.',
            budget='Shared per-deck earned-credit wallet and item-bound synthetic fragments. Core level4 fixed/excluded; no talents, Akı or real money spent.',
            pairing='Same battle ID/core/opponent/seed/side. Card-ID hash and AI choices may change placements; these are not identical boards.',
            limitation='Fixed AI diagnostic, not human win rate. Credits are ECON-01 expected income, not guaranteed. Fragment inputs are stress scenarios, not forecast.'),
        candidate_stats=[stats(level-1) for level in (1, 15)],
        talent_stats=[dict(picks=dict(zip(map(str, range(4)), p)), **stats(14, dict(zip(map(str, range(4)), p))))
                      for p in itertools.product(('power', 'resilience'), repeat=4)],
        source_hashes={p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in SOURCES},
        summary=summarize(rows), pairs=rows)
    if args.write:
        OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    else:
        path = ROOT/'qa_reports/card01-balance-v2-smoke.json'
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report['summary']['all'], ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
