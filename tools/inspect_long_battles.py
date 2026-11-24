"""Offline traces and matched ablations of long fights; never changes live rules."""
import argparse
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import recoil_counterplay_review as review
from app.game import battle_actions_v2 as actions, pressure_current
from app.game.combat import select_target
from app.game.engine import BattleEngine
from app.game.models import BattleCommand
from app.game.operations import module_is_present, module_is_operational

INPUT = review.OUTPUT
OUTPUT = ROOT / 'docs/planning/long-battle-investigation-v1.json'
CUTOFF_MS = 600_000
SOURCES = (*review.SOURCES, 'tools/inspect_long_battles.py')


def protocol(original):
    closure = [r for r in original['matches'] if r['case']['axis'] == 'closure']
    selected = []
    for support in ('no-repair', 'repair-reflection', 'repair-protection'):
        for slot in ('recoil_cannon', 'pulse_cannon', 'railgun'):
            selected.append(next(r for r in closure if not r['finished']
                and r['case']['support'] == support and r['case']['slot'] == slot))
    cases = [(r['case'], 'baseline', 900) for r in closure]
    cases += [(r['case'], arm, 900) for r in selected
        for arm in ('no-healing', 'no-combat-current', 'no-rebuild')]
    cases += [(r['case'], 'long-observation', 1800) for r in closure
        if r['case']['support'] == 'no-repair' and r['case']['counter'] == 'pierce'
        and r['case']['side'] == 'a']
    return cases


def source_hashes():
    return {p: hashlib.sha256((ROOT / p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
        for p in SOURCES}


def new_stats():
    return dict(counters=Counter(), deployment_cards=Counter(), damage_targets=Counter(),
        target_categories=Counter(), live_count_ms=Counter(), chosen_target_ms=Counter(),
        selected_switches=Counter(), max_exposed_ms=0)


class Trace:
    def __init__(self):
        self.stats = {w: {s: new_stats() for s in ('a', 'b')} for w in ('all', 'tail')}
        self.previous = {}; self.exposed = Counter(); self.first_core_damage = {}
        self.events_hash = hashlib.sha256(); self.prefix = None; self.samples = []
        self.next_sample = 60_000

    def buckets(self, e, side):
        yield self.stats['all'][side]
        if e.state.elapsed_ms >= CUTOFF_MS:
            yield self.stats['tail'][side]

    def event(self, e, event_type, data):
        if e.state.elapsed_ms < CUTOFF_MS:
            self.events_hash.update(json.dumps((e.state.elapsed_ms, event_type, data),
                sort_keys=True, separators=(',', ':')).encode())
        side = data.get('player_id')
        values = Counter()
        field = None; key = None; amount = None
        if event_type == 'module_placed' and data['definition_id'] != 'core':
            values['deployments'] = 1
            field, key, amount = 'deployment_cards', data['definition_id'], 1
        elif event_type == 'module_destroyed':
            values['deaths'] = 1
        elif event_type == 'module_repaired':
            values['healing'] = data['repair']
        elif event_type == 'circuit_credits_awarded':
            values['combat_current' if data['reason'] == 'damage_exchange' else 'other_current'] = data['amount']
        elif event_type == 'circuit_credits_spent':
            values['current_spent'] = data['amount']
        elif event_type == 'core_power_used':
            values['core_uses'] = 1
        elif event_type == 'attack_performed':
            side = data['attacker_player_id']
            target = e.state.players[data['target_player_id']].modules[data['target_module_id']]
            values['attack_events'] = 1; values['attack_hp_damage'] = data['damage']
            values['raw_attack_damage'] = data['raw_damage']
            values['zero_hp_damage_events'] = int(data['damage'] == 0)
            values['core_attack_events'] = int(target.definition.id == 'core')
            field, key, amount = 'damage_targets', target.definition.id, data['damage']
            for stats in self.buckets(e, side):
                stats['target_categories'][target.definition.category] += data['damage']
        elif event_type == 'module_damaged':
            target = e.state.players[side].modules[data['module_id']]
            values['hp_damage_received'] = data['damage']
            if target.definition.id == 'core':
                values['core_hp_damage_received'] = data['damage']
                if data['damage'] > 0:
                    self.first_core_damage.setdefault(side, e.state.elapsed_ms)
        if side in self.stats['all']:
            for stats in self.buckets(e, side):
                stats['counters'].update(values)
                if field:
                    stats[field][key] += amount

    def precombat(self, e):
        # Sample after commands/income but before support, effects and weapon intents.
        # These are time samples of the selector, not counts of actual shots.
        for side, player in e.state.players.items():
            living = [u for u in player.modules.values() if module_is_present(u) and u.definition.id != 'core']
            enemy = e.state.players['b' if side == 'a' else 'a']
            target = select_target(player)
            category = target.definition.category if target else 'none'
            exposed = not living and target is not None and target.definition.id == 'core'
            self.exposed[side] = self.exposed[side] + 100 if exposed else 0
            previous = self.previous.get(side)
            switch = None
            if previous is not None and target and previous != target.instance_id:
                old = player.modules[previous]
                switch = 'previous_still_alive' if module_is_present(old) else 'previous_destroyed'
            self.previous[side] = target.instance_id if target else None
            ready_enemy = any(module_is_operational(u) and u.definition.category == 'saldırı'
                and u.definition.base_damage > 0 and actions.ready(e, enemy.player_id, u, 'attack')
                for u in enemy.modules.values())
            for stats in self.buckets(e, side):
                stats['counters']['observed_ms'] += 100
                stats['live_count_ms'][str(len(living))] += 100
                stats['chosen_target_ms'][target.definition.id if target else 'none'] += 100
                stats['counters']['core_blocked_ms' if living else 'core_exposed_ms'] += 100
                if exposed and ready_enemy:
                    stats['counters']['core_exposed_with_ready_enemy_ms'] += 100
                if switch:
                    stats['selected_switches'][switch] += 1
                duration = self.exposed[side]
                if stats is self.stats['tail'][side]:
                    duration = min(duration, e.state.elapsed_ms-CUTOFF_MS+100)
                stats['max_exposed_ms'] = max(stats['max_exposed_ms'], duration)
                if category == 'savunma':
                    stats['counters']['defense_selected_ms'] += 100

    def sample(self, e):
        if e.state.elapsed_ms >= self.next_sample or e.state.status.value == 'finished':
            self.samples.append(dict(at_ms=e.state.elapsed_ms,
                active={s: dict(Counter(u.definition.id for u in p.modules.values() if module_is_present(u)))
                    for s, p in e.state.players.items()},
                current={s: p.circuit_credits for s, p in e.state.players.items()},
                total_earned={s: p.total_circuit_credits_earned for s, p in e.state.players.items()},
                core_hp={s: p.modules[s+'-core'].hp for s, p in e.state.players.items()}))
            self.next_sample += 60_000


def run(case, arm, seconds, expected):
    trace = Trace(); engine = None

    class ObservedEngine(BattleEngine):
        def __init__(self, *args, **kwargs):
            nonlocal engine
            super().__init__(*args, **kwargs); engine = self

        def _emit(self, kind, data):
            super()._emit(kind, data)
            trace.event(self, kind, data)

        def _apply_passive_circuit_credit_income(self):
            before = {s: p.total_circuit_credits_earned for s, p in self.state.players.items()}
            super()._apply_passive_circuit_credit_income()
            for side, player in self.state.players.items():
                for stats in trace.buckets(self, side):
                    stats['counters']['passive_current'] += player.total_circuit_credits_earned - before[side]

        def step(self):
            if self.state.elapsed_ms == CUTOFF_MS and trace.prefix is None:
                trace.prefix = trace.events_hash.hexdigest()
                # Common to ALL arms after 600s: observe combat, not an AFK forfeit
                # when the deliberate no-rebuild control stops playing cards.
                self.inactivity_forfeit_ms = None
            super().step(); trace.sample(self)

    tick = actions.tick; hit = actions.hit; heal = actions.heal
    settle = pressure_current.settle_combat_current; enqueue = review.enqueue_ai_actions

    def traced_tick(e):
        trace.precombat(e)
        return tick(e)

    def traced_hit(e, side, gun, enemy, target, *args, **kwargs):
        for stats in trace.buckets(e, side):
            stats['counters']['hit_calls'] += 1
            stats['counters']['stale_target_hit_calls'] += int(target.hp <= 0)
        return hit(e, side, gun, enemy, target, *args, **kwargs)

    def controlled_heal(e, *args, **kwargs):
        if arm == 'no-healing' and e.state.elapsed_ms >= CUTOFF_MS:
            return 0
        return heal(e, *args, **kwargs)

    def controlled_income(e, side):
        if arm == 'no-combat-current' and e.state.elapsed_ms >= CUTOFF_MS:
            return
        return settle(e, side)

    def controlled_enqueue(e, *args, **kwargs):
        if arm == 'no-rebuild' and e.state.elapsed_ms >= CUTOFF_MS:
            return
        return enqueue(e, *args, **kwargs)

    started = perf_counter()
    with ExitStack() as stack:
        stack.enter_context(patch.object(review, 'BattleEngine', ObservedEngine))
        stack.enter_context(patch.object(actions, 'tick', traced_tick))
        stack.enter_context(patch.object(actions, 'hit', traced_hit))
        stack.enter_context(patch.object(actions, 'heal', controlled_heal))
        stack.enter_context(patch.object(pressure_current, 'settle_combat_current', controlled_income))
        stack.enter_context(patch.object(review, 'enqueue_ai_actions', controlled_enqueue))
        # The recorded JSON has arrays for tuple decks; normalize representation.
        result = json.loads(json.dumps(review.run(case)))
        if arm in ('baseline', 'long-observation') and result != expected:
            raise ValueError('Observation changed original matched battle')
        if seconds > 900:
            while engine.state.elapsed_ms < seconds*1000 and engine.state.status.value != 'finished':
                if engine.state.tick % 5 == 0:
                    for side, enemy in (('a', 'b'), ('b', 'a')):
                        if review.should_use_core_power(engine.state.players[side], engine.state.players[enemy]):
                            engine.enqueue_command(BattleCommand(side, 'use_core_power',
                                {'request_id': f'{side}:{engine.state.tick}'}))
                        controlled_enqueue(engine, side, enemy)
                engine.step()
    return dict(case=case, arm=arm, horizon_seconds=seconds, prefix_hash=trace.prefix,
        baseline_replay_equal=result == expected,
        finished=engine.state.status.value == 'finished', winner=engine.state.winner_player_id,
        reason=engine.state.finish_reason, seconds=engine.state.elapsed_ms/1000,
        core_hp={s: p.modules[s+'-core'].hp for s, p in engine.state.players.items()},
        first_core_damage_ms=trace.first_core_damage, stats=trace.stats, samples=trace.samples,
        ending_current={s: dict(balance=p.circuit_credits, earned=p.total_circuit_credits_earned,
            spent=p.total_circuit_credits_spent) for s, p in engine.state.players.items()},
        runtime_seconds=round(perf_counter()-started, 3))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true'); parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    if args.limit is not None and (args.limit < 1 or args.write):
        parser.error('limit must be positive and cannot replace durable evidence')
    original = json.loads(INPUT.read_text(encoding='utf-8'))
    from check_recoil_counterplay_review import validate
    validate(original)
    cases = protocol(original); rows = []
    if args.limit:
        cases = cases[:args.limit]
    expected = {json.dumps(r['case'], sort_keys=True): r for r in original['matches']}
    start_hashes = source_hashes()
    with review.candidate_catalog():
        for i, (case, arm, seconds) in enumerate(cases):
            rows.append(run(case, arm, seconds, expected[json.dumps(case, sort_keys=True)]))
            print(f"{i+1}/{len(cases)} {case['support']}/{case['counter']}/{case['side']}/{case['slot']} "
                f"{arm}: {rows[-1]['seconds']}s {rows[-1]['reason']} ({rows[-1]['runtime_seconds']}s wall)", flush=True)
    if source_hashes() != start_hashes:
        raise ValueError('Sources changed during investigation')
    report = dict(schema_version=1, release_accepted=False, production_rules_changed=False,
        input_hash=hashlib.sha256(INPUT.read_bytes()).hexdigest(), source_hashes=start_hashes,
        protocol='Same seeds/decks as closure review. Intervention begins at 600s. AFK disabled in ALL arms from 600s to distinguish combat from deliberate no-rebuild forfeits. No targeting/placement/damage/HP changes. Precombat selector samples are not actual shot counts.',
        matches=rows)
    destination = OUTPUT if args.write else ROOT / 'qa_reports/long-battle-smoke.json'
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
