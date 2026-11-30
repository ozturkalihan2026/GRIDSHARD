from datetime import timedelta
from types import SimpleNamespace

import pytest

from app import weekly_event_calendar as events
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


def test_prototype_reserves_a_week_but_cannot_become_playable_by_changing_the_date():
    planned = dict(event='gate-defense', season=6, week=2, status='planned')
    assert events.load_slots(dict(schema_version=1, windows=[planned])) == {(6, 2): ('gate-defense', 'planned')}
    with pytest.raises(ValueError, match='slot'):
        events.load_slots(dict(schema_version=1, windows=[dict(planned, status='ready')]))
