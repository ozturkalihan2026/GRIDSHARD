"""The actual HTTP/progression boundary with disposable on-disk profiles."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from fastapi import HTTPException
import pytest

from app import challenge_rules, main as gateway
from app.auth import JsonIdentityRepository, ParticipantAuthService
from app.player_data_store import JsonFilePlayerDataRepository, PlayerDataStoreService
from app.player_profile import PlayerProfileService
from app.player_settings import PlayerSettingsService
from app.player_statistics import PlayerStatisticsService

OWNER = 'daily-challenge-fixture'
ROOT = f'/profile/{OWNER}/daily-challenge'
MIDNIGHT = datetime(2027, 1, 26, tzinfo=timezone.utc)


@pytest.fixture
def challenge(tmp_path, monkeypatch):
    clock = [datetime(2027, 1, 25, 12, tzinfo=timezone.utc)]
    profiles = PlayerProfileService(now_func=lambda: clock[0])
    repository = JsonFilePlayerDataRepository(tmp_path / 'players.json')
    store = PlayerDataStoreService(repository=repository, profile_service=profiles,
                                  settings_service=PlayerSettingsService(), statistics_service=PlayerStatisticsService())
    monkeypatch.setenv('GRIDSHARD_DAILY_CHALLENGE_LOCAL', '1')
    monkeypatch.delenv('GRIDSHARD_PAUSE_NEW_CONTENT', raising=False)
    monkeypatch.setattr(gateway, 'player_profile_service', profiles)
    monkeypatch.setattr(gateway, 'player_data_store_service', store)
    monkeypatch.setattr(gateway, 'player_data_repository', repository)
    return TestClient(gateway.app), clock, profiles, store


def opening(client, run, card='shield_breaker'):
    return client.post(f"{ROOT}/{run['id']}/resolve", json={'definition_id': card})


def test_first_success_survives_reload_and_repeat_only_improves_best(challenge):
    client, clock, profiles, store = challenge
    run = client.post(ROOT + '/start').json()
    assert run['problem_id'] == challenge_rules.PROBLEM_ID
    assert run['shield_scene'] == {'shield_hp': 24, 'target_hp': 360}
    assert tuple(run['deck']) == challenge_rules.PLAYER_DECK and run['seed'] == challenge_rules.PLACEMENT_SEED
    assert client.post(ROOT + '/start').json()['id'] == run['id']
    profile = profiles.get(OWNER)
    before = profile.circuit_credits, profile.flux_shards, profile.rating, profile.season_xp
    clock[0] += timedelta(seconds=2)
    response = opening(client, run)
    assert response.status_code == 200
    first = response.json()
    receipt = first['receipt']
    assert first['status'] == 'solved' and first['first_success']
    assert first['result']['shot'] == {'shield_before': 24, 'shield_after': 0, 'hp_before': 360, 'hp_after': 354,
                                       'shield_stripped': 10, 'shield_absorbed': 14, 'damage_blocked': 0}
    assert receipt['contents'] == {'circuit_credits': 20, 'flux_shards': 2}
    assert first['result']['at_ms'] == 2000

    profiles._profiles.clear()
    replay = opening(client, run).json()
    assert replay['replayed'] and replay['receipt'] == receipt
    again = client.post(ROOT + '/start').json()
    clock[0] += timedelta(milliseconds=500)
    repeat = opening(client, again).json()
    assert repeat['status'] == 'solved' and not repeat['first_success'] and repeat['receipt'] == receipt
    journal, = client.get(ROOT).json()['journal']
    assert journal['best_ms'] == 500
    assert store.repository.load(OWNER).profile['meta_progression_state']['circuit_credits'] == before[0] + 20
    profile = profiles.get(OWNER)
    assert (profile.circuit_credits, profile.flux_shards, profile.rating, profile.season_xp) == (
        before[0] + 20, before[1] + 2, *before[2:])


def test_prior_day_run_resumes_after_midnight_and_grants_prior_day(challenge):
    client, clock, profiles, _ = challenge
    clock[0] = MIDNIGHT - timedelta(seconds=2)
    run = client.post(ROOT + '/start').json()
    profiles._profiles.clear()
    clock[0] = MIDNIGHT + timedelta(seconds=1)
    current = client.get(ROOT).json()
    assert current['available'] and current['problem']['problem_id'] == 'repair-window'
    assert current['run']['id'] == run['id']
    assert client.post(ROOT + '/start').json()['id'] == run['id']
    solved = opening(client, run).json()
    assert solved['receipt']['id'] == 'daily-challenge:2027-01-25:shield-window'
    assert client.post(ROOT + '/start').json()['problem_id'] == 'repair-window'


def test_failed_cancelled_expired_and_forged_inputs_do_not_grant(challenge):
    client, clock, _, _ = challenge
    failed = client.post(ROOT + '/start').json()
    forged = client.post(f"{ROOT}/{failed['id']}/resolve", json={'definition_id': 'laser', 'solved': True})
    assert forged.status_code == 422
    assert opening(client, failed, 'railgun').status_code == 422
    attempt = opening(client, failed, 'laser').json()
    assert 'receipt' not in attempt and attempt['status'] == 'failed'
    assert attempt['result']['shot'] == {'shield_before': 24, 'shield_after': 19, 'hp_before': 360, 'hp_after': 360,
                                         'shield_stripped': 0, 'shield_absorbed': 5, 'damage_blocked': 7}
    assert opening(client, failed, 'laser').json()['replayed']
    assert opening(client, failed).status_code == 409
    cancelled = client.post(ROOT + '/start').json()
    assert client.post(f"{ROOT}/{cancelled['id']}/cancel").json()['status'] == 'cancelled'
    assert opening(client, cancelled).status_code == 409
    expired = client.post(ROOT + '/start').json()
    clock[0] += timedelta(milliseconds=challenge_rules.TIME_LIMIT_MS)
    assert client.get(ROOT).json()['run']['status'] == 'expired'
    assert opening(client, expired).status_code == 409
    assert client.get(ROOT).json()['journal'] == []


def test_concurrent_resolves_share_one_receipt(challenge):
    _, _, profiles, _ = challenge
    run = gateway.start_daily_challenge(OWNER)
    profile = profiles.get(OWNER)
    credits = profile.circuit_credits

    def resolve(_):
        request = gateway.DailyChallengeOpeningRequest(definition_id='shield_breaker')
        return gateway.resolve_daily_challenge(OWNER, run['id'], request)

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(resolve, range(4)))
    assert sum(not result.get('replayed') for result in responses) == 1
    assert all(result['receipt'] == responses[0]['receipt'] for result in responses)
    assert profile.circuit_credits == credits + 20


def test_failed_save_can_be_retried_without_double_credit(challenge, monkeypatch):
    _, _, profiles, store = challenge
    run = gateway.start_daily_challenge(OWNER)
    profile = profiles.get(OWNER)
    balance = profile.circuit_credits, profile.flux_shards
    request = gateway.DailyChallengeOpeningRequest(definition_id='shield_breaker')

    def fail(_):
        raise OSError('test storage failure')

    with monkeypatch.context() as patch:
        patch.setattr(store, 'save_player', fail)
        with pytest.raises(OSError):
            gateway.resolve_daily_challenge(OWNER, run['id'], request)
    assert (profile.circuit_credits, profile.flux_shards) == balance
    assert gateway.get_daily_challenge(OWNER)['run']['status'] == 'active'
    assert gateway.resolve_daily_challenge(OWNER, run['id'], request)['first_success']
    assert (profile.circuit_credits, profile.flux_shards) == (balance[0] + 20, balance[1] + 2)


def test_local_switch_admission_pause_and_signed_account_boundary(challenge, monkeypatch, tmp_path):
    client, _, _, _ = challenge
    monkeypatch.delenv('GRIDSHARD_DAILY_CHALLENGE_LOCAL')
    assert client.post(ROOT + '/start').status_code == 404
    monkeypatch.setenv('GRIDSHARD_DAILY_CHALLENGE_LOCAL', '1')
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT', 'daily_challenge')
    assert client.post(ROOT + '/start').status_code == 409
    monkeypatch.delenv('GRIDSHARD_PAUSE_NEW_CONTENT')
    run = client.post(ROOT + '/start').json()
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT', 'daily_challenge')
    assert opening(client, run).json()['first_success']
    assert client.post(ROOT + '/start').status_code == 409
    assert len(client.get(ROOT).json()['journal']) == 1

    auth = ParticipantAuthService(JsonIdentityRepository(tmp_path / 'identities.json'), b'challenge-test-identity-key-longer-than-32')
    monkeypatch.setattr(gateway, 'participant_auth_service', auth)
    monkeypatch.setenv('GRIDSHARD_AUTH_REQUIRED', '1')
    token = auth.register_or_login('other-player', 'd' * 40)['access_token']
    assert client.get(ROOT).status_code == 401
    assert client.get(ROOT, headers={'authorization': f'Bearer {token}'}).status_code == 403


def test_production_profile_remains_closed_even_with_local_switch(challenge, monkeypatch):
    monkeypatch.setattr(gateway, 'RUNTIME_STRICT', True)
    with pytest.raises(HTTPException) as error:
        gateway._daily_challenge_profile(OWNER)
    assert error.value.status_code == 404


@pytest.mark.parametrize('index,card,opening_ms,too_late_or_early', [
    (0, 'shield_breaker', 0, 12000), (1, 'repair', 2000, 5100), (2, 'cleanser', 0, 1800),
    (3, 'laser', 6000, 3000), (4, 'barrier', 0, 12000), (5, 'arc_cannon', 0, 12000),
    (6, 'emp', 0, 12000),
])
def test_seven_real_engine_solutions_need_their_own_mechanic(index, card, opening_ms, too_late_or_early):
    problem = challenge_rules.PROBLEMS[index]
    assert challenge_rules.play(problem, card, deploy_at_ms=opening_ms)['solved']
    assert not challenge_rules.play(problem, card, deploy_at_ms=too_late_or_early)['solved']
    assert not challenge_rules.play(problem, None)['solved']
    assert all(not challenge_rules.play(problem, other, deploy_at_ms=opening_ms)['solved']
               for other in problem.deck if other != card)


def test_full_week_has_seven_independent_receipts_and_never_loops(challenge):
    client, clock, profiles, _ = challenge
    before = gateway._daily_challenge_profile(OWNER).circuit_credits, profiles.get(OWNER).flux_shards
    ids = set()
    for index, card in enumerate(('shield_breaker', 'repair', 'cleanser', 'laser', 'barrier', 'arc_cannon', 'emp')):
        clock[0] = datetime(2027, 1, 25, 12, tzinfo=timezone.utc) + timedelta(days=index)
        started = client.post(ROOT + '/start').json()
        if card == 'laser':
            clock[0] += timedelta(seconds=6)
        result = opening(client, started, card).json()
        assert result['first_success']
        ids.add(result['receipt']['id'])
    clock[0] += timedelta(days=1)
    view = client.get(ROOT).json()
    assert not view['available'] and view['problem'] is None and len(view['journal']) == len(ids) == 7
    assert client.post(ROOT + '/start').status_code == 404
    profile = profiles.get(OWNER)
    assert (profile.circuit_credits, profile.flux_shards) == (before[0] + 140, before[1] + 14)
