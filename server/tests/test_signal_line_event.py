from datetime import timedelta
from uuid import uuid4

import pytest

from app import signal_line_event as event, weekly_event_calendar as calendar
from app.game.models import BattleCommand, BattleStatus, TimedModuleEffect
from app.game.signal_line import DEFENSE, FAST_LIMIT_MS, HOLD_MS, MATCH_TYPE, SEASON_ID, TIME_LIMIT_MS, SignalLineBattle
from app.liveops_calendar import utc
from app.player_profile import PlayerProfile
from app.postgres_battle_results import restore_terminal, terminal_projection


OWNER = 'signal-test'
START = utc('2027-11-08T00:00:00Z')
END = utc('2027-11-15T00:00:00Z')


def run(period=SEASON_ID):
    return SignalLineBattle(battle_id=f'{event.SESSION_PREFIX}{period}_{uuid4()}',
                            player_id=OWNER, season_id=period)


def deploy(battle, position=None, definition_id='barrier'):
    payload = {'definition_id': definition_id}
    if position is not None:
        payload['zone_cell'] = f"{position['x']},{position['y']}"
    battle.enqueue_command(BattleCommand(OWNER, 'deploy_module', payload))
    battle.step()


def play(period=SEASON_ID):
    battle = run(period)
    placed = set()
    while battle.state.status == BattleStatus.RUNNING and battle.state.elapsed_ms < TIME_LIMIT_MS:
        if battle.completed not in placed and battle.circuit_credits(OWNER) >= 3:
            deploy(battle)
            placed.add(battle.completed)
        else:
            battle.step()
    assert battle.state.finish_reason == 'signal_line_complete'
    assert battle.state.finished_at_ms < FAST_LIMIT_MS
    return battle.state


def test_returning_signal_line_uses_a_new_period_and_each_period_pays_once():
    profile = PlayerProfile(player_id=OWNER, display_name='Relay Pilot')
    expected = {'circuit_credits': 65, 'flux_shards': 5, 'module_definition_id': 'laser', 'module_shards': 10}
    returning_period = 'gridshard_2027_11_22'
    assert run().zones != run(returning_period).zones
    for period in (SEASON_ID, returning_period):
        terminal = restore_terminal(terminal_projection(play(period)))
        receipt = event.settle(profile, terminal, lambda: None)
        assert receipt['contents'] == expected
        assert event.settle(profile, terminal, lambda: pytest.fail('duplicate')) == receipt
        assert event.settle(profile, play(period), lambda: pytest.fail('new duplicate')) is None


def test_week_four_checks_half_open_dates_and_pause(monkeypatch):
    period = dict(id=SEASON_ID, season_number=10, status='published',
                  starts_at='2027-10-18T00:00:00Z', ends_at='2027-11-15T00:00:00Z')
    monkeypatch.setattr(calendar, 'activity_periods', lambda: [period])
    monkeypatch.setattr(calendar, '_period_content_released', lambda *_: True)
    just_before = timedelta(microseconds=1)
    assert not event.open_period(START - just_before)
    assert event.open_period(START) == SEASON_ID
    assert event.open_period(END - just_before) == SEASON_ID
    assert not event.open_period(END)
    monkeypatch.setattr(event, 'paused', lambda _: True)
    assert not event.open_period(START)


def test_tap_and_drag_use_valid_zone_cells_and_two_occupants_share_one_clock():
    battle = run()
    # Remove the opponents to isolate placement and timed-control boundaries.
    for key in ('defender-0', 'defender-1'):
        battle.state.players[DEFENSE].modules.pop(key)
    player = battle.state.players[OWNER]
    wallet = player.circuit_credits
    deploy(battle, {'x': 0, 'y': 0})
    assert battle.hold_ms == 0 and player.circuit_credits == wallet and len(player.modules) == 1
    deploy(battle)
    deploy(battle, {'x': 2, 'y': 0})
    units = [unit for unit in player.modules.values() if unit.definition.id == 'barrier']
    assert [unit.position for unit in units] == list(battle.zones[0])
    assert battle.hold_ms == 200
    before = player.circuit_credits
    deploy(battle, {'x': 2, 'y': 0})
    assert len(player.modules) == 3 and player.circuit_credits == before
    for unit in units:
        unit.debuffs['emp_disabled'] = TimedModuleEffect('emp_disabled', 'EMP', battle.state.elapsed_ms + 400)
    for _ in range(4):
        battle.step()
    assert battle.hold_ms == 300 and not battle.holding
    while battle.hold_ms < HOLD_MS - 100:
        battle.step()
    assert battle.completed == 0
    battle.step()
    assert battle.completed == 1 and battle.hold_ms == 0
    deploy(battle, {'x': 3, 'y': 1})
    assert battle.hold_ms == 0
    while battle.state.elapsed_ms < battle.next_at_ms:
        battle.step()
    assert battle.hold_ms == 0
    battle.step()
    assert battle.hold_ms == 100


def test_timeout_ignores_enemy_core_as_goal_and_own_core_loss_wins_priority():
    battle = run()
    for key in ('defender-0', 'defender-1'):
        battle.state.players[DEFENSE].modules.pop(key)
    assert battle.apply_damage(DEFENSE, 'starting-core', 999) == 0
    while battle.state.status == BattleStatus.RUNNING:
        battle.step()
        opponents = battle.state.players[DEFENSE].modules
        for key in tuple(opponents):
            if key != 'starting-core':
                opponents.pop(key)
    assert (battle.state.finished_at_ms, battle.state.finish_reason) == (TIME_LIMIT_MS, 'signal_line_timeout')
    battle = run()
    battle.apply_damage(OWNER, 'starting-core', 999)
    battle.step()
    assert battle.state.finish_reason == 'core_destroyed'


@pytest.mark.parametrize('elapsed,expected', [
    (35_000, {'circuit_credits':65, 'flux_shards':5, 'module_definition_id':'laser', 'module_shards':10}),
    (35_100, {'circuit_credits':65, 'flux_shards':5}),
    (110_000, {'circuit_credits':65, 'flux_shards':5}),
    (110_100, None),
])
def test_real_completion_freezes_two_independent_rewards_and_survives_replay(elapsed, expected):
    terminal = restore_terminal(terminal_projection(play()))
    terminal.finished_at_ms = elapsed
    profile = PlayerProfile(player_id=OWNER, display_name='Relay Pilot')
    calls = []
    receipt = event.settle(profile, terminal, lambda: calls.append('saved'))
    assert (receipt and receipt['contents']) == expected
    assert event.settle(profile, terminal, lambda: pytest.fail('duplicate')) == receipt
    assert calls == (['saved'] if expected else [])
    if elapsed > FAST_LIMIT_MS and expected:
        late_bonus = event.settle(profile, play(), lambda: None)
        assert late_bonus['contents'] == {'module_definition_id':'laser', 'module_shards':10}
