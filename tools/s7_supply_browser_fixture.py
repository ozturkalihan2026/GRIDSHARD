"""Publish the planned Supply weekend inside the isolated browser test server."""
from datetime import datetime, timezone

from fastapi import HTTPException, Request

from app import main, team_shared_goal, weekly_event_calendar
from app.game.models import BattleState, BattleStatus
from app.game.pvp_session import PvPSessionError


def _require_loopback(request):
    if (request.client is None or request.client.host not in {'127.0.0.1', '::1'}
            or request.headers.get('x-gridshard-e2e') != 's7-supply-loopback'):
        raise HTTPException(status_code=403)


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError('Supply weekend fixtures need isolated development storage')
    moment = datetime(2027, 7, 23, tzinfo=timezone.utc)
    period = dict(id='gridshard_2027_07_05', season_number=7, status='published',
                  starts_at='2027-07-05T00:00:00Z', ends_at='2027-08-02T00:00:00Z')
    main.player_profile_service._now_func = lambda: moment
    weekly_event_calendar.activity_periods = lambda: [period]
    weekly_event_calendar._period_content_released = lambda value, now: value == period
    weekly_event_calendar.SLOTS[(7, 3)] = ('team-supply', 'ready')
    descriptor = main.season_descriptor
    main.season_descriptor = lambda now=None: {**descriptor(now), 'id': period['id']}

    @main.app.post('/__e2e/s7/supply/{player_id}/prepare')
    async def prepare(player_id: str, request: Request):
        _require_loopback(request)
        main.team_service.create_team(player_id, 'Hafta Sonu Provası', f's7-prepare-{player_id}')
        main._sync_team_membership(player_id)
        return {'prepared': True}

    @main.app.post('/__e2e/s7/supply/{session_id}/lose')
    async def lose(session_id: str, request: Request):
        _require_loopback(request)
        try:
            session = main.pvp_service.get_session(session_id)
        except PvPSessionError as exc:
            raise HTTPException(status_code=404) from exc
        state = session.engine.state
        if state.team_supply_period != period['id'] or state.status != BattleStatus.RUNNING:
            raise HTTPException(status_code=409)
        owner, = state.account_player_ids
        core = next(module for module in state.players[owner].modules.values() if module.definition.id == 'core')
        session.engine.apply_damage(owner, core.instance_id, core.hp, ignore_shields=True)
        return {'accepted': True}

    @main.app.post('/__e2e/s7/supply/{player_id}/close')
    async def close(player_id: str, request: Request):
        _require_loopback(request)
        nonlocal moment
        team = main.team_service.team_for_player(player_id)['team_id']
        for suffix in ('first', 'second'):
            helper = f'{player_id}-{suffix}'
            main.team_service.join_team(helper, team, f'apply-{helper}')
            main.team_service.review_application(team_id=team, owner_id=player_id, applicant_id=helper,
                                                 accept=True, request_id=f'approve-{helper}')
            for index in range(3):
                state = BattleState(battle_id=f'{helper}-{index}', match_type='arena_ai', season_id=period['id'],
                                    account_player_ids=(helper,), status=BattleStatus.FINISHED, finish_reason='core_destroyed')
                team_shared_goal.admit(main.team_service, state, helper, moment, dedicated=True)
                if not team_shared_goal.record(main.team_service, state, moment):
                    raise HTTPException(status_code=409)
        moment = datetime(2027, 7, 26, tzinfo=timezone.utc)
        return {'closed': True}

    main.app.router.routes[:0] = main.app.router.routes[-3:]
    del main.app.router.routes[-3:]
