"""Run the isolated gate-defense pilot with the same snapshots and battle tick as the game."""

from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request

from app import main as gateway
from app.game.models import BattleCommand, BattleStatus
from app.game.pvp_runner import PvPTickRunner
from app.game.pvp_session import PvPSessionError, PvPSessionService
from app.game.pvp_websocket import PvPWebSocketAdapter
from gate_defense_prototype import DEFENSE, GateDefensePrototype, merge_level


TEST_DECK = ('laser', 'pulse_cannon', 'railgun', 'missile_launcher', 'drone_bay', 'arc_cannon')


def install():
    router = APIRouter(prefix='/local-ai/gate-defense')
    service = PvPSessionService()
    runner = PvPTickRunner(service, PvPWebSocketAdapter(service))
    active = {}

    def player(request: Request) -> str:
        player_id = getattr(request.state, 'authenticated_player_id', None)
        if request.client is None or request.client.host not in {'127.0.0.1', '::1'} or not player_id:
            raise HTTPException(status_code=403)
        return player_id

    def owned_run(session_id: str, player_id: str) -> GateDefensePrototype:
        if active.get(player_id) != session_id:
            raise HTTPException(status_code=404, detail='Kapı Savunması koşusu bulunamadı.')
        return service.get_session(session_id).engine

    def envelope(session_id: str, player_id: str, cursor: int = 0) -> dict:
        run = owned_run(session_id, player_id)
        snapshot = service.snapshot(session_id, player_id)
        for side in (player_id, DEFENSE):
            for module in snapshot['players'][side]['modules']:
                if module['definition_id'] != 'core':
                    module['level'] = merge_level(run.state.players[side].modules[module['instance_id']])
        snapshot['gate_defense'] = run.view()
        page = service.events_since(session_id, player_id, cursor)
        return {'session_id': session_id, 'snapshot': snapshot,
                'events': page['events'], 'event_cursor': page['cursor']}

    @router.get('/')
    async def available(request: Request):
        player(request)
        return {'available': True}

    @router.post('/sessions')
    async def start(request: Request):
        player_id = player(request)
        previous = active.pop(player_id, None)
        session_id = f'gate-defense-{uuid4()}'
        active[player_id] = session_id
        if previous is not None:
            await runner.discard_session(previous)
        if active.get(player_id) != session_id:
            raise HTTPException(status_code=409)
        session = service.create_session(session_id, ranked_eligible=False)
        session.engine = GateDefensePrototype(TEST_DECK, owned=set(TEST_DECK),
                                              battle_id=session_id, player_id=player_id)
        service.join(session_id, player_id)
        service.join(session_id, DEFENSE, display_name='Kapı Savunması')
        session.engine.state.account_player_ids = (player_id,)
        await runner.ensure_started(session_id)
        return envelope(session_id, player_id)

    @router.get('/sessions/{session_id}/snapshot')
    async def snapshot(session_id: str, request: Request, cursor: int = Query(0, ge=0)):
        return envelope(session_id, player(request), cursor)

    @router.post('/sessions/{session_id}/commands')
    async def command(session_id: str, request: Request, command: gateway.LocalAiBattleCommandRequest):
        player_id = player(request)
        run = owned_run(session_id, player_id)
        if run.state.status != BattleStatus.RUNNING:
            raise HTTPException(status_code=409)
        try:
            if command.kind == 'gate_boost':
                if command.payload.get('level') != run.boost_level:
                    raise ValueError('Güçlendirme seçimi güncel değil.')
                run.choose_boost(command.payload.get('boost'))
            elif command.kind == 'gate_remove':
                run.remove_module(str(command.payload.get('instance_id', '')))
            elif command.kind == 'gate_merge':
                run.merge_modules(str(command.payload.get('first_id', '')), str(command.payload.get('second_id', '')),
                                  expected_level=command.payload.get('level'))
            else:
                if run.offers and command.kind != 'forfeit_battle':
                    raise ValueError('Önce bir güçlendirme seç.')
                service.submit_command(session_id, player_id, BattleCommand(player_id, command.kind, command.payload))
                if command.kind == 'forfeit_battle':
                    run.boost_levels.clear()
        except (PvPSessionError, ValueError) as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        return {'accepted': True}

    @router.delete('/sessions/{session_id}')
    async def close(session_id: str, request: Request):
        player_id = player(request)
        owned_run(session_id, player_id)
        del active[player_id]
        await runner.discard_session(session_id)
        return {'closed': True}

    insert_at = next(i for i, route in enumerate(gateway.app.router.routes) if getattr(route, 'path', None) == '')
    gateway.app.router.routes[insert_at:insert_at] = router.routes
