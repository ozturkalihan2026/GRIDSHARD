from datetime import timedelta

import pytest

from app import competition_control as control, free_economy_rewards, liveops_calendar as calendar, weekly_event_calendar as events
from app import current_storm_event as storm
from app.breakpoint_event import DUAL_ROUTE_PERIOD
from app.first_season_profile import PROFILE
from app.player_profile import PlayerProfile
from test_current_storm_rewards import victory


START = calendar.utc('2027-11-22T00:00:00Z')
END = calendar.utc('2027-12-20T00:00:00Z')
SECOND = timedelta(seconds=1)
pytestmark = pytest.mark.skipif(DUAL_ROUTE_PERIOD not in calendar.load_calendar().periods,
                               reason='Requires staged Season 11')


@pytest.fixture
def season_clock(monkeypatch):
    monkeypatch.setattr(control, '_s1_closeout_verified', True)
    monkeypatch.setattr(control, '_followup_closeouts', set())
    monkeypatch.setenv('GRIDSHARD_FREE_ECONOMY_FROM', free_economy_rewards.POLICY['earliest_effective_at'])
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', PROFILE['starts_at'])


def test_season_11_keeps_both_breaks_and_opens_each_event_at_its_exact_boundary(season_clock):
    assert not control.launch_status(START)['active']
    assert not control.released_season_content(DUAL_ROUTE_PERIOD, START)
    control.confirm_followup_closeout('gridshard_2027_10_18')
    for at in (START - events.WEEK, START - SECOND):
        status = control.launch_status(at)
        assert not status['active'] and calendar.utc(status['starts_at']) == START
        assert not control.released_season_content(DUAL_ROUTE_PERIOD, at)
    assert control.launch_status(START)['season_number'] == 11
    assert control.released_season_content(DUAL_ROUTE_PERIOD, START)
    activities = ('current_storm', 'gate_defense', 'breakpoint', 'signal_line')
    for week, activity in enumerate(activities):
        opens = START + week * events.WEEK
        closes = opens + events.WEEK
        assert events.current_period(activity, opens - SECOND) is None
        assert events.current_period(activity, opens)['id'] == DUAL_ROUTE_PERIOD
        assert events.current_period(activity, closes - SECOND)['id'] == DUAL_ROUTE_PERIOD
        assert events.current_period(activity, closes) is None
        assert sum(events.current_period(kind, opens) is not None for kind in activities) == 1
    rest = control.launch_status(END)
    assert not rest['active'] and calendar.utc(rest['starts_at']) == END + events.WEEK


def test_season_11_storm_earns_exactly_one_choice_each_day_and_delivers_after_close(season_clock):
    control.confirm_followup_closeout('gridshard_2027_10_18')
    player = PlayerProfile('s11-storm-pilot', 'Storm Pilot')
    before = player.circuit_credits, player.flux_shards
    close = START + events.WEEK
    for offset in range(7):
        now = START + timedelta(days=offset)
        assert storm.available(now)
        day = now.date().isoformat()
        assert storm.settle(player, victory(player.player_id, day), now, lambda: None)['day'] == day
        assert storm.settle(player, victory(player.player_id, day), now, lambda: pytest.fail('duplicate daily win')) is None

    saved = storm.status(player, close)
    assert not saved['can_start'] and len(saved['pending']) == 7
    for index, right in enumerate(saved['pending']):
        choice = 'credits' if index < 4 else 'flux'
        receipt = storm.claim(player, right['day'], choice, close, lambda: None)
        assert storm.claim(player, right['day'], choice, close, lambda: pytest.fail('duplicate claim')) == receipt
    assert storm.status(player, close) is None
    assert (player.circuit_credits, player.flux_shards) == (before[0] + 180, before[1] + 15)
