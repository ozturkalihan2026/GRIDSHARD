from datetime import datetime, timezone
from types import SimpleNamespace

from app import competition_control, liveops_calendar, main as gateway
from app.player_profile import PlayerProfile
from app.team_service import InMemoryTeamRepository, TeamService


S2 = dict(id='gridshard_2026_12_28', season_number=2, status='published',
          starts_at='2026-12-28T00:00:00Z', team_starts_at='2026-12-28T00:00:00Z', ends_at='2027-01-25T00:00:00Z')
S3 = dict(id='gridshard_2027_01_25', season_number=3, status='published',
          starts_at='2027-01-25T00:00:00Z', team_starts_at='2027-01-25T00:00:00Z', ends_at='2027-02-22T00:00:00Z')


def test_followup_worker_records_six_closures_and_rewards_without_logins(monkeypatch):
    teams = TeamService(repository=InMemoryTeamRepository())
    player = PlayerProfile(player_id='followup-fixture', display_name='Follow-up fixture')
    player.season_archives.append({'season_id':S2['id'], 'final_rating':800})
    player.weekly_reward_closures['2026-W53'] = {'position':1, 'minimum_met':True}
    confirmed = set()
    monkeypatch.setattr(liveops_calendar, 'load_calendar', lambda: SimpleNamespace(periods={S2['id']:S2}))
    monkeypatch.setattr(competition_control, 'released_season_content', lambda *_: True)
    monkeypatch.setattr(competition_control, '_followup_closeouts', confirmed)
    monkeypatch.setattr(gateway, 'team_service', teams)
    monkeypatch.setattr(gateway, '_real_competition_profiles', lambda: [player])
    monkeypatch.setattr(gateway, '_leaderboard_profile_rows', lambda: [])
    monkeypatch.setattr(gateway, '_team_tournament_final_standings', lambda _: [])
    monkeypatch.setattr(gateway, 'period_reward', lambda _source, _period, _position, base: base)
    monkeypatch.setattr(gateway, 'persist_player_data', lambda _: None)

    gateway._scheduled_followup_pass(datetime(2027, 1, 4, tzinfo=timezone.utc))
    assert set(teams.competition_reward_state()['closures']) == {'weekly_tournament:2026-W53'}
    assert not confirmed and player.reward_inbox == []

    at_end = datetime(2027, 1, 25, tzinfo=timezone.utc)
    gateway._scheduled_followup_pass(at_end)
    closures = teams.competition_reward_state()['closures']
    assert len(closures) == 6 and confirmed == {S2['id']}
    assert teams.competition_season_settlements() == {S2['id']: at_end.isoformat()}
    reward, = player.reward_inbox
    assert reward['period_id'] == S2['id'] and reward['source'] == 'season_leaderboard' and reward['position'] == 1
    gateway._scheduled_followup_pass(at_end)
    assert player.reward_inbox == [reward] and teams.competition_reward_state()['closures'] == closures


def test_s3_requires_the_s2_closure_in_production_even_when_content_is_ready(monkeypatch):
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', '2026-11-24T00:00:00Z')
    monkeypatch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', '2026-11-24T00:00:00Z')
    monkeypatch.setattr(competition_control, 'reviewed_followup', lambda *_: S3)
    monkeypatch.setattr(competition_control, '_s1_closeout_verified', True)
    monkeypatch.setattr(competition_control, '_followup_closeouts', set())
    monkeypatch.setattr(liveops_calendar, 'load_calendar', lambda: SimpleNamespace(periods={S2['id']:S2, S3['id']:S3}))
    monkeypatch.setattr(liveops_calendar, 'content_ready', lambda *_: True)
    start = datetime(2027, 1, 25, tzinfo=timezone.utc)
    assert not competition_control.launch_status(start)['active']
    competition_control.confirm_followup_closeout(S2['id'])
    assert competition_control.launch_status(start)['active']
    assert competition_control.launch_status(start, team=True)['active']
