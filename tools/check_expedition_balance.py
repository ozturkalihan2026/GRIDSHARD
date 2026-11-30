"""Play paired Circuit Expedition routes through the real engine and AI runner."""

import argparse
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))

from app import pve_expedition as expedition
from app.game.ai import enqueue_ai_actions, should_use_core_power
from app.game.models import BattleCommand, BattleStatus
from app.game.pvp_runner import PvPTickRunner
from app.game.pvp_session import PvPSessionService
from app.game.pvp_websocket import PvPWebSocketAdapter
from app.player_profile import PlayerProfile


LIMIT_MS = 360_000
POLICIES = (('aggressive', 1500), ('balanced', 2500), ('defensive', 3500),
            ('balanced', 1300), ('aggressive', 2500), ('balanced_control', 2000))


def core(state, player_id):
    return next(unit for unit in state.players[player_id].modules.values() if unit.definition.id == 'core')


async def play_route(seed, route, archetype, interval_ms, *, revision=expedition.CONTENT_REVISION, checkpoint_hp=None):
    profile = PlayerProfile(player_id='route-pilot', display_name='Route pilot')
    service = PvPSessionService()
    runner = PvPTickRunner(service, PvPWebSocketAdapter(service))

    def persist():
        pass

    run = expedition.start(profile, now=expedition.PILOT_OPENS, persist=persist)['run']['id']
    profile.pve_expedition_state['run']['revision'] = revision
    results = []
    for encounter in expedition.ENCOUNTERS:
        if encounter.id == 'pressure_line':
            if checkpoint_hp is not None:
                profile.pve_expedition_state['run']['core_hp'] = checkpoint_hp
            expedition.choose_route(profile, run, route, persist=persist)
        session = expedition.open_battle(profile, run, encounter.id, service, persist=persist,
                                         new_battle_id=f'route-check-{seed}-{encounter.id}')
        opponent, = session.ai_player_ids
        state = session.engine.state
        starting_hp = core(state, profile.player_id).hp
        next_command_at = 0
        while state.status == BattleStatus.RUNNING and state.elapsed_ms < LIMIT_MS:
            if state.elapsed_ms >= next_command_at:
                if should_use_core_power(state.players[profile.player_id], state.players[opponent]):
                    session.engine.enqueue_command(BattleCommand(profile.player_id, 'use_core_power',
                        {'request_id': f'power-{state.tick}'}))
                enqueue_ai_actions(session.engine, profile.player_id, opponent, archetype)
                next_command_at += interval_ms
            await runner.run_single_tick(session.session_id)
        won = state.winner_player_id == profile.player_id and state.finish_reason == 'core_destroyed'
        results.append(dict(node=encounter.id, won=won, finish_reason=state.finish_reason or 'timeout',
                            elapsed_ms=state.elapsed_ms, starting_hp=starting_hp,
                            remaining_hp=core(state, profile.player_id).hp))
        if not won:
            break
        expedition.settle(profile, state, persist=persist)
    return dict(seed=seed, route=route, policy=archetype, interval_ms=interval_ms, revision=revision,
                checkpoint_hp=checkpoint_hp, encounters=results)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--revision', type=int, choices=(1, expedition.CONTENT_REVISION), default=expedition.CONTENT_REVISION)
    parser.add_argument('--checkpoint-hp', type=int, choices=range(1, expedition.CORE_BASE_HP + 1), metavar=f'1–{expedition.CORE_BASE_HP}')
    args = parser.parse_args()
    for seed, (archetype, interval) in enumerate(POLICIES, start=1):
        for route in expedition.ROUTES:
            result = await play_route(seed, route, archetype, interval, revision=args.revision,
                                      checkpoint_hp=args.checkpoint_hp)
            print(json.dumps(result), flush=True)


if __name__ == '__main__':
    asyncio.run(main())
