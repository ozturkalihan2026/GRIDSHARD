from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import gate_daily, gate_defense_event, main
from app.auth import JsonIdentityRepository, ParticipantAuthService
from app.game.gate_defense import DEFENSE, WAVE_INTERVAL_MS, GateDefenseBattle
from app.game.engine import TICK_MS
from app.game.models import BattleCommand
from app.game.pvp_session import PvPSessionService
from app.player_data_store import InMemoryPlayerDataRepository, PlayerDataStoreService
from app.player_profile import PlayerProfile, PlayerProfileService
from app.player_settings import PlayerSettingsService
from app.player_statistics import PlayerStatisticsService
from app.postgres_team import PostgresTeamRepository
from app.team_service import InMemoryTeamRepository, JsonTeamRepository, TeamService
from test_postgres_social_api import social_db  # noqa: F401 -- shared isolated DB fixture


DAY = '2027-05-31'
START = datetime(2027, 5, 31, tzinfo=timezone.utc)
CLOSE = START + timedelta(days=1)
PERIOD = 'gridshard_2027_05_24'
POOL = ('laser', 'pulse_cannon', 'railgun', 'missile_launcher', 'drone_bay',
        'arc_cannon', 'burst_cannon', 'armor', 'shield', 'barrier')


def complete(run, elapsed_ms, kills, breaches=3, reason='gate_breach_limit'):
    run.state.elapsed_ms = elapsed_ms
    run.kills = kills
    run.breaches = breaches
    run._finish_battle(DEFENSE, run.player.player_id, False, reason, at_tick_end=False)
    return run.state


def request_session(player_id, daily=True):
    return {'player_id': player_id, 'gate_daily': daily, 'battle_pool_ids': ['client-proposal']}


def starts_for(owner, day=DAY, *, period=PERIOD):
    suffix = f':daily:{day}' if day else ''
    return GateDefenseBattle(POOL, battle_id=f'gate-defense-{period}{suffix}_{uuid4()}',
                             player_id=owner, season_id=period, daily_day=day)


def test_returning_gate_defense_awards_each_milestone_once_in_its_new_season():
    owner = 'gate-repeat'
    profile = PlayerProfile(player_id=owner, display_name='Gate pilot')
    baseline = (profile.circuit_credits, profile.flux_shards)
    for period in (PERIOD, 'gridshard_2027_11_22'):
        kills = complete(starts_for(owner, None, period=period), 59_999, 10)
        first = gate_defense_event.settle(profile, kills, lambda: None)
        assert first['contents'] == {'circuit_credits': 60, 'flux_shards': 6}
        survival = complete(starts_for(owner, None, period=period), 90_000, 10)
        second = gate_defense_event.settle(profile, survival, lambda: None)
        assert second['contents'] == {'circuit_credits': 120, 'flux_shards': 10}
        assert gate_defense_event.settle(profile, kills, lambda: pytest.fail('duplicate')) == first
        assert gate_defense_event.settle(profile, survival, lambda: pytest.fail('duplicate')) == second
        assert all(row['rewarded'] for row in gate_defense_event.view(profile, period)['milestones'])
    assert (profile.circuit_credits, profile.flux_shards) == (baseline[0] + 360, baseline[1] + 32)


def test_same_day_freezes_catalog_draws_and_automatic_cells_even_after_reload(tmp_path):
    path = tmp_path / 'teams.json'
    assert gate_daily.prepare(TeamService(JsonTeamRepository(path)), DAY, POOL) == POOL
    restored = TeamService(JsonTeamRepository(path))
    assert gate_daily.prepare(restored, DAY, POOL[::-1]) == POOL
    first, second = starts_for('red'), starts_for('blue')
    assert first.player.battle_pool.module_definition_ids == second.player.battle_pool.module_definition_ids
    inner = (first, second)
    for _ in range(4 * WAVE_INTERVAL_MS // TICK_MS):
        for run in inner:
            run.step()
    assert [unit.definition.id for unit in first.defense.modules.values()] == [
        unit.definition.id for unit in second.defense.modules.values()
    ]
    second.step()
    card = first.player.battle_pool.module_definition_ids[0]
    slots = []
    for run in inner:
        run.enqueue_command(BattleCommand(run.player.player_id, 'deploy_module', {'definition_id': card}))
        run.step()
        slots.append(next(unit.position for unit in run.player.modules.values() if unit.definition.id == card))
    assert slots[0] == slots[1]
    assert gate_daily.prepare(restored, '2027-06-01', POOL[::-1]) == POOL[::-1]


def test_ties_keep_equal_prizes_and_future_days_cannot_change_closed_ranks():
    service = TeamService(InMemoryTeamRepository())
    gate_daily.prepare(service, DAY, POOL)
    for owner, elapsed, kills, breaches in (
        ('A', 120_000, 17, 2), ('B', 120_000, 17, 2), ('C', 120_000, 17, 3), ('D', 120_000, 16, 0),
    ):
        profile = PlayerProfile(player_id=owner, display_name=owner)
        gate_daily.record(service, profile, complete(starts_for(owner), elapsed, kills, breaches), START)
    profile = PlayerProfile(player_id='A', display_name='A')
    for repeat, moment, reason in (
        (starts_for('A'), CLOSE, 'gate_breach_limit'),
        (starts_for('A', day=None), START, 'gate_breach_limit'),
        (starts_for('A'), START, 'player_forfeit'),
    ):
        gate_daily.record(service, profile, complete(repeat, 190_000, 24, reason=reason), moment)
    live = gate_daily.view(service, 'C', CLOSE - timedelta(milliseconds=1), available=True)
    assert [row['position'] for row in live['rows']] == [1, 1, 3, 4]
    assert live['your_position'] == 3 and live['rows'][0]['elapsed_ms'] == 120_000
    assert all('player_id' not in row for row in live['rows'])
    sent = []
    deliver = lambda *args: sent.append(args)
    gate_daily.close_due(service, CLOSE - timedelta(milliseconds=1), deliver, lambda _: True)
    assert not sent
    gate_daily.close_due(service, CLOSE, deliver, lambda _: True)
    gate_daily.close_due(service, CLOSE, deliver, lambda _: True)
    assert [(owner, position, prize['circuit_credits']) for owner, _, position, prize in sent] == [
        ('A', 1, 150), ('B', 1, 150), ('C', 3, 75),
    ]
    gate_daily.erase_player(service, 'A')
    previous = gate_daily.view(service, 'C', CLOSE, available=False)['previous']
    assert previous['your_position'] == 3 and all(row['display_name'] != 'A' for row in previous['rows'])


def test_signed_daily_admission_and_podium_chests_pay_only_when_opened(monkeypatch, tmp_path):
    clock = [START]
    profiles = PlayerProfileService(now_func=lambda: clock[0])
    repository = InMemoryPlayerDataRepository()
    stats, settings = PlayerStatisticsService(), PlayerSettingsService()
    store = PlayerDataStoreService(repository=repository, profile_service=profiles,
                                  statistics_service=stats, settings_service=settings)
    teams = TeamService(InMemoryTeamRepository())
    sessions = PvPSessionService()
    auth = ParticipantAuthService(JsonIdentityRepository(tmp_path / 'identities.json'), b'gate-daily-fixture-key-with-good-length')
    owners = ('gate-first', 'gate-second', 'gate-third', 'gate-fourth')
    headers = {}
    for owner in owners:
        result = auth.register_or_login(owner, (owner + '-device-key-') * 4)
        headers[owner] = {'Authorization': 'Bearer ' + result['access_token']}
        store.save_player(owner)
    for field, value in (
        ('player_profile_service', profiles), ('player_data_repository', repository),
        ('player_data_store_service', store), ('player_statistics_service', stats),
        ('player_settings_service', settings), ('team_service', teams),
        ('pvp_service', sessions), ('participant_auth_service', auth), ('RUNTIME_STRICT', False),
    ):
        monkeypatch.setattr(main, field, value)
    monkeypatch.setenv('GRIDSHARD_AUTH_REQUIRED', '1')
    monkeypatch.setattr(gate_defense_event, 'open_period', lambda _: PERIOD)

    async def no_ticks(_):
        pass

    monkeypatch.setattr(main.pvp_tick_runner, 'ensure_started', no_ticks)
    client = TestClient(main.app)
    path = '/local-ai/gate-defense/sessions'
    first = owners[0]
    assert client.post(path, json=request_session(first)).status_code == 401
    assert client.post(path, json=request_session(first), headers=headers[owners[1]]).status_code == 403

    for index, owner in enumerate(owners):
        opened = client.post(path, json=request_session(owner), headers=headers[owner])
        assert opened.status_code == 200, opened.text
        session_id = opened.json()['session_id']
        assert client.post(path, json=request_session(owner, daily=False), headers=headers[owner]).status_code == 409
        assert client.post(path, json=request_session(owner), headers=headers[owner]).json()['session_id'] == session_id
        run = sessions.get_session(session_id).engine
        main.process_completed_pvp_battle(complete(run, 130_000 - index * 10_000, 30 - index))

    board_path = '/local-ai/gate-defense/?player_id=' + first
    current = client.get(board_path, headers=headers[first]).json()['daily']
    assert current['your_position'] == 1 and len(current['rows']) == 4
    before_awards = {owner: profiles.get_or_create(owner).circuit_credits for owner in owners}
    clock[0] = CLOSE
    main._scheduled_gate_daily_pass()
    main._scheduled_gate_daily_pass()
    for index, (owner, credit) in enumerate(zip(owners, (150, 100, 75, 0)), 1):
        profile = profiles.get_or_create(owner)
        prize = [entry for entry in profile.reward_inbox if entry['source'] == gate_daily.SOURCE]
        assert profile.circuit_credits == before_awards[owner]
        assert len(prize) == bool(credit)
        if not credit:
            continue
        message, = prize
        assert message['position'] == index
        claim_path = f"/profile/{owner}/reward-inbox/{message['message_id']}/claim?chest_delivery=open"
        for _ in range(2):
            claimed = client.post(claim_path, json={'request_id': uuid4().hex}, headers=headers[owner])
            assert claimed.status_code == 200, claimed.text
            assert claimed.json()['opened_receipt']['rewards']['circuit_credits'] == credit
        assert profile.circuit_credits == before_awards[owner] + credit
        assert ('gate_keeper' in profile.unlocked_badge_ids) == (owner == first)
    assert client.get(board_path, headers=headers[first]).json()['daily']['previous']['your_position'] == 1


def test_daily_closing_rolls_back_standings_and_all_recipient_mail_together(social_db, monkeypatch):
    pool, players, _, owners = social_db
    teams = TeamService(PostgresTeamRepository(pool))
    monkeypatch.setattr(main, 'team_service', teams)
    monkeypatch.setattr(main.player_profile_service, '_now_func', lambda: CLOSE)
    with main._persistent_operation(owners):
        gate_daily.prepare(teams, DAY, POOL)
        for index, owner in enumerate(owners):
            run = starts_for(owner)
            gate_daily.record(teams, main._team_member_profile(owner),
                              complete(run, 140_000 - index * 10_000, 36), START)
    baseline = {owner: players.load(owner).profile for owner in owners}
    save = main.persist_player_data

    def fail_second(owner):
        save(owner)
        if owner == owners[1]:
            raise RuntimeError('interrupted podium delivery')

    with monkeypatch.context() as patch:
        patch.setattr(main, 'persist_player_data', fail_second)
        with pytest.raises(RuntimeError, match='interrupted podium delivery'):
            main._scheduled_gate_daily_pass()
    assert {owner: players.load(owner).profile for owner in owners} == baseline
    assert gate_daily.view(teams, owners[0], CLOSE, available=True)['previous'] is None

    main._scheduled_gate_daily_pass()
    revisions = {owner: players.load(owner).revision for owner in owners}
    main._scheduled_gate_daily_pass()
    assert {owner: players.load(owner).revision for owner in owners} == revisions
    for index, owner in enumerate(owners, 1):
        messages = [item for item in main._team_member_profile(owner).reward_inbox if item['source'] == gate_daily.SOURCE]
        assert len(messages) == 1 and messages[0]['position'] == index
    assert gate_daily.view(teams, owners[0], CLOSE, available=True)['previous']['your_position'] == 1
