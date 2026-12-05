from datetime import timedelta
from types import SimpleNamespace

import pytest

from app import weekly_event_calendar as events
from app.first_season_profile import PROFILE
from app.liveops_calendar import utc


def test_rotating_slots_respect_the_season_gate_and_week_boundary(monkeypatch):
    dates = {3: '2027-02-08', 4: '2027-03-15', 5: '2027-04-19', 6: '2027-05-24'}
    starts = {number: utc(day + 'T00:00:00Z') for number, day in dates.items()}
    periods = {str(number): dict(id=str(number), season_number=number, status='published',
                                starts_at=start.isoformat(), ends_at=(start + timedelta(days=28)).isoformat())
               for number, start in starts.items()}
    monkeypatch.setattr(events, 'load_calendar', lambda: SimpleNamespace(periods=periods))
    opened = {'3', '4', '6'}
    monkeypatch.setattr(events, 'released_season_content', lambda identity, moment: identity in opened)

    repeat = starts[5] + timedelta(weeks=2)
    assert events.open_now('random_deck_event', starts[3])
    assert not events.open_now('random_deck_event', starts[3] + events.WEEK)
    assert not events.open_now('random_deck_event', starts[4])
    assert events.open_now('pve_expedition', starts[4])
    assert not events.open_now('random_deck_event', repeat)
    opened.add('5')
    assert not events.open_now('random_deck_event', repeat - timedelta(seconds=1))
    assert events.open_now('random_deck_event', repeat)
    assert not events.open_now('random_deck_event', repeat + events.WEEK)
    assert events.open_now('pve_expedition', starts[6] + timedelta(weeks=2))
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT', 'pve_expedition')
    assert not events.open_now('pve_expedition', starts[6] + timedelta(weeks=2))


def test_two_events_cannot_reserve_the_same_week():
    row = dict(event='random-deck', season=3, week=1, status='ready')
    with pytest.raises(ValueError, match='conflicting'):
        events.load_slots(dict(schema_version=1, windows=[row, dict(row, event='circuit-expedition')]))


def test_first_season_uses_the_reviewed_start_and_exclusive_end(monkeypatch):
    start = utc(PROFILE['starts_at'])
    random_deck = start + 2 * events.WEEK
    expedition = random_deck + events.WEEK
    monkeypatch.setattr(events, 'load_calendar', lambda: SimpleNamespace(periods={}))
    assert not events.in_window('random_deck_event', random_deck)
    monkeypatch.setitem(PROFILE, 'status', 'published')
    monkeypatch.setattr(events, 'launch_status', lambda at: {'active': True})
    monkeypatch.setattr(events, 'configured_start', lambda: None)
    assert not events.in_window('random_deck_event', random_deck)
    monkeypatch.setattr(events, 'configured_start', lambda: start)
    assert not events.in_window('random_deck_event', random_deck - timedelta(seconds=1))
    assert events.current_period('random_deck_event', random_deck)['id'] == PROFILE['season_id']
    assert not events.in_window('random_deck_event', expedition)
    assert events.current_period('pve_expedition', expedition)['id'] == PROFILE['season_id']
    assert not events.in_window('pve_expedition', expedition + events.WEEK)


def test_unknown_prototype_can_reserve_a_week_but_cannot_be_marked_ready():
    planned = dict(event='shared-circuit', season=6, week=2, status='planned')
    assert events.load_slots(dict(schema_version=1, windows=[planned])) == {(6, 2): ('shared-circuit', 'planned')}
    with pytest.raises(ValueError, match='slot'):
        events.load_slots(dict(schema_version=1, windows=[dict(planned, status='ready')]))


def test_directory_switches_to_the_next_window_on_the_exact_boundary():
    starts = {number: utc(day) for number, day in ((5, '2027-04-19T00:00:00Z'), (7, '2027-06-28T00:00:00Z'))}
    periods = [dict(season_number=number, status='published', starts_at=start.isoformat(),
                    ends_at=(start + 4 * events.WEEK).isoformat()) for number, start in starts.items()]
    end = starts[5] + events.WEEK
    live = events.activity_window('current-storm', end - timedelta(milliseconds=1), periods, active=True)
    later = events.activity_window('current-storm', end, periods, active=False)
    assert live['active'] and live['ends_at'] == live['refresh_at'] == end.isoformat()
    assert not later['active']
    assert later['starts_at'] == later['refresh_at'] == starts[7].isoformat()
    assert events.activity_window('current-storm', starts[7] + events.WEEK, periods, active=False)['starts_at'] is None


def test_gate_window_and_full_season_team_supply_stay_distinct(monkeypatch):
    start = utc('2027-04-19T00:00:00Z')
    next_season = utc('2027-05-24T00:00:00Z')
    periods = [
        dict(id=str(number), season_number=number, status='published', starts_at=moment.isoformat(),
             ends_at=(moment + 4 * events.WEEK).isoformat())
        for number, moment in ((5, start), (6, next_season))
    ]
    supply = events.activity_window('team-supply', start, periods, active=True)
    gate_start = next_season + events.WEEK
    gate_end = gate_start + events.WEEK
    monkeypatch.setattr(events, 'activity_periods', lambda: periods)
    monkeypatch.setattr(events, 'released_season_content', lambda identity, moment: identity == '6')
    assert not events.open_now('gate_defense', gate_start - timedelta(seconds=1))
    assert events.open_now('gate_defense', gate_start)
    assert events.open_now('gate_defense', gate_end - timedelta(seconds=1))
    assert not events.open_now('gate_defense', gate_end)
    gate = events.activity_window('gate-defense', gate_start, periods, active=True)
    assert supply['starts_at'] == start.isoformat()
    assert supply['ends_at'] == (start + 4 * events.WEEK).isoformat()
    assert gate['active'] and not gate['planned']
    assert gate['starts_at'] == gate_start.isoformat()
    assert gate['ends_at'] == gate_end.isoformat()
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT', 'gate_defense')
    assert not events.open_now('gate_defense', gate_start)
