"""Exercise an already staged Season 6 package on the owned loopback server."""
from datetime import datetime, timezone
import os

from fastapi import HTTPException, Request

from app import competition_control, main, mirror_circuit_event
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionError
from app.liveops_calendar import load_calendar


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError('Season 6 browser fixtures need isolated development storage')
    os.environ['GRIDSHARD_SEASON_AUTO_CYCLES'] = '1'
    periods = sorted(load_calendar().periods.values(), key=lambda item: item['season_number'])
    if not periods or periods[-1]['season_number'] != 6:
        raise RuntimeError('Season 6 browser acceptance requires the staged calendar')
    competition_control.confirm_s1_closeout()
    for row in periods[:-1]:
        competition_control.confirm_followup_closeout(row['id'])
    moment = datetime(2027, 5, 30, 12, tzinfo=timezone.utc)
    main.player_profile_service._now_func = lambda: moment
    main.meta_progression_service._now_func = lambda: moment
    original_utc = competition_control.utc
    competition_control.utc = lambda value=None: original_utc(moment if value is None else value)

    @main.app.post('/__e2e/s6/mirror/{session_id}/settle')
    async def settle(session_id: str, request: Request):
        nonlocal moment
        if (request.client is None or request.client.host not in {'127.0.0.1', '::1'}
                or request.headers.get('x-gridshard-e2e') != 's6-loopback-fixture'):
            raise HTTPException(status_code=403)
        try:
            session = main.pvp_service.get_session(session_id)
        except PvPSessionError as exc:
            raise HTTPException(status_code=404) from exc
        state = session.engine.state
        if (state.match_type != mirror_circuit_event.MATCH_TYPE or state.status != BattleStatus.RUNNING
                or mirror_circuit_event.admitted_period(session_id) is None):
            raise HTTPException(status_code=409)
        moment = datetime(2027, 5, 31, tzinfo=timezone.utc)
        opponent, = session.ai_player_ids
        core = session.engine._core_module(state.players[opponent])
        session.engine.apply_damage(opponent, core.instance_id, core.hp, ignore_shields=True)
        return {'accepted': True}

    main.app.router.routes.insert(0, main.app.router.routes.pop())
