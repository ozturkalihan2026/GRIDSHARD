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
    monkeypatch.setitem(weekly_event_calendar.SLOTS, (7, 2), ('breakpoint', 'planned'))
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


def _cleared_battle(player_id, period=PERIOD, *, route='shield'):
    battle = BreakpointBattle(battle_id=f'{breakpoint_event.SESSION_PREFIX}{period}_{uuid4()}',
                              player_id=player_id, season_id=period)
    for defender in battle.outer_defenders:
        battle.apply_damage(DEFENSE, defender.instance_id, defender.hp, ignore_shields=True)
    battle.step()
    battle.enqueue_command(BattleCommand(player_id, ROUTE_COMMANDS[route], {}))
    battle.step()
    battle.apply_damage(DEFENSE, battle.inner_core.instance_id, battle.inner_core.hp, ignore_shields=True)
    battle.step()
    assert battle.state.status == BattleStatus.FINISHED
    return battle.state


def test_a_real_clear_earns_once_and_survives_terminal_replay():
    profile = PlayerProfile('owner', 'Owner')
    state = _cleared_battle(profile.player_id)
    expected = breakpoint_event.reward_status(profile, PERIOD)['reward_tiers'][-1]['contents']
    module = expected['module_definition_id']
    before = profile.module_shards[module]
    persisted = []

    def persist():
        persisted.append(True)

    receipt = breakpoint_event.settle(profile, state, persist)
    assert receipt == {'battle_id': state.battle_id, 'contents': expected, 'tier': 'expert',
                       'elapsed_ms': state.finished_at_ms}
    assert breakpoint_event.settle(profile, restore_terminal(terminal_projection(state)), persist) == receipt
    assert breakpoint_event.settle(profile, _cleared_battle(profile.player_id), persist) is None
    assert profile.module_shards[module] == before + expected['module_shards']
    assert breakpoint_event.reward_for_battle(profile, state.battle_id) == receipt
    assert breakpoint_event.reward_status(profile, PERIOD)['rewarded']
    assert persisted == [True]


@pytest.mark.parametrize(('elapsed', 'tier', 'pieces'), [
    (55_000, 'expert', 25), (55_001, 'quick', 18), (75_000, 'quick', 18), (75_001, 'clear', 10),
])
def test_speed_boundaries_use_the_authoritative_finish_time(elapsed, tier, pieces):
    profile = PlayerProfile('owner', 'Owner')
    state = _cleared_battle(profile.player_id)
    state.finished_at_ms = elapsed
    receipt = breakpoint_event.settle(profile, state, lambda: None)
    assert receipt['tier'] == tier
    assert receipt['contents']['module_shards'] == pieces


def test_faster_later_wins_pay_only_the_difference_to_the_original_target():
    profile = PlayerProfile('owner', 'Owner')
    base = _cleared_battle(profile.player_id)
    base.finished_at_ms = 90_000
    first = breakpoint_event.settle(profile, base, lambda: None)
    module = first['contents']['module_definition_id']
    profile.preferred_battle_pool_ids = ['pulse_cannon']
    assert module != profile.preferred_battle_pool_ids[0]

    quick = _cleared_battle(profile.player_id)
    quick.finished_at_ms = 70_000
    before = profile.module_shards[module]
    second = breakpoint_event.settle(profile, quick, lambda: None)
    assert second['contents'] == {'module_definition_id': module, 'module_shards': 8}
    assert breakpoint_event.settle(profile, restore_terminal(terminal_projection(base)), lambda: None) == first
    assert breakpoint_event.settle(profile, restore_terminal(terminal_projection(quick)), lambda: None) == second
    assert profile.module_shards[module] == before + 8

    fast = _cleared_battle(profile.player_id)
    assert breakpoint_event.settle(profile, fast, lambda: None)['contents']['module_shards'] == 7
    assert profile.module_shards[module] == before + 15
    assert all(tier['claimed'] for tier in breakpoint_event.reward_status(profile, PERIOD)['reward_tiers'])


def test_a_legacy_receipt_counts_as_the_base_tier():
    profile = PlayerProfile('owner', 'Owner')
    base = _cleared_battle(profile.player_id)
    legacy = {'battle_id': base.battle_id, 'contents': breakpoint_event.reward_status(profile, PERIOD)['reward']}
    profile.daily_challenge_state[breakpoint_event.STATE_KEY] = {PERIOD: legacy}
    assert [tier['claimed'] for tier in breakpoint_event.reward_status(profile, PERIOD)['reward_tiers']] == [True, False, False]
    assert breakpoint_event.settle(profile, base, lambda: None) == legacy
    fast = _cleared_battle(profile.player_id)
    assert breakpoint_event.settle(profile, fast, lambda: None)['contents']['module_shards'] == 15
    assert breakpoint_event.reward_for_battle(profile, base.battle_id) == legacy


@pytest.mark.parametrize('second_elapsed', [54_000, 90_000])
def test_season_11_dual_route_badge_survives_replay_without_duplicate_payment(second_elapsed):
    profile = PlayerProfile('owner', 'Owner')
    period = breakpoint_event.DUAL_ROUTE_PERIOD
    first = _cleared_battle(profile.player_id, period, route='artillery')
    first.finished_at_ms = 90_000
    persisted = []

    def persist():
        persisted.append(True)

    assert breakpoint_event.settle(profile, first, persist)['tier'] == 'clear'
    assert breakpoint_event.reward_status(profile, period)['dual_route']['completed_routes'] == ['artillery']
    repeat = _cleared_battle(profile.player_id, period, route='artillery')
    repeat.finished_at_ms = 90_000
    assert breakpoint_event.settle(profile, repeat, persist) is None

    second = _cleared_battle(profile.player_id, period)
    second.finished_at_ms = second_elapsed
    replay = restore_terminal(terminal_projection(second))
    receipt = breakpoint_event.settle(profile, replay, persist)
    badge = breakpoint_event.DUAL_ROUTE_BADGE
    assert receipt['contents']['badge_id'] == badge
    assert receipt['contents'].get('module_shards', 0) == (15 if second_elapsed == 54_000 else 0)
    assert breakpoint_event.settle(profile, replay, persist) == receipt
    assert profile.unlocked_badge_ids == (badge,)
    assert breakpoint_event.reward_status(profile, period)['dual_route']['claimed']
    assert 'dual_route' not in breakpoint_event.reward_status(profile, PERIOD)
    assert persisted == [True, True]


def test_breakpoint_clock_pauses_in_route_selection():
    battle = BreakpointBattle(battle_id='clock', player_id='owner')
    for defender in battle.outer_defenders:
        battle.apply_damage(DEFENSE, defender.instance_id, defender.hp, ignore_shields=True)
    battle.step()
    elapsed = battle.state.elapsed_ms
    for _ in range(100):
        battle.step()
    assert battle.state.elapsed_ms == elapsed
    battle.enqueue_command(BattleCommand('owner', ROUTE_COMMANDS['shield'], {}))
    battle.step()
    assert battle.state.elapsed_ms > elapsed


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
