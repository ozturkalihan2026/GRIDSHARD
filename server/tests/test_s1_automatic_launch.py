"""Actual Tuesday S1 calendar, unattended closing and manual S2 intermission."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import main, first_season_profile as first, cosmetic_releases, player_profile
from app.competition_control import launch_status, first_season_bots
from app.competition_cycle import weekly_cycle
from app.cosmetic_releases import CosmeticReleaseRegistry, fingerprint
from app.player_profile import PlayerProfileService, SEASON_REWARD_TRACK
from app.player_progression import PlayerProgressionService
from app.player_data_store import JsonFilePlayerDataRepository, PlayerDataStoreService
from app.player_statistics import PlayerStatisticsService
from app.player_settings import PlayerSettingsService
from app.team_service import TeamService, JsonTeamRepository
from app.season_competition import build_events_view
from test_postgres_social_api import social_db  # noqa: F401
from test_season_entitlements import s1  # noqa: F401
from test_player_progression import finished_state


@pytest.fixture
def automatic_s1(monkeypatch, tmp_path):
    document = deepcopy(first.PROFILE)
    start = datetime.fromisoformat(document['starts_at'].replace('Z', '+00:00'))
    assert start == datetime(2026, 11, 24, tzinfo=timezone.utc)
    registry = CosmeticReleaseRegistry(cosmetic_releases.REGISTRY.document)
    for index, allocation in enumerate(document['cosmetic_allocations']):
        identity = f'automatic-s1-cosmetic-{index}'
        registry = registry.reserve(allocation['source'], allocation['period_id'], identity)
        registry = registry.publish(identity, now=start - timedelta(days=10))
    for index, week in enumerate(document['resource_weeks']):
        identity = f'automatic-s1-resource-{index}'
        placements = [dict(slot=p['position'], cosmetics={}, resources={k:v for k,v in p.items() if k != 'position'}) for p in week['prizes']]
        registry = registry.reserve_resources(week['period_id'], identity, placements)
        registry = registry.publish(identity, now=start - timedelta(days=10))
    document.update(status='published', release_checks={key:True for key in document['release_checks']})
    document['content_hash'] = fingerprint(document)
    monkeypatch.setattr(first, 'PROFILE', document)
    monkeypatch.setattr(first, 'REGISTRY', registry)
    monkeypatch.setattr(cosmetic_releases, 'REGISTRY', registry)
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', document['starts_at'])
    monkeypatch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', document['starts_at'])
    monkeypatch.setenv('GRIDSHARD_SEASON_AUTO_CYCLES', '1')
    monkeypatch.delenv('GRIDSHARD_OWNER_PLAYER_ID', raising=False)
    clock = [start]
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock[0] if tz else clock[0].replace(tzinfo=None)
    monkeypatch.setattr(main, 'datetime', Clock)
    descriptor = player_profile.season_descriptor
    monkeypatch.setattr(main, 'season_descriptor', lambda moment=None: descriptor(moment or clock[0]))
    profiles = PlayerProfileService(now_func=lambda:clock[0])
    repository = JsonFilePlayerDataRepository(tmp_path / 'players.json')
    store = PlayerDataStoreService(profile_service=profiles, statistics_service=PlayerStatisticsService(),
        settings_service=PlayerSettingsService(), repository=repository)
    teams = TeamService(JsonTeamRepository(tmp_path / 'teams.json'))
    monkeypatch.setattr(main, 'player_profile_service', profiles)
    monkeypatch.setattr(main, 'player_data_repository', repository)
    monkeypatch.setattr(main, 'player_data_store_service', store)
    monkeypatch.setattr(main, 'team_service', teams)
    monkeypatch.setattr(main, 'RUNTIME_STRICT', False)
    monkeypatch.setattr(main, 'persist_player_data', store.save_player)
    return clock, profiles, store, teams


def test_24_november_opening_four_full_weeks_and_manual_intermission(automatic_s1):
    clock, _, _, _ = automatic_s1
    start = clock[0]
    assert not launch_status(start - timedelta(microseconds=1))['active']
    assert launch_status(start)['active'] and launch_status(start, team=True)['active']
    for index in range(4):
        week = weekly_cycle(start + timedelta(days=index * 7, hours=12))
        assert week['starts_at'] == start + timedelta(days=index * 7)
        assert week['ends_at'] == start + timedelta(days=(index + 1) * 7)
        assert first_season_bots(period_id=week['id'])
        assert weekly_cycle(week['ends_at'] - timedelta(microseconds=1))['id'] == week['id']
        assert weekly_cycle(week['ends_at'])['id'] != week['id']
    end = start + timedelta(days=28)
    assert launch_status(end - timedelta(microseconds=1))['active']
    for current in (end, end + timedelta(days=6), end + timedelta(days=60)):
        assert launch_status(current)['intermission']
        assert not launch_status(current, team=True)['active']
        assert not first_season_bots(current)
    view = build_events_view([], end)
    assert not view['weekly_tournament']['registration_open']
    assert view['weekly_tournament']['standings'] == []


def test_s1_registration_distinguishes_account_eligibility_from_calendar(automatic_s1, monkeypatch):
    clock, profiles, _, teams = automatic_s1
    start = clock[0]
    monkeypatch.setenv('GRIDSHARD_OWNER_PLAYER_ID', 's1-admin')
    monkeypatch.setenv('GRIDSHARD_UNRANKED_PLAYER_IDS', 's1-admin,s1-excluded')
    monkeypatch.setenv('GRIDSHARD_AUTH_REQUIRED', '0')
    teams.create_team('s1-admin', 'Yoneticiler', 's1-admin-team')
    teams.create_team('s1-entrant', 'Devre Birligi', 's1-player-team')
    profile = profiles.get_or_create('s1-entrant')
    starting_credits = profile.circuit_credits
    client = TestClient(main.app)

    def register(kind, player_id, request_id):
        return client.post(f'/events/{kind}/register', json={'player_id':player_id, 'request_id':request_id})

    clock[0] = start - timedelta(seconds=1)
    for kind in ('weekly', 'team'):
        waiting = register(kind, profile.player_id, 'before-opening-' + kind)
        assert waiting.status_code == 422
        assert 'başlangıcı bekleniyor' in waiting.json()['detail']
    assert profile.circuit_credits == starting_credits

    clock[0] = start
    admin = client.get('/events', params={'player_id':'s1-admin'}).json()
    assert admin['weekly_tournament']['registration_open']
    assert admin['team_tournament']['registration_open']
    assert admin['viewer']['team_owner'] and admin['viewer']['competition_eligible']
    assert admin['viewer']['team_registration_open'] and not admin['viewer']['ranking_visible']
    for kind in ('weekly', 'team'):
        blocked = register(kind, 's1-excluded', 'excluded-' + kind)
        assert blocked.status_code == 403
        assert 'Derecesiz hesaplar' in blocked.json()['detail']

    view = client.get('/events', params={'player_id':profile.player_id}).json()
    assert view['viewer']['competition_eligible'] and view['viewer']['team_registration_open']
    fee = view['weekly_tournament']['entry_fee']
    weekly = register('weekly', profile.player_id, 'week-opening')
    assert weekly.status_code == 200 and weekly.json()['viewer']['weekly_registered']
    assert register('weekly', profile.player_id, 'week-retry').status_code == 200
    assert profiles.get_or_create(profile.player_id).circuit_credits == starting_credits - fee
    team = register('team', profile.player_id, 'team-opening')
    assert team.status_code == 200 and team.json()['viewer']['team_registered']
    assert profiles.get_or_create(profile.player_id).circuit_credits == starting_credits - fee

    owner = profiles.get_or_create('s1-admin', display_name='Uç')
    starting_owner_credits = owner.circuit_credits
    assert register('weekly', owner.player_id, 'owner-week').json()['viewer']['weekly_registered']
    assert register('weekly', owner.player_id, 'owner-week-retry').status_code == 200
    assert owner.circuit_credits == starting_owner_credits - fee
    owner_team = register('team', owner.player_id, 'owner-team')
    assert owner_team.status_code == 200
    assert owner_team.json()['viewer']['team_roster_member']
    assert owner_team.json()['viewer']['team_registered']

    battle = finished_state(battle_id='owner-arena-win', winner=owner.player_id)
    battle.players[owner.player_id] = battle.players.pop('a')
    battle.players[owner.player_id].player_id = owner.player_id
    battle.account_player_ids = (owner.player_id,)
    battle.loser_player_id = 'b'
    battle.match_type = 'arena_ai'
    PlayerProgressionService(profiles).process_finished_battle(battle, completed_at=clock[0])
    view = client.get('/events', params={'player_id':owner.player_id}).json()
    assert view['viewer']['weekly_trophies_earned'] > 0
    assert owner.player_id not in {row['player_id'] for row in view['weekly_tournament']['standings']}
    assert owner.player_id not in {row['player_id'] for row in main.get_leaderboards(owner.player_id)['trophies']}
    assert owner.player_id not in {member['player_id'] for row in view['team_tournament']['standings']
                                   for member in row['members']}
    assert owner.login_period_day not in owner.claimed_login_period_days

    clock[0] = start + timedelta(days=4)
    view = client.get('/events', params={'player_id':owner.player_id}).json()
    leg = view['viewer']['team_next_leg']
    assert leg is not None
    assert register('team', owner.player_id, 'owner-late-team').status_code == 422
    monkeypatch.setattr(main, '_create_matchmaking_ai_session', lambda *_args, **_kwargs: None)
    monkeypatch.setattr(main, '_create_unranked_social_session',
        lambda session_id, *players, **kwargs: {'session_id':session_id, 'players':players, **kwargs})
    checked_in = client.post(f"/events/team/fixtures/{leg['fixture_id']}/check-in",
        json={'player_id':owner.player_id, 'request_id':'owner-leg'})
    assert checked_in.status_code == 200, checked_in.text
    assert checked_in.json()['battle']['session_id'] == leg['battle_session_id']


def test_offline_player_earns_exactly_once_and_unclaimed_road_survives_closing_and_reload(automatic_s1):
    clock, profiles, store, teams = automatic_s1
    start = clock[0]
    human = profiles.get_or_create('offline-human')
    human.rating = 50000
    human.season_xp = SEASON_REWARD_TRACK[4]['required_xp']
    profiles.get_or_create(human.player_id)
    human.weekly_tournament_period = human.weekly_tournament_registered_period = '2026-W48'
    human.weekly_tournament_matches = 10
    human.weekly_tournament_wins = 10
    human.weekly_tournament_trophies_earned = 10000
    store.save_player(human.player_id)
    profiles._profiles.clear()  # No online player or HTTP endpoint drives the job.
    clock[0] = start + timedelta(days=7)
    main._scheduled_first_season_pass()
    winner = profiles.get(human.player_id)
    week_mail = next(m for m in winner.reward_inbox if m['source'] == 'weekly_tournament')
    assert week_mail['position'] == 1 and week_mail['chest']['module_shards'] == 36
    first_close = deepcopy(teams.competition_reward_state())
    main._scheduled_first_season_pass()
    assert teams.competition_reward_state() == first_close
    assert len(winner.reward_inbox) == 1
    clock[0] = start + timedelta(days=28)
    profiles._profiles.clear()
    main._scheduled_first_season_pass()
    final = deepcopy(teams.competition_reward_state())
    assert len(final['closures']) == 6  # Four weekly, one season, one team.
    assert final['season_settlements'] == {first.PROFILE['season_id']: clock[0].isoformat()}
    assert len(final['deferred']) == 4  # Three all-bot weeks and the all-bot team period.
    winner = profiles.get(human.player_id)
    assert winner.active_meta_season_id == 'gridshard_waiting'
    assert winner.season_archives[-1]['season_id'] == first.PROFILE['season_id']
    assert next(m for m in winner.reward_inbox if m['source'] == 'season_leaderboard')['position'] == 1
    assert any(m['source'] == 'season_road' for m in winner.reward_inbox)
    mails = deepcopy(winner.reward_inbox)
    profiles._profiles.clear()
    main._scheduled_first_season_pass()
    store.load_player(human.player_id)
    assert profiles.get(human.player_id).reward_inbox == mails
    assert teams.competition_reward_state() == final


def test_collected_and_pruned_competition_mail_cannot_be_recreated(automatic_s1):
    _, profiles, _, _ = automatic_s1
    human = profiles.get_or_create('claimed-human')
    identity = 'weekly_tournament:2026-W48:claimed-human'
    human.reward_inbox_receipts['old-collection'] = {'message_id':identity}
    assert not main._queue_competition_reward(human, source='weekly_tournament', period_id='2026-W48', position=1, prize={})
    assert not human.reward_inbox


@pytest.mark.parametrize('days_elapsed', [7, 28])
def test_pg_scheduled_closure_rolls_back_then_recovers_and_reloads_once(social_db, s1, monkeypatch, days_elapsed):
    from app.postgres_team import PostgresTeamRepository
    pool, players, _, ids = social_db
    clock = s1[0]
    monkeypatch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', first.PROFILE['starts_at'])
    clock[0] += timedelta(days=days_elapsed)
    class Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock[0]
    monkeypatch.setattr(main, 'datetime', Clock)
    monkeypatch.setattr(main.player_profile_service, '_now_func', lambda:clock[0])
    repository = PostgresTeamRepository(pool)
    original = repository.load()
    monkeypatch.setattr(main, 'team_service', TeamService(repository))
    before = deepcopy(main.team_service.competition_reward_state())
    snapshots = {p:deepcopy(players.load(p).profile) for p in ids}
    if days_elapsed == 28:
        target, method = main.team_service, 'record_competition_season_settlement'
    else:
        target, method = main, '_settle_first_season_rewards'
    settle = getattr(target, method)
    def interrupted(*args):
        settle(*args)
        raise RuntimeError('scheduled transaction interruption')
    monkeypatch.setattr(target, method, interrupted)
    try:
        with pytest.raises(RuntimeError, match='transaction interruption'):
            main._scheduled_first_season_pass()
        assert main.team_service.competition_reward_state() == before
        assert {p:players.load(p).profile for p in ids} == snapshots
        monkeypatch.setattr(target, method, settle)
        main._scheduled_first_season_pass()
        completed = deepcopy(main.team_service.competition_reward_state())
        if days_elapsed == 28:
            assert len(completed['closures']) == len(before['closures']) + 6
            assert completed['season_settlements'] == {first.PROFILE['season_id']: clock[0].isoformat()}
        else:
            assert len(completed['closures']) == len(before['closures']) + 1
            assert len(completed['deferred']) == len(before['deferred']) + 1
            assert completed['season_settlements'] == {}
        monkeypatch.setattr(main, 'team_service', TeamService(PostgresTeamRepository(pool)))
        main.player_profile_service._profiles.clear()
        main._scheduled_first_season_pass()
        assert main.team_service.competition_reward_state() == completed
    finally:
        payload = repository.load()
        payload['tournaments'] = original['tournaments']
        repository.save(payload)
