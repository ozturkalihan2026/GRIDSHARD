"""Deterministic S4 test clock and terminal outcome on the owned browser server."""

from datetime import datetime, timedelta, timezone
import os
from time import monotonic

from fastapi import HTTPException, Request

from app import main as gateway, pve_expedition, weekly_event_calendar
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionError


def install(*, season_eight=False, season_twelve=False):
    if gateway.RUNTIME_STRICT:
        raise RuntimeError('Expedition fixtures require isolated development storage')
    os.environ['GRIDSHARD_EXPEDITION_LOCAL'] = '1'
    started = monotonic()
    opens = pve_expedition.PILOT_OPENS
    if season_eight:
        opens = datetime(2027, 8, 23, tzinfo=timezone.utc)
        period = dict(id='gridshard_2027_08_09', season_number=8, status='published',
                      starts_at='2027-08-09T00:00:00Z', ends_at='2027-09-06T00:00:00Z')
        weekly_event_calendar.activity_periods = lambda: [period]
        weekly_event_calendar._period_content_released = lambda candidate, moment: candidate == period
        weekly_event_calendar.SLOTS[(8, 3)] = ('circuit-expedition', 'ready')
        gateway._expedition_uses_calendar = lambda: True
    if season_twelve:
        from app.game.season12_events import SEASON_ID
        from s10_browser_fixture import install as install_calendar

        install_calendar(14, season_id=SEASON_ID)
    else:
        gateway.player_profile_service._now_func = lambda: opens + timedelta(seconds=monotonic() - started)

    @gateway.app.post('/__e2e/expedition/{session_id}/win')
    async def win(session_id: str, request: Request):
        if (request.client is None or request.client.host not in {'127.0.0.1', '::1'}
                or request.headers.get('x-gridshard-e2e') != 'expedition-local-only'):
            raise HTTPException(status_code=403)
        try:
            session = gateway.pvp_service.get_session(session_id)
        except PvPSessionError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        engine = session.engine
        if engine.state.match_type != pve_expedition.MATCH_TYPE or engine.state.status != BattleStatus.RUNNING:
            raise HTTPException(status_code=409)
        opponent, = session.ai_player_ids
        core = next(unit for unit in engine.state.players[opponent].modules.values() if unit.definition.id == 'core')
        engine.apply_damage(opponent, core.instance_id, core.hp, ignore_shields=True)
        return {'accepted': True}

    gateway.app.router.routes.insert(0, gateway.app.router.routes.pop())
