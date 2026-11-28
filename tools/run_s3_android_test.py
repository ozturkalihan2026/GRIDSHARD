"""Serve the S3 phone-test APK over an adb reverse loopback connection."""
import argparse
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import sys
from time import monotonic


ROOT = Path(__file__).resolve().parents[1]
PORT = 8986
TEST_DECK = ('ember_launcher', 'laser', 'pulse_cannon', 'repair', 'shield', 'emp')


def seed_dense(session):
    from app.game.battle_actions_v2 import apply_damage
    from app.game.board import get_default_board
    from app.game.models import BattlePool, ModuleStatus

    engine = session.engine
    engine.inactivity_forfeit_ms = None
    for ai in session.ai_player_ids:
        session.ai_next_decision_at_ms[ai] = 10**12
    lineup = ('ember_launcher',) * 6 + ('laser',) * 3 + ('pulse_cannon', 'repair', 'shield', 'emp', 'repair')
    for side, player in engine.state.players.items():
        for unit in player.modules.values():
            if unit.definition.id == 'core':
                unit.definition = replace(unit.definition, max_hp=1_000_000)
                unit.hp = unit.definition.max_hp
            elif unit.status == ModuleStatus.ACTIVE:
                apply_damage(engine, side, unit.instance_id, unit.hp)
        player.cell_debris_until_ms.clear()
        player.battle_pool = BattlePool(TEST_DECK)
        occupied = {unit.position for unit in player.modules.values() if unit.status == ModuleStatus.ACTIVE}
        cells = [position for position in get_default_board().placeable_positions if position not in occupied]
        for index, (identity, position) in enumerate(zip(lineup, cells[:len(lineup)], strict=True)):
            unit = engine.grant_module(side, f'qa-ember-{side}-{index}', identity)
            unit.definition = replace(unit.definition, max_hp=100_000)
            unit.hp = unit.definition.max_hp
            unit.position = position
            unit.status = ModuleStatus.ACTIVE
            engine._emit('module_placed', engine._module_event_data(side, unit))


def run(source, dense):
    source = source.resolve()
    if not source.is_relative_to((ROOT / 'qa_reports').resolve()):
        raise ValueError('Use the isolated 2.6.0 server source under qa_reports')
    if 'VERSION = "2.6.0"' not in (source / 'server/app/version.py').read_text(encoding='utf-8').splitlines():
        raise ValueError('The phone test requires a prepared 2.6.0 server')
    runtime = ROOT / '.mobile-debug/runtime-s3-android'
    runtime.mkdir(parents=True, exist_ok=True)
    for name in tuple(os.environ):
        if name.startswith(('GRIDSHARD_', 'RELAY_', 'DATABASE_', 'REDIS_', 'GOOGLE_APPLICATION_CREDENTIALS')):
            os.environ.pop(name, None)
    os.environ.update(GRIDSHARD_RUNTIME_MODE='development', GRIDSHARD_RUNTIME_DATA_DIR=str(runtime),
                      GRIDSHARD_AUTH_REQUIRED='1', GRIDSHARD_RATE_LIMIT_REQUIRED='0',
                      GRIDSHARD_CORS_ORIGINS='https://localhost', GRIDSHARD_MATCHMAKING_AI_ONLY='1',
                      GRIDSHARD_S3_ACTIVITY_LOCAL='1', GRIDSHARD_PUSH_ENABLED='0',
                      GRIDSHARD_SEASON_STARTS_AT='2026-11-24T00:00:00Z',
                      GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT='2026-11-24T00:00:00Z', GRIDSHARD_SEASON_AUTO_CYCLES='1',
                      GRIDSHARD_FREE_ECONOMY_FROM='2026-12-28T00:00:00Z')
    sys.path.insert(0, str(source / 'server'))
    import uvicorn
    from app import arena_canon as arena, competition_control as control, main as gateway

    launched = monotonic()
    fixture_start = datetime(2027, 1, 25, 12, tzinfo=timezone.utc)

    def now():
        return fixture_start + timedelta(seconds=monotonic() - launched)

    gateway.player_profile_service._now_func = now
    gateway.meta_progression_service._now_func = now
    control.confirm_s1_closeout()
    control.confirm_followup_closeout('gridshard_2026_12_28')
    available = control.released_season_content
    control.released_season_content = lambda season_id, moment=None: available(season_id, moment or now())
    rating = arena.ARENA_MINIMUM_RATING_BY_INDEX[5]
    missing = set(TEST_DECK) - set(arena.unlocked_module_ids(rating, moment=now()))
    if missing:
        raise RuntimeError(f'The prepared S3 server is missing test deck modules: {sorted(missing)}')

    register = gateway.participant_auth_service.register_or_login

    def register_with_test_deck(player_id, *args, **kwargs):
        result = register(player_id, *args, **kwargs)
        if gateway.player_data_repository.load(player_id) is None:
            profile = gateway.player_profile_service.get_or_create(player_id)
            profile.highest_rating = rating
            profile.preferred_battle_pool_ids = TEST_DECK
            gateway.persist_player_data(player_id)
        return result

    gateway.participant_auth_service.register_or_login = register_with_test_deck

    if dense:
        start = gateway.pvp_service.start

        def start_dense_session(session_id, *args, **kwargs):
            result = start(session_id, *args, **kwargs)
            session = gateway.pvp_service.get_session(session_id)
            if session_id.startswith('local-ai-') and session.engine.state.match_type == 'local_test':
                seed_dense(session)
            return result

        gateway.pvp_service.start = start_dense_session

    uvicorn.run(gateway.app, host='127.0.0.1', port=PORT, access_log=False, log_level='warning')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--dense', action='store_true', help='Start deck lab with 30 durable modules')
    args = parser.parse_args()
    run(args.source, args.dense)
