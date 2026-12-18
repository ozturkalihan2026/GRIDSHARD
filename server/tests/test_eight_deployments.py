from datetime import timedelta
from uuid import uuid4

import pytest

from app import eight_deployments_event as rewards
from app import weekly_event_calendar
from app.game.catalog import get_module_definition
from app.game.eight_deployments import DEFENSE, FORMATIONS, MATCH_TYPE, TIME_LIMIT_MS, EightDeploymentsBattle
from app.game.engine import TICK_MS
from app.game.models import BattleCommand, BattleStatus
from app.game.pvp_session import PvPSessionService
from app.liveops_calendar import utc
from app.player_profile import PlayerProfile
from app.postgres_battle_results import restore_terminal, terminal_projection


S8, S9 = FORMATIONS
PLAYER = 'owner'
EFFICIENT_ROUTE = ('shield_breaker', 'laser', 'pulse_cannon', 'laser', 'shield_breaker', 'laser')


def run(period=S8):
    return EightDeploymentsBattle(battle_id=f'{rewards.SESSION_PREFIX}{period}_{uuid4()}',
                                  player_id=PLAYER, season_id=period)


def deploy(definition='laser'):
    return BattleCommand(PLAYER, 'deploy_module', {'definition_id': definition})


def fight(battle, route):
    while battle.state.status == BattleStatus.RUNNING:
        if battle.used < len(route) and battle.state.elapsed_ms % 500 == 0:
            definition = route[battle.used]
            if battle.circuit_credits(PLAYER) >= get_module_definition(definition).current_cost:
                battle.enqueue_command(deploy(definition))
        battle.step()
    return battle.state


@pytest.mark.parametrize('period', FORMATIONS)
@pytest.mark.parametrize('route', [EFFICIENT_ROUTE, ('laser',) * 8])
def test_fixed_formations_can_be_cleared_in_exactly_six_or_eight_deployments(period, route):
    battle = run(period)
    state = fight(battle, route)
    assert state.winner_player_id == PLAYER
    assert state.finish_reason == 'core_destroyed'
    assert 0 < state.finished_at_ms < TIME_LIMIT_MS
    assert state.result_summary[PLAYER][MATCH_TYPE]['used'] == len(route)


def test_rejected_and_retried_requests_consume_no_attempt_and_destroyed_modules_keep_their_cost():
    battle = run()
    state = battle.state
    player = state.players[PLAYER]
    service = PvPSessionService()
    session = service.create_session(state.battle_id)
    session.engine = battle
    service.join(state.battle_id, PLAYER)
    service.join(state.battle_id, DEFENSE)
    player.circuit_credits = 0
    battle.enqueue_command(deploy())
    battle.enqueue_command(deploy('missile_launcher'))
    battle.step()
    assert battle.used == 0
    assert len(player.modules) == 1
    player.circuit_credits = 20
    for _ in range(2):
        service.submit_local_command(state.battle_id, PLAYER, deploy(), 'deduplication-key')
    battle.step()
    assert battle.used == 1
    first = next(module for module in player.modules.values() if module.definition.id == 'laser')
    battle.apply_damage(PLAYER, first.instance_id, first.hp, ignore_shields=True)
    assert battle.used == 1
    for index in range(2, 9):
        player.circuit_credits = 20
        battle.enqueue_command(deploy())
        battle.step()
        assert battle.used == index
    assert state.status == BattleStatus.RUNNING
    spent = player.total_circuit_credits_spent
    battle.enqueue_command(deploy())
    battle.step()
    assert battle.view()['remaining'] == 0
    assert player.total_circuit_credits_spent == spent
    assert any(event.type == 'command_rejected' for event in state.events[-4:])


def test_timeout_and_last_tick_core_win():
    idle = run()
    gun = idle.state.players[DEFENSE].modules['defender-1']
    idle.apply_damage(DEFENSE, gun.instance_id, gun.hp, ignore_shields=True)
    expired = fight(idle, ())
    assert expired.finish_reason == 'eight_deployments_timeout'
    assert expired.finished_at_ms == TIME_LIMIT_MS
    assert expired.result_summary[PLAYER][MATCH_TYPE]['remaining_ms'] == 0

    battle = run()
    battle.state.tick = TIME_LIMIT_MS // TICK_MS - 1
    battle.state.elapsed_ms = TIME_LIMIT_MS - TICK_MS
    core = battle.state.players[DEFENSE].modules['starting-core']
    battle.apply_damage(DEFENSE, core.instance_id, core.hp, ignore_shields=True)
    battle.step()
    assert battle.state.winner_player_id == PLAYER
    assert battle.state.finish_reason == 'core_destroyed'
    assert battle.state.finished_at_ms == TIME_LIMIT_MS


def test_each_window_is_half_open_and_requires_release(monkeypatch):
    periods = [
        dict(id=S8, season_number=8, status='published', starts_at='2027-08-09T00:00:00Z', ends_at='2027-09-06T00:00:00Z'),
        dict(id=S9, season_number=9, status='published', starts_at='2027-09-13T00:00:00Z', ends_at='2027-10-11T00:00:00Z'),
    ]
    monkeypatch.setattr(weekly_event_calendar, 'activity_periods', lambda: periods)
    monkeypatch.setattr(weekly_event_calendar, '_period_content_released', lambda period, now: True)
    monkeypatch.setattr(rewards, 'paused', lambda key: False)
    for period, start in zip(periods, ['2027-08-30T00:00:00Z', '2027-10-04T00:00:00Z']):
        opened = utc(start)
        closed = utc(period['ends_at'])
        monkeypatch.setitem(weekly_event_calendar.SLOTS, (period['season_number'], 4), ('eight-deployments', 'planned'))
        assert rewards.open_period(opened) is None
        preview = weekly_event_calendar.activity_window('eight-deployments', opened, periods, active=False)
        assert preview['planned'] and utc(preview['starts_at']) == opened
        monkeypatch.setitem(weekly_event_calendar.SLOTS, (period['season_number'], 4), ('eight-deployments', 'ready'))
        assert rewards.open_period(opened - timedelta(seconds=1)) is None
        assert rewards.open_period(opened) == period['id']
        assert rewards.open_period(closed - timedelta(seconds=1)) == period['id']
        assert rewards.open_period(closed) is None
        if period['id'] == S8:
            monkeypatch.setitem(weekly_event_calendar.SLOTS, (9, 4), ('eight-deployments', 'planned'))
            next_window = weekly_event_calendar.activity_window('eight-deployments', closed, periods, active=False)
            assert utc(next_window['starts_at']) == utc('2027-10-04T00:00:00Z')
    monkeypatch.setattr(rewards, 'paused', lambda key: True)
    assert rewards.open_period(utc('2027-10-04T00:00:00Z')) is None


def test_rewards_are_separate_once_per_window_even_after_close_and_terminal_replay(monkeypatch):
    profile = PlayerProfile(PLAYER, 'Owner')
    persisted = []
    commit = lambda: persisted.append(True)
    before = profile.circuit_credits, profile.flux_shards
    fixed = rewards.reward_options(profile)
    module = fixed['efficient']['module_definition_id']
    fragments = profile.module_shards[module]
    # An admitted in-flight battle settles after its calendar window has closed.
    monkeypatch.setattr(rewards, 'open_period', lambda now: None)
    first = fight(run(), ('laser',) * 8)
    win = rewards.settle(profile, first, commit)
    assert win['contents'] == fixed['win']
    efficient = fight(run(), EFFICIENT_ROUTE)
    receipt = rewards.settle(profile, efficient, commit)
    assert receipt['contents'] == fixed['efficient']
    assert rewards.settle(profile, restore_terminal(terminal_projection(efficient)), commit) == receipt
    assert rewards.settle(profile, fight(run(), EFFICIENT_ROUTE), commit) is None
    assert (profile.circuit_credits, profile.flux_shards) == (before[0] + 85, before[1] + 4)
    assert profile.module_shards[module] == fragments + fixed['efficient']['module_shards']
    next_period = rewards.settle(profile, fight(run(S9), EFFICIENT_ROUTE), commit)
    assert next_period['contents'] == {**fixed['win'], **fixed['efficient'], 'circuit_credits': 85}
    assert persisted == [True, True, True]


def test_lost_run_and_failed_write_change_neither_balances_nor_reward_status():
    profile = PlayerProfile(PLAYER, 'Owner')
    starting = profile.circuit_credits, profile.flux_shards, profile.module_shards.copy(), profile.universal_module_shards

    def fail():
        raise RuntimeError('storage unavailable')

    assert rewards.settle(profile, fight(run(), ()), fail) is None
    state = fight(run(), EFFICIENT_ROUTE)
    with pytest.raises(RuntimeError, match='storage unavailable'):
        rewards.settle(profile, state, fail)
    assert (profile.circuit_credits, profile.flux_shards, profile.module_shards, profile.universal_module_shards) == starting
    assert not any(item['claimed'] for item in rewards.reward_status(profile, S8))
