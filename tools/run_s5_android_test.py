"""Run the 2.8.0 test APK against a disposable loopback Season 5 server."""
import argparse
import asyncio
from datetime import datetime, timezone
import os
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
PORT = 8988
TEST_DECK = ("recovery_beacon", "laser", "pulse_cannon", "shield", "repair", "emp")
SEASON_DAY = datetime(2027, 4, 20, 12, tzinfo=timezone.utc)


async def exercise_beacon(session, owner, opponent):
    from app.game.board import get_default_board
    from app.game.models import BattleStatus, ModuleStatus

    engine = session.engine
    player = engine.state.players[owner]
    occupied = {unit.position for unit in player.modules.values()}
    free = (position for position in get_default_board().placeable_positions if position not in occupied)
    placed = []
    for definition_id in ("recovery_beacon", "shield", "laser", "pulse_cannon"):
        unit = engine.grant_module(owner, "qa-" + definition_id, definition_id)
        unit.position = next(free)
        unit.status = ModuleStatus.ACTIVE
        engine._emit("module_placed", engine._module_event_data(owner, unit))
        placed.append(unit)
    _, target, *allies = placed
    target.hp = 20
    for ally in allies:
        await asyncio.sleep(6)
        if engine.state.status != BattleStatus.RUNNING or ally.hp <= 0:
            continue
        engine.apply_damage(owner, ally.instance_id, ally.hp, source_player_id=opponent, ignore_shields=True)
        effects = [event.data for event in engine.state.events if event.type == "recovery_beacon_pulse"]
        if effects:
            print(f"Physical Beacon probe: {len(effects)} pulses, last heal {effects[-1]['repair']} HP", flush=True)


def run(source, beacon_probe):
    source = source.resolve()
    if not source.is_relative_to((ROOT / "qa_reports").resolve()):
        raise ValueError("Use the isolated 2.8.0 server source under qa_reports")
    if 'VERSION = "2.8.0"' not in (source / "server/app/version.py").read_text(encoding="utf-8").splitlines():
        raise ValueError("The phone test needs the prepared 2.8.0 source")
    runtime = ROOT / ".mobile-debug/runtime-s5-android"
    runtime.mkdir(parents=True, exist_ok=True)
    for name in tuple(os.environ):
        if name.startswith(("GRIDSHARD_", "RELAY_", "DATABASE_", "REDIS_", "GOOGLE_APPLICATION_CREDENTIALS")):
            os.environ.pop(name, None)
    os.environ.update(
        GRIDSHARD_RUNTIME_MODE="development", GRIDSHARD_RUNTIME_DATA_DIR=str(runtime),
        GRIDSHARD_AUTH_REQUIRED="1", GRIDSHARD_RATE_LIMIT_REQUIRED="0", GRIDSHARD_PUSH_ENABLED="0",
        GRIDSHARD_CORS_ORIGINS="https://localhost", GRIDSHARD_MATCHMAKING_AI_ONLY="1",
        GRIDSHARD_SEASON_STARTS_AT="2026-11-24T00:00:00Z", GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT="2026-11-24T00:00:00Z",
        GRIDSHARD_SEASON_AUTO_CYCLES="1", GRIDSHARD_FREE_ECONOMY_FROM="2026-12-28T00:00:00Z",
    )
    sys.path.insert(0, str(source / "server"))
    import uvicorn
    from app import arena_canon, competition_control, main

    main.player_profile_service._now_func = lambda: SEASON_DAY
    main.meta_progression_service._now_func = lambda: SEASON_DAY
    released = competition_control.released_season_content
    competition_control.released_season_content = lambda period, moment=None: released(period, moment or SEASON_DAY)
    rating = arena_canon.ARENA_MINIMUM_RATING_BY_INDEX[9]
    if not set(TEST_DECK) <= set(arena_canon.unlocked_module_ids(rating, moment=SEASON_DAY)):
        raise RuntimeError("The staged season does not unlock the Android test deck")
    register = main.participant_auth_service.register_or_login

    def register_test_pilot(player_id, *args, **kwargs):
        result = register(player_id, *args, **kwargs)
        if main.player_data_repository.load(player_id) is None:
            profile = main.player_profile_service.get_or_create(player_id)
            profile.highest_rating = rating
            profile.preferred_battle_pool_ids = TEST_DECK
            main.persist_player_data(player_id)
        return result

    main.participant_auth_service.register_or_login = register_test_pilot
    if beacon_probe:
        start = main.pvp_service.start
        tasks = set()

        def start_test_match(session_id, *args, **kwargs):
            result = start(session_id, *args, **kwargs)
            session = main.pvp_service.get_session(session_id)
            if session.engine.state.match_type == "current_storm" and len(session.ai_player_ids) == 1:
                opponent, = session.ai_player_ids
                owner, = session.engine.state.account_player_ids
                task = asyncio.get_running_loop().create_task(exercise_beacon(session, owner, opponent))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
            return result

        main.pvp_service.start = start_test_match
    uvicorn.run(main.app, host="127.0.0.1", port=PORT, access_log=False, log_level="warning")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--beacon-probe", action="store_true")
    args = parser.parse_args()
    run(args.source, args.beacon_probe)
