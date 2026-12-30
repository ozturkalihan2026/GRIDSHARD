from __future__ import annotations

import json
import argparse
import os
from pathlib import Path
import sys
import threading
import tempfile
import time
from urllib.parse import urlsplit

import uvicorn
from fastapi import HTTPException, Request


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))


def install_terminal_battle_fixture() -> None:
    from app import main as gateway

    @gateway.app.post("/__e2e/battle/{player_id}/defeat-core")
    async def defeat_core(player_id: str, request: Request):
        if (request.client is None or request.client.host not in {"127.0.0.1", "::1"}
                or request.headers.get("x-gridshard-e2e") != "terminal-battle-local-only"):
            raise HTTPException(status_code=403)
        session = next((session for session in gateway.pvp_service._sessions.values()
                        if player_id in session.slots and player_id not in session.ai_player_ids
                        and session.ai_player_ids and session.engine.state.status.value == "running"), None)
        if session is None:
            raise HTTPException(status_code=409, detail="No running isolated AI match")
        engine = session.engine
        core = engine._core_module(engine.state.players[player_id])
        if core is None or core.hp <= 0:
            raise HTTPException(status_code=409, detail="No living player core")
        # Exercise authoritative damage and terminal-state delivery. The service's
        # next tick owns finalization and broadcasts the snapshot normally.
        engine.apply_damage(player_id, core.instance_id, core.hp, ignore_shields=True)
        return {"core_id": core.instance_id}

    gateway.app.router.routes.insert(0, gateway.app.router.routes.pop())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime-dir", help="Retain native QA data inside this workspace's .mobile-debug folder")
    args = parser.parse_args()
    base = urlsplit(os.environ.get("GRIDSHARD_E2E_BASE_URL", "http://127.0.0.1:8879"))
    if base.scheme != "http" or base.hostname not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("The owned E2E server only listens on localhost HTTP")
    pid_path = ROOT / 'qa_reports' / f'e2e-server-{base.port or 8879}.pid.json'
    # Every browser run gets fresh identities and every runtime store. Never
    # inherit a developer's database, Redis or server/data file paths.
    isolated = None
    if args.runtime_dir:
        test_root = Path(args.runtime_dir).resolve()
        if not test_root.is_relative_to((ROOT / ".mobile-debug").resolve()):
            raise RuntimeError("Retained native test data must stay inside .mobile-debug")
        test_root.mkdir(parents=True, exist_ok=True)
    else:
        isolated = tempfile.TemporaryDirectory(prefix="gridshard-browser-e2e-")
        test_root = Path(isolated.name)
    for variable in tuple(os.environ):
        if variable in {"DATABASE_URL", "DATABASE_URL_FILE", "REDIS_URL", "REDIS_URL_FILE"} or variable.endswith("_PATH") and variable.startswith(("GRIDSHARD_", "RELAY_")):
            os.environ.pop(variable, None)
    from app.first_season_profile import PROFILE
    first_start = PROFILE['starts_at'] if PROFILE['status'] == 'published' else '2026-09-28T00:00:00Z'
    os.environ.update({"GRIDSHARD_RUNTIME_MODE": "development", "GRIDSHARD_RUNTIME_DATA_DIR": str(test_root),
                       "GRIDSHARD_SEASON_STARTS_AT": first_start,
                       "GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT": first_start,
                       "GRIDSHARD_AUTH_REQUIRED": "1", "GRIDSHARD_RATE_LIMIT_REQUIRED": "0",
                       "GRIDSHARD_AUTH_SIGNING_KEY": "e2e-only-signing-key-change-in-production",
                       "GRIDSHARD_MATCHMAKING_AI_ONLY": "0" if os.environ.get("GRIDSHARD_E2E_HUMAN_MATCHMAKING") == "1" else "1",
                       "GRIDSHARD_PUSH_ENABLED": "0", "GRIDSHARD_PURCHASE_TEST_MODE": "0", "GRIDSHARD_AD_TEST_MODE": "0"})
    if args.runtime_dir:
        # The packaged Android WebView uses HTTPS localhost while its retained
        # USB test API is HTTP localhost. Authorize this exact native origin.
        os.environ["GRIDSHARD_CORS_ORIGINS"] = "https://localhost"
    os.environ.pop("GRIDSHARD_AUTH_SIGNING_KEY_FILE", None)
    pid_path.parent.mkdir(parents=True, exist_ok=True)
    pid_path.write_text(
        json.dumps({"pid": os.getpid(), "port": base.port or 8879, "started_at_ms": int(time.time() * 1000),
                    "run_id": os.environ.get('GRIDSHARD_E2E_RUN_ID','')}),
        encoding="utf-8",
    )
    # Browser fixtures must keep exercising a real announcement after the live
    # campaign expires or the product version changes. Only this owned loopback
    # process gets an in-memory campaign window/target; production code has no
    # query-string or environment bypass of publication rules.
    from copy import deepcopy
    from app import release_announcements
    from app.version import VERSION
    fixture_catalog = deepcopy(release_announcements.CATALOG)
    # Generic popup engine tests retain one explicit pre-release fixture.
    # Production has separate pre-maintenance mail and post-upgrade campaigns.
    fixture_catalog['announcements'] = fixture_catalog['announcements'][:1]
    major, minor, _ = map(int, VERSION.split('.'))
    for item in fixture_catalog['announcements']:
        item.pop('superseded_by', None)
        item.update(status='published', delivery='popup_and_system', target_version=f'{major}.{minor + 1}.0',
                    publish_at='2000-01-01T00:00:00Z', expires_at='2100-01-01T00:00:00Z')
    release_announcements.CATALOG = release_announcements.validate(fixture_catalog)
    if os.environ.get('GRIDSHARD_E2E_S1_ACCEPTANCE') == '1':
        from s1_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_FREE_ECONOMY') == '1':
        from free_economy_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_SHOP_OFFERS') == '1':
        from shop_offers_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_SHOP_COSMETICS') == '1':
        from shop_cosmetics_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_SEASON_COSMETICS') == '1':
        from shop_cosmetics_browser_fixture import install
        install(pool='competition')
    if os.environ.get('GRIDSHARD_E2E_RANDOM_DECK') == '1':
        from datetime import datetime, timedelta, timezone
        from app import main as challenge_gateway
        from app.random_deck_event import PILOT_START
        os.environ['GRIDSHARD_S3_ACTIVITY_LOCAL'] = '1'
        started = time.monotonic()
        virtual = datetime.combine(PILOT_START, datetime.min.time(), tzinfo=timezone.utc)
        challenge_gateway.player_profile_service._now_func = lambda: virtual + timedelta(seconds=time.monotonic()-started)
    if os.environ.get('GRIDSHARD_E2E_EXPEDITION') == '1':
        from expedition_browser_fixture import install
        install(season_eight=os.environ.get('GRIDSHARD_E2E_EXPEDITION_SEASON_8') == '1',
                season_twelve=os.environ.get('GRIDSHARD_E2E_EXPEDITION_SEASON_12') == '1')
    if os.environ.get('GRIDSHARD_E2E_S5_ACCEPTANCE') == '1':
        from s5_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_S6_ACCEPTANCE') == '1':
        from s6_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_S8_MIRROR') == '1':
        from s6_browser_fixture import install
        install(season_number=8)
    if os.environ.get('GRIDSHARD_E2E_S12_MIRROR') == '1':
        from s6_browser_fixture import install
        install(season_number=12)
    if os.environ.get('GRIDSHARD_E2E_GATE_DEFENSE') == '1':
        from gate_defense_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_BREAKPOINT') == '1':
        from breakpoint_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_EIGHT_DEPLOYMENTS') == '1':
        from eight_deployments_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_LOCK_TRIAL') == '1':
        from lock_trial_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_BRACE_TRIAL') == '1':
        from brace_trial_browser_fixture import install
        install()
    if 'GRIDSHARD_E2E_S10_DAY' in os.environ:
        from s10_browser_fixture import install
        install(int(os.environ['GRIDSHARD_E2E_S10_DAY']))
    if 'GRIDSHARD_E2E_S11_DAY' in os.environ:
        from s10_browser_fixture import install
        from app.breakpoint_event import DUAL_ROUTE_PERIOD
        install(int(os.environ['GRIDSHARD_E2E_S11_DAY']), season_id=DUAL_ROUTE_PERIOD)
    if 'GRIDSHARD_E2E_S12_DAY' in os.environ:
        from s10_browser_fixture import install
        from app.game.season12_events import SEASON_ID
        install(int(os.environ['GRIDSHARD_E2E_S12_DAY']), season_id=SEASON_ID)
    if os.environ.get('GRIDSHARD_E2E_S7_SUPPLY') == '1':
        from s7_supply_browser_fixture import install
        install()
    if os.environ.get('GRIDSHARD_E2E_RECOIL_CANNON') == '1':
        from recoil_cannon_browser_fixture import install
        install()
    if not args.runtime_dir and os.environ.get("GRIDSHARD_MATCHMAKING_AI_ONLY") == "1":
        install_terminal_battle_fixture()
    config = uvicorn.Config("app.main:app", host="127.0.0.1", port=base.port or 8879, access_log=False,
                            log_level='warning' if os.environ.get('GRIDSHARD_E2E_RECOIL_CANNON') == '1' else 'info')
    server = uvicorn.Server(config)
    default_handle_exit = server.handle_exit

    def handle_exit(sig, frame) -> None:
        default_handle_exit(sig, frame)
        timer = threading.Timer(3.0, os._exit, args=(0,))
        timer.daemon = True
        timer.start()

    server.handle_exit = handle_exit

    def exit_watchdog() -> None:
        while not server.started and not server.should_exit:
            time.sleep(0.1)
        while (
            not server.should_exit
            and any(listener.is_serving() for listener in server.servers)
        ):
            time.sleep(0.1)
        time.sleep(3.0)
        os._exit(0)

    threading.Thread(target=exit_watchdog, daemon=True).start()
    try:
        server.run()
    finally:
        if pid_path.exists():
            try:
                if json.loads(pid_path.read_text(encoding='utf-8')).get('pid') == os.getpid():
                    pid_path.unlink(missing_ok=True)
            except (OSError,ValueError):
                pass
        if isolated is not None:
            isolated.cleanup()
        # Windows'ta AnyIO/Psycopg yardımcı thread'leri Uvicorn kapandıktan
        # sonra yorumlayıcıyı canlı tutabiliyor. Bu süreç yalnız E2E sunucusudur.
        os._exit(0)


if __name__ == "__main__":
    main()
