"""Run the Breakpoint rules and balance scenarios on the battle engine."""
import argparse
from itertools import cycle
import json
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))

from app.game.breakpoint import BreakpointBattle as ServerBattle, DEFENSE, ROUTE_COMMANDS
from app.game.catalog import get_module_definition
from app.game.engine import TICK_MS
from app.game.models import BattleCommand, BattleStatus


PLAYER = 'pilot'
OBSERVATION_MS = 150_000
PLANS = {
    'laser': (('laser',), 2_000),
    'pulse': (('pulse_cannon',), 2_000),
    'missile': (('missile_launcher',), 2_000),
    'shield_breaker': (('shield_breaker',), 2_000),
    'covered': (('laser', 'armor', 'pulse_cannon', 'repair'), 2_000),
    'mixed': (('laser', 'armor', 'missile_launcher', 'shield_breaker', 'pulse_cannon', 'repair'), 2_000),
    'slow_mixed': (('laser', 'missile_launcher', 'pulse_cannon', 'repair'), 8_000),
    'no_deployment': ((), 2_000),
}


class BreakpointBattle(ServerBattle):
    def __init__(self, battle_id='breakpoint-pilot'):
        super().__init__(battle_id=battle_id, player_id=PLAYER)


def simulate(route, *, battle_id='breakpoint-pilot', deck=('laser',), interval_ms=2_000):
    battle = BreakpointBattle(battle_id)
    player = battle.state.players[PLAYER]
    rotation = cycle(deck)
    definition = next(rotation, None)
    costs = {card: get_module_definition(card).current_cost for card in deck}
    for tick in range(OBSERVATION_MS // TICK_MS):
        if battle.state.status == BattleStatus.FINISHED:
            break
        if battle.phase == 'preparing':
            battle.enqueue_command(BattleCommand(PLAYER, ROUTE_COMMANDS[route], {}))
        if (definition and battle.phase in {'outer', 'inner'} and tick * TICK_MS % interval_ms == 0
                and player.circuit_credits >= costs[definition]):
            battle.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': definition}))
            definition = next(rotation)
        battle.step()
    stages = [(event.type, event.at_ms, event.data) for event in battle.state.events
              if event.type.startswith('breakpoint_')]
    return {'stages': stages, 'winner': battle.state.winner_player_id, 'finished_at_ms': battle.state.finished_at_ms,
            'core_hp': player.modules['pilot-core'].hp,
            'lost_modules': sum(event.type == 'module_destroyed' and event.data['player_id'] == PLAYER
                                and event.data['module_id'] != 'pilot-core' for event in battle.state.events)}


def route_summary(runs):
    wins = [match for match in runs if match['winner'] == PLAYER]
    durations = [match['finished_at_ms'] for match in wins]
    return {
        'wins': len(wins),
        'unfinished': sum(match['finished_at_ms'] is None for match in runs),
        'median_win_ms': median(durations) if wins else None,
        'slowest_win_ms': max(durations, default=None),
        'median_winning_core_hp': median(match['core_hp'] for match in wins) if wins else None,
        'median_winning_modules_lost': median(match['lost_modules'] for match in wins) if wins else None,
    }


def balance_matrix(seeds):
    plans = {}
    for name, (deck, interval) in PLANS.items():
        runs = {route: [] for route in ROUTE_COMMANDS}
        for seed in range(seeds):
            kwargs = dict(battle_id=f'breakpoint-balance-{seed}', deck=deck, interval_ms=interval)
            for route in runs:
                runs[route].append(simulate(route, **kwargs))
        opened = [(a, b) for a, b in zip(runs['shield'], runs['artillery'])
                  if len(a['stages']) == len(b['stages']) == 2]
        for shield, artillery in opened:
            shield_at, shield_line = shield['stages'][-1][1:]
            artillery_at, artillery_line = artillery['stages'][-1][1:]
            assert shield['stages'][0] == artillery['stages'][0]
            assert shield_at == artillery_at
            assert shield_line['player_current'] == artillery_line['player_current']
            assert shield_line['route'] == 'shield' and artillery_line['route'] == 'artillery'
        plans[name] = {'deck': deck, 'deployment_interval_ms': interval,
                       'routes': {route: route_summary(matches) for route, matches in runs.items()},
                       'pairs_reaching_inner_line': len(opened)}
    return {'seeds_per_plan': seeds, 'total_matches': 2 * seeds * len(PLANS),
            'observation_ms': OBSERVATION_MS, 'plans': plans}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matrix', type=int, metavar='SEEDS', help='Number of paired placements per strategy')
    parser.add_argument('--output', type=Path, help='Write the balance matrix as JSON')
    args = parser.parse_args()
    if args.matrix is None:
        for route in ROUTE_COMMANDS:
            print(simulate(route))
    else:
        if args.matrix < 1:
            parser.error('An analysis needs at least one placement seed')
        report = json.dumps(balance_matrix(args.matrix), indent=2) + '\n'
        if args.output:
            args.output.write_text(report, encoding='utf-8')
        print(report, end='')
