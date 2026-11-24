"""Matched 3s bonus pilots, from existing stalls and from match start. Offline only."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import inspect_long_battles as investigation
from check_long_battle_investigation import key, validate as validate_parent
from current_bonus_rate_candidate import BonusRateCandidate
from app.game.engine import BattleEngine, INACTIVITY_FORFEIT_MS
from app.game.models import BattleState, BattleCommand
from app.game.operations import module_is_present
from app.module_roster import MODULE_SPECS

OUTPUTS = {phase: ROOT / f'docs/planning/current-bonus-rate-{phase}-v1.json' for phase in ('late', 'fresh')}
SOURCES = (*investigation.SOURCES, 'tools/current_bonus_rate_candidate.py', 'tools/probe_current_bonus_rate.py')
DIVERSITY = (('starter', 'burst'), ('pierce', 'chain'), ('repeat', 'control'),
    ('fortress', 'missiles'), ('burst', 'pierce'), ('chain', 'fortress'),
    ('control', 'missiles'), ('repeat', 'starter'))


def source_hashes():
    return {p: hashlib.sha256((ROOT/p).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for p in SOURCES}


def selected_stalls(parent):
    return [r['case'] for r in parent['matches'] if r['arm'] == 'no-combat-current']


def matrix(phase, parent):
    if phase == 'late':
        return [(case, arm) for case in selected_stalls(parent) for arm in ('baseline', 'paced-3s')]
    cases = []
    for source in selected_stalls(parent):
        for level in (1, 9, 15):
            for side in ('a', 'b'):
                cases.append(dict(source, axis='rate-stress', level=level, side=side))
    for index, (left, right) in enumerate(DIVERSITY):
        for level, full in ((1, False), (9, False), (15, False), (15, True)):
            for side in ('a', 'b'):
                cases.append(dict(axis='rate-diversity', left=left, right=right,
                    level=level, side=side, core=investigation.review.CORES[index % 7], full=full,
                    core_path=('energy' if index % 2 == 0 else 'charge') if full else None))
    return [(case, arm) for case in cases for arm in ('baseline', 'paced-3s')]


def decks_and_cores(case):
    review = investigation.review; side = case['side']; other = 'b' if side == 'a' else 'a'
    if case['axis'] == 'rate-diversity':
        decks = {side: review.DECKS[case['left']], other: review.DECKS[case['right']]}
    else:
        decks = {side: (case['slot'], *review.SUPPORTS[case['support']]), other: review.DECKS[case['counter']]}
    cores = {side: case['core'], other: review.CORES[(review.CORES.index(case['core'])+3) % 7]}
    return decks, cores


class Metrics:
    def __init__(self):
        self.counts = {s: Counter() for s in ('a', 'b')}
        self.cards = {s: Counter() for s in ('a', 'b')}
        self.bonus_grants = []; self.first_core_damage = {}; self.board = {s: Counter() for s in ('a', 'b')}

    def event(self, e, kind, d):
        side = d.get('player_id')
        if side in self.counts:
            c = self.counts[side]
            if kind == 'module_placed' and d['definition_id'] != 'core':
                c['deployments'] += 1; self.cards[side][d['definition_id']] += 1
            elif kind == 'module_destroyed':
                c['deaths'] += 1
            elif kind == 'module_repaired':
                c['healing'] += d['repair']
            elif kind == 'core_power_used':
                c['core_uses'] += 1
            elif kind == 'circuit_credits_awarded':
                c['combat_current' if d['reason'] == 'damage_exchange' else 'other_current'] += d['amount']
                if d['reason'] == 'damage_exchange':
                    self.bonus_grants.append(dict(at_ms=e.state.elapsed_ms, side=side, amount=d['amount']))
            elif kind == 'circuit_credits_spent':
                c['current_spent'] += d['amount']
            elif kind == 'module_damaged':
                u = e.state.players[side].modules[d['module_id']]
                if u.definition.id == 'core' and d['damage'] > 0:
                    c['core_damage_received'] += d['damage']
                    self.first_core_damage.setdefault(side, e.state.elapsed_ms)
        if kind == 'attack_performed':
            c = self.counts[d['attacker_player_id']]
            c['attacks'] += 1; c['attack_hp_damage'] += d['damage']

    def sample_board(self, e):
        for side, player in e.state.players.items():
            units = [u for u in player.modules.values() if module_is_present(u) and u.definition.id != 'core']
            c = self.board[side]; c['samples'] += 1; c['live_units_sum'] += len(units)
            c['empty_samples'] += int(not units)
            c['defense_units_sum'] += sum(u.definition.combat_class == 'savunma' for u in units)
            c['attack_units_sum'] += sum(u.definition.combat_class == 'saldırı' for u in units)


def run_fresh(case, arm):
    review = investigation.review; metrics = Metrics()

    class ObservedEngine(BattleEngine):
        def _emit(self, kind, data):
            super()._emit(kind, data); metrics.event(self, kind, data)

        def _apply_passive_circuit_credit_income(self):
            before = {s: p.total_circuit_credits_earned for s, p in self.state.players.items()}
            super()._apply_passive_circuit_credit_income()
            for side, player in self.state.players.items():
                metrics.counts[side]['passive_current'] += player.total_circuit_credits_earned-before[side]

    decks, cores = decks_and_cores(case)
    seed = 'bonus-rate-v1-'+key(case)
    e = ObservedEngine(BattleState(seed), inactivity_forfeit_ms=INACTIVITY_FORFEIT_MS)
    selected = {}; costs = {}; start = perf_counter()
    for side in ('a', 'b'):
        p = e.add_player(side); p.core_type = cores[side]; p.core_level = case['level']
        if case.get('core_path'):
            p.core_skills = tuple(f'{i}_{case["core_path"]}' for i in range(3))
        selected[side] = {k: review.picks(k, case['level'], case['full']) for k in decks[side]}
        e.state.player_module_talents[side] = selected[side]
        levels = {k: case['level'] for k in decks[side]}
        e.state.player_upgrade_levels[side] = {k: v-1 for k, v in levels.items()}
        costs[side] = review.ledger(decks[side], levels, selected[side])
        e.set_battle_pool(side, decks[side]); e.grant_module(side, side+'-core', 'core')
        e.set_initial_active_module(side, side+'-core', 2, 1)
    with BonusRateCandidate(enabled=arm == 'paced-3s') as candidate:
        e.start()
        for _ in range(9000):
            if e.state.tick % 5 == 0:
                for side, enemy in (('a', 'b'), ('b', 'a')):
                    if review.should_use_core_power(e.state.players[side], e.state.players[enemy]):
                        e.enqueue_command(BattleCommand(side, 'use_core_power', {'request_id': f'{side}:{e.state.tick}'}))
                    review.enqueue_ai_actions(e, side, enemy)
            e.step()
            if e.state.tick % 10 == 0:
                metrics.sample_board(e)
            if e.state.status.value == 'finished':
                break
    return dict(case=case, arm=arm, phase='fresh', activation_ms=0, horizon_seconds=900,
        afk_enabled=True, decks=decks, cores=cores, selected=selected, module_costs=costs,
        core_skills={s: list(p.core_skills) for s, p in e.state.players.items()},
        seconds=e.state.elapsed_ms/1000, finished=e.state.status.value == 'finished',
        winner=e.state.winner_player_id, reason=e.state.finish_reason,
        core_hp={s: p.modules[s+'-core'].hp for s, p in e.state.players.items()},
        core_max_hp={s: p.modules[s+'-core'].definition.max_hp for s, p in e.state.players.items()},
        first_core_damage_ms=metrics.first_core_damage, counts=metrics.counts,
        deployment_cards=metrics.cards, board_samples_1s=metrics.board,
        bonus_grants=metrics.bonus_grants, paced_grants=candidate.grants,
        ending_current={s: dict(balance=p.circuit_credits, earned=p.total_circuit_credits_earned,
            spent=p.total_circuit_credits_spent) for s, p in e.state.players.items()},
        runtime_seconds=round(perf_counter()-start, 3))


def run_late(case, arm, expected):
    with BonusRateCandidate(enabled=arm == 'paced-3s', start_ms=600000) as candidate:
        row = investigation.run(case, arm, 900, expected)
    if arm == 'baseline' and not row['baseline_replay_equal']:
        raise ValueError('Late baseline no longer matches original evidence')
    row.update(phase='late', activation_ms=600000, afk_enabled_after600=False, paced_grants=candidate.grants)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=tuple(OUTPUTS), required=True)
    parser.add_argument('--write', action='store_true'); parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    if args.limit is not None and (args.limit < 1 or args.write):
        parser.error('limit must be positive and cannot replace durable evidence')
    parent = json.loads(investigation.OUTPUT.read_text(encoding='utf-8')); validate_parent(parent)
    original = json.loads(investigation.INPUT.read_text(encoding='utf-8'))
    expected = {key(r['case']): r for r in original['matches']}
    cases = matrix(args.phase, parent)
    if args.limit:
        cases = cases[:args.limit]
    hashes = source_hashes(); rows = []; roster = deepcopy(MODULE_SPECS)
    with investigation.review.candidate_catalog():
        for i, (case, arm) in enumerate(cases):
            row = run_late(case, arm, expected[key(case)]) if args.phase == 'late' else run_fresh(case, arm)
            rows.append(row)
            print(f'{i+1}/{len(cases)} {args.phase}/{case["axis"]}/L{case["level"]}/{arm}: '
                f'{row["seconds"]}s {row["reason"]} ({row["runtime_seconds"]}s wall)', flush=True)
    if source_hashes() != hashes or MODULE_SPECS != roster:
        raise ValueError('Sources or production roster changed during pilot')
    report = dict(schema_version=1, phase=args.phase, release_accepted=False, production_rules_changed=False,
        parent_hash=hashlib.sha256(investigation.OUTPUT.read_bytes()).hexdigest(), source_hashes=hashes,
        candidate=dict(interval_ms=3000, first_bonus_immediate=True, max_grant=1,
            attack_threshold=100, defense_threshold=50, passive_interval_ms=3000, starting_current=7,
            cap=12, carry_banks=True, cap_clears_banks=True, quiet_tick_can_pay_earned_banks=True),
        protocol='Fixed AI, paired same seed/decks/levels/resources/core talents. No human win-rate claim. Synthetic owned profiles, not earn-time budgets. Fresh uses live 30s cap-idle AFK throughout; late uses common AFK-off after600s like parent. 900s is censoring, never forced finish. Offline hooks restore; no live admission.',
        matches=rows)
    destination = OUTPUTS[args.phase] if args.write else ROOT / f'qa_reports/bonus-rate-{args.phase}-smoke.json'
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
