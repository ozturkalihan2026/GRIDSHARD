"""Exercise the staged Season 5 calendar and Storm reward on an owned test server."""
from datetime import datetime, timezone
import os

from fastapi import HTTPException, Request

from app import current_storm_event, main
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionError
from app.liveops_control import control_path, write_control


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError("Season 5 browser fixtures require isolated development storage")
    os.environ["GRIDSHARD_FREE_ECONOMY_FROM"] = "2026-12-28T00:00:00Z"
    moment = datetime(2027, 4, 25, 12, tzinfo=timezone.utc)
    main.player_profile_service._now_func = lambda: moment
    main.meta_progression_service._now_func = lambda: moment

    @main.app.post("/__e2e/s5/storm/{session_id}/settle")
    async def settle(session_id: str, request: Request):
        nonlocal moment
        if (request.client is None or request.client.host not in {"127.0.0.1", "::1"}
                or request.headers.get("x-gridshard-e2e") != "s5-loopback-fixture"):
            raise HTTPException(status_code=403)
        try:
            session = main.pvp_service.get_session(session_id)
        except PvPSessionError as exc:
            raise HTTPException(status_code=404) from exc
        state = session.engine.state
        if (state.match_type != current_storm_event.MATCH_TYPE or state.status != BattleStatus.RUNNING
                or current_storm_event.admitted_day(session_id) is None):
            raise HTTPException(status_code=409)
        # Finish after the calendar boundary, while preserving the real
        # admission identity and results worker.
        moment = datetime(2027, 4, 26, 0, tzinfo=timezone.utc)
        write_control(control_path().parent, pause=(current_storm_event.MATCH_TYPE,), reason="manual_stop")
        opponent, = session.ai_player_ids
        core = next(module for module in state.players[opponent].modules.values() if module.definition.id == "core")
        session.engine.apply_damage(opponent, core.instance_id, core.hp, ignore_shields=True)
        return {"accepted": True}

    main.app.router.routes.insert(0, main.app.router.routes.pop())
