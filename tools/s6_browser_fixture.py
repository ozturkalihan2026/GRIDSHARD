"""Exercise Mirror Circuit on an already staged calendar."""
from datetime import timedelta
import os

from fastapi import HTTPException, Request

from app import competition_control, free_economy_rewards, main, mirror_circuit_event, weekly_event_calendar
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionError
from app.liveops_calendar import load_calendar, utc


def install(season_number=6):
    if main.RUNTIME_STRICT:
        raise RuntimeError('Mirror Circuit browser fixtures need isolated development storage')
    os.environ['GRIDSHARD_SEASON_AUTO_CYCLES'] = '1'
    periods = sorted(load_calendar().periods.values(), key=lambda item: item['season_number'])
    season = next((row for row in periods if row['season_number'] == season_number and row['status'] == 'published'), None)
    if season is None:
        raise RuntimeError('Mirror Circuit browser acceptance requires the staged calendar')
    competition_control.confirm_s1_closeout()
    for row in periods:
        if row['season_number'] < season_number:
            competition_control.confirm_followup_closeout(row['id'])
    os.environ['GRIDSHARD_FREE_ECONOMY_FROM'] = free_economy_rewards.POLICY['earliest_effective_at']
    week, = (week for (number, week), slot in weekly_event_calendar.SLOTS.items()
             if number == season_number and slot == ('mirror-circuit', 'ready'))
    closes = utc(season['starts_at']) + week * weekly_event_calendar.WEEK
    moment = closes - timedelta(hours=12)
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
        moment = closes
        opponent, = session.ai_player_ids
        core = session.engine._core_module(state.players[opponent])
        session.engine.apply_damage(opponent, core.instance_id, core.hp, ignore_shields=True)
        return {'accepted': True}

    main.app.router.routes.insert(0, main.app.router.routes.pop())
