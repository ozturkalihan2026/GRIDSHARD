from datetime import timedelta
from uuid import uuid4

import pytest

from app import breakpoint_event, weekly_event_calendar
from app.game.breakpoint import DEFENSE, ROUTE_COMMANDS, BreakpointBattle
from app.game.models import BattleCommand, BattleStatus
from app.liveops_calendar import utc
from app.player_profile import PlayerProfile
from app.postgres_battle_results import restore_terminal, terminal_projection


PERIOD = 'gridshard_2027_07_05'
OPEN = utc('2027-07-12T00:00:00Z')


def test_breakpoint_requires_the_released_slot_and_closes_at_its_end(monkeypatch):
    season = {'id': PERIOD, 'season_number': 7, 'status': 'published',
              'starts_at': '2027-07-05T00:00:00Z', 'ends_at': '2027-08-02T00:00:00Z'}
    monkeypatch.setattr(weekly_event_calendar, 'activity_periods', lambda: [season])
    monkeypatch.setattr(weekly_event_calendar, '_period_content_released', lambda period, moment: True)
    window = weekly_event_calendar.activity_window('breakpoint', OPEN - timedelta(seconds=1), [season], active=False)
    assert window['planned'] and utc(window['starts_at']) == OPEN
    assert breakpoint_event.open_period(OPEN) is None
    monkeypatch.setitem(weekly_event_calendar.SLOTS, (7, 2), ('breakpoint', 'ready'))
    assert breakpoint_event.open_period(OPEN - timedelta(seconds=1)) is None
    assert breakpoint_event.open_period(OPEN) == PERIOD
    assert breakpoint_event.open_period(OPEN + timedelta(days=7) - timedelta(seconds=1)) == PERIOD
    assert breakpoint_event.open_period(OPEN + timedelta(days=7)) is None
    monkeypatch.setattr(breakpoint_event, 'paused', lambda kind: True)
    assert breakpoint_event.open_period(OPEN) is None


def _cleared_battle(player_id, period=PERIOD):
    battle = BreakpointBattle(battle_id=f'{breakpoint_event.SESSION_PREFIX}{period}_{uuid4()}',
                              player_id=player_id, season_id=period)
    for defender in battle.outer_defenders:
        battle.apply_damage(DEFENSE, defender.instance_id, defender.hp, ignore_shields=True)
    battle.step()
    battle.enqueue_command(BattleCommand(player_id, ROUTE_COMMANDS['shield'], {}))
    battle.step()
    battle.apply_damage(DEFENSE, battle.inner_core.instance_id, battle.inner_core.hp, ignore_shields=True)
    battle.step()
    assert battle.state.status == BattleStatus.FINISHED
    return battle.state


def test_a_real_clear_earns_once_and_survives_terminal_replay():
    profile = PlayerProfile('owner', 'Owner')
    state = _cleared_battle(profile.player_id)
    expected = breakpoint_event.reward_status(profile, PERIOD)['reward']
    module = expected['module_definition_id']
    before = profile.module_shards[module]
    persisted = []

    def persist():
        persisted.append(True)

    receipt = breakpoint_event.settle(profile, state, persist)
    assert receipt == {'battle_id': state.battle_id, 'contents': expected}
    assert breakpoint_event.settle(profile, restore_terminal(terminal_projection(state)), persist) == receipt
    assert breakpoint_event.settle(profile, _cleared_battle(profile.player_id), persist) is None
    assert profile.module_shards[module] == before + expected['module_shards']
    assert breakpoint_event.reward_for_battle(profile, state.battle_id) == receipt
    assert breakpoint_event.reward_status(profile, PERIOD)['rewarded']
    assert persisted == [True]


def test_preview_forfeit_and_failed_persistence_leave_no_reward():
    profile = PlayerProfile('owner', 'Owner')
    before = profile.module_shards.copy(), profile.universal_module_shards

    def fail():
        raise RuntimeError('storage unavailable')

    assert breakpoint_event.settle(profile, _cleared_battle(profile.player_id, period='preview'), fail) is None
    state = _cleared_battle(profile.player_id)
    state.finish_reason = 'forfeit_battle'
    assert breakpoint_event.settle(profile, state, fail) is None
    state.finish_reason = 'core_destroyed'
    with pytest.raises(RuntimeError, match='storage unavailable'):
        breakpoint_event.settle(profile, state, fail)
    assert (profile.module_shards, profile.universal_module_shards) == before
    assert not breakpoint_event.reward_status(profile, PERIOD)['rewarded']
    assert breakpoint_event.settle(profile, state, lambda: None)
