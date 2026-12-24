from copy import deepcopy
import json

import pytest

from tools import release_calendar as calendar


def document():
    return json.loads(calendar.SOURCE.read_text(encoding='utf-8'))


def test_preparation_preserves_s1_and_allows_a_verified_stability_release():
    value = document()
    calendar.validate(value)
    release = next(r for r in value['releases'] if r['version'] == '2.5.0')
    policy = release['server_transition_policy']
    assert policy['preserve_season_number'] == 1
    assert policy['not_before'] == '2026-11-24T00:00:00Z'
    assert policy['exact_window_status'] == 'not_scheduled'
    assert '03.00 TR' in calendar.transition_policy_summary(release)
    assert 'erken geçiş kararlılık kabulüne bağlı' in calendar.render(value, value['releases'])


@pytest.mark.parametrize('mutation', [
    {'not_before':'2026-11-23T00:00:00Z'},
    {'requires_stability_acceptance':False},
    {'exact_window_status':'scheduled'},
])
def test_unreviewed_or_premature_transition_policy_is_rejected(monkeypatch, mutation):
    value = document()
    backlog = json.loads((calendar.ROOT/'docs/planning/gridshard_development_backlog_v1.json').read_text(encoding='utf-8'))
    next(r for r in value['releases'] if r['version']=='2.5.0')['server_transition_policy'].update(mutation)
    next(r for r in backlog['release_plan'] if r['version']=='2.5.0')['server_transition_policy'].update(mutation)
    original = calendar.json.loads
    monkeypatch.setattr(calendar.json,'loads',lambda *args,**kwargs:deepcopy(backlog))
    with pytest.raises(ValueError, match='requires verified stability'):
        calendar.validate(value)
    monkeypatch.setattr(calendar.json,'loads',original)


def test_event_without_return_week_is_rejected(tmp_path, monkeypatch):
    schedule = json.loads(calendar.WEEKLY_EVENTS.read_text(encoding='utf-8'))
    revised = tmp_path / 'weekly.json'
    introduction = min(row['season'] for row in schedule['windows'] if row['event'] == 'gate-defense')
    schedule['windows'] = [row for row in schedule['windows']
                           if row['event'] != 'gate-defense' or row['season'] == introduction]
    revised.write_text(json.dumps(schedule), encoding='utf-8')
    monkeypatch.setattr(calendar, 'WEEKLY_EVENTS', revised)
    with pytest.raises(ValueError, match='return season: gate-defense'):
        calendar.validate(document())
