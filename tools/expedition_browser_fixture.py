"""Deterministic S4 test clock and terminal outcome on the owned browser server."""

from datetime import timedelta
import os
from time import monotonic

from fastapi import HTTPException, Request

from app import main as gateway, pve_expedition
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionError


def install():
    os.environ['GRIDSHARD_EXPEDITION_LOCAL'] = '1'
    started = monotonic()
    gateway.player_profile_service._now_func = lambda: pve_expedition.PILOT_OPENS + timedelta(seconds=monotonic() - started)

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
