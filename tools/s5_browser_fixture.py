"""Exercise the staged Season 5 calendar and Storm reward on an owned test server."""
from datetime import datetime, timedelta, timezone
import os
from types import SimpleNamespace

from fastapi import HTTPException, Request

from app import current_storm_event, main
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionError
from app.liveops_control import control_path, write_control
from app.matchmaking import TEAM_SUPPLY_MATCH_PREFIX


def require_loopback(request):
    if (request.client is None or request.client.host not in {"127.0.0.1", "::1"}
            or request.headers.get("x-gridshard-e2e") != "s5-loopback-fixture"):
        raise HTTPException(status_code=403)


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
        require_loopback(request)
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

    @main.app.post("/__e2e/s5/supply/{player_id}/complete")
    async def complete_supply(player_id: str, request: Request):
        require_loopback(request)
        team = main.team_service.team_for_player(player_id)
        period = main.team_shared_goal.active_period(moment)
        if not team or not period:
            raise HTTPException(status_code=409)
        team_id = team['team_id']
        helper = 'supply-helper-' + player_id
        main.team_service.join_team(helper, team_id, 'apply-' + helper)
        main.team_service.review_application(team_id=team_id, owner_id=player_id, applicant_id=helper,
                                             accept=True, request_id='approve-' + helper)
        # The human already played and contributed once. Reproduce four wins
        # from a teammate on different days without advancing the test clock.
        for days_ago in range(1, 5):
            state = SimpleNamespace(status=BattleStatus.FINISHED, season_id=period, match_type='arena_ai',
                                    winner_player_id=helper, finish_reason='core_destroyed', is_draw=False,
                                    account_player_ids=(helper,), player_team_ids={helper: team_id},
                                    battle_id=f'{helper}-{days_ago}')
            if not main.team_shared_goal.record(main.team_service, state, moment - timedelta(days=days_ago)):
                raise HTTPException(status_code=409)
        return {"accepted": True}

    main.app.router.routes.insert(0, main.app.router.routes.pop())

    @main.app.post("/__e2e/s5/supply/{player_id}/prepare")
    async def prepare_supply(player_id: str, request: Request):
        require_loopback(request)
        main.team_service.create_team(player_id, 'İkmal Provası', 'supply-probe-' + player_id)
        main._sync_team_membership(player_id)
        return {"accepted": True}

    main.app.router.routes.insert(0, main.app.router.routes.pop())

    @main.app.post("/__e2e/s5/supply/{session_id}/win")
    async def win_supply(session_id: str, request: Request):
        require_loopback(request)
        if not session_id.startswith(TEAM_SUPPLY_MATCH_PREFIX):
            raise HTTPException(status_code=404)
        try:
            session = main.pvp_service.get_session(session_id)
        except PvPSessionError as exc:
            raise HTTPException(status_code=404) from exc
        state = session.engine.state
        if state.status != BattleStatus.RUNNING:
            raise HTTPException(status_code=409)
        opponent, = session.ai_player_ids
        core = next(module for module in state.players[opponent].modules.values() if module.definition.id == 'core')
        session.engine.apply_damage(opponent, core.instance_id, core.hp, ignore_shields=True)
        return {"elapsed_ms": state.elapsed_ms}

    main.app.router.routes.insert(0, main.app.router.routes.pop())
