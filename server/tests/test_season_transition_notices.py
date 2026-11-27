from datetime import timedelta
from types import SimpleNamespace

import pytest

from app import main, release_announcements, season_transition_notices as transitions
from app.liveops_calendar import utc
from app.player_profile import PlayerProfile
from app.team_service import InMemoryTeamRepository, TeamService


@pytest.mark.parametrize(('index', 'starts_at', 'start_tr', 'reward_tr', 'reward_en'), [
    (0, '2026-12-28T00:00:00Z', '28 Aralık 2026', 'Manyetik Köprü', 'Magnetic Bridge'),
    (1, '2027-01-25T00:00:00Z', '25 Ocak 2027', 'Reaktör Kepengi', 'Reactor Shutter'),
])
def test_transition_is_system_only_and_respects_schedule_delivery_and_dismissal(
        monkeypatch, index, starts_at, start_tr, reward_tr, reward_en):
    item = transitions.CATALOG[index]
    program = dict(status='published', season_number=index + 2, starts_at=starts_at)
    monkeypatch.setattr(transitions, 'load_calendar', lambda: SimpleNamespace(periods={item['next_season_id']: program}))
    teams = TeamService(InMemoryTeamRepository())
    monkeypatch.setattr(main, 'team_service', teams)
    monkeypatch.setattr(main, '_events_view', lambda: {})
    player = PlayerProfile(player_id='season-mail', display_name='Season mail')
    scheduled = utc(item['publish_at'])
    clock = [scheduled - timedelta(seconds=1)]
    monkeypatch.setattr(main.player_profile_service, 'now', lambda: clock[0])

    def visible():
        view = main._reward_inbox_view(player)
        assert (view['announcement'] or {}).get('notice_id') != item['notice_id']
        return [notice for notice in view['notices'] if notice['notice_id'] == item['notice_id']]

    def unexpected_storage_read():
        pytest.fail('Read settlement storage before the first scheduled notice')

    if index == 0:
        assert transitions.active_season_transition_notices(clock[0], unexpected_storage_read) == []
    assert not visible()
    clock[0] = scheduled
    # One frozen competition result does not certify an entire season rollover.
    teams.close_competition_period('season_leaderboard', item['finished_season_id'], [], [])
    assert not visible()
    settled = scheduled + timedelta(minutes=2)
    teams.record_competition_season_settlement(item['finished_season_id'], settled)
    assert not visible()
    clock[0] = settled
    # Reload the repository facade to model a process restart.
    monkeypatch.setattr(main, 'team_service', TeamService(teams.repository))
    notice, = visible()
    assert notice['kind'] == 'announcement' and notice['delivery'] == 'system_mail'
    assert notice['created_at'] == settled.isoformat()
    assert f'Sezon {index + 1} sona erdi' in notice['title_tr']
    assert start_tr in notice['body_tr'] and '03.00' in notice['body_tr'] and reward_tr in notice['body_tr']
    assert reward_en in notice['body_en'] and '00:00 UTC' in notice['body_en']
    player.seen_inbox_notice_ids = (item['notice_id'],)
    assert visible()[0]['seen']
    player.dismissed_inbox_notice_ids = (item['notice_id'],)
    assert not visible()
    assert any(n['notice_id'] == item['notice_id'] for n in main._inbox_notices(player, include_dismissed=True))
    player.dismissed_inbox_notice_ids = ()
    program['status'] = 'draft'
    assert not visible()
    program['status'] = 'published'
    monkeypatch.setattr(transitions, 'CATALOG', (dict(item, status='withdrawn'),))
    assert not visible()


@pytest.mark.parametrize(('legacy_id', 'moment', 'version'), [
    ('preview-2-5-2-season-two', '2026-12-21T00:00:00Z', '2.5.2'),
    ('preview-2-6-0-season-three', '2027-01-18T00:00:00Z', '2.6.0'),
])
def test_existing_server_catalog_cannot_show_replaced_preview(monkeypatch, legacy_id, moment, version):
    now = utc(moment)
    sample = release_announcements.CATALOG['announcements'][0]
    row = dict(sample, notice_id=legacy_id, status='published', target_version=version,
               min_server_version=version, publish_at=moment, expires_at=(now + timedelta(days=7)).isoformat(),
               released_title_tr='Season preview')
    monkeypatch.setattr(release_announcements, 'CATALOG', {'announcements': [row]})
    assert release_announcements.active_announcements(version, now) == []
    assert release_announcements.pending_announcement(PlayerProfile(player_id='test', display_name='Test'), version, now) is None
