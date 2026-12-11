from copy import deepcopy
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app import breakpoint_event, eight_deployments_event, main as gateway, team_shared_goal
from app.game.engine import BattleEngine
from app.game.models import BattleEvent, BattleState, BattleStatus
from app.player_progression import PlayerProgressionService
from app.postgres_battle_results import BattleResultError, PostgresBattleResults, restore_terminal, terminal_projection
from app.telemetry import InMemoryTelemetryService
from app.player_profile import season_descriptor
from app.ad_rollout import AD_PROTOCOL, AdRollout
from app.store_verification import StoreVerifiers
from fastapi.testclient import TestClient
from tests.test_beta72_store_verification import _admob, _ssv_query
from test_postgres_persistent_operations import team_db, social_db  # noqa: F401
from test_postgres_social_api import erasure_db  # noqa: F401


def finished_state(a, b, match_type="ranked_pvp"):
    state = BattleState(
        battle_id="ledger-" + uuid4().hex, match_type=match_type,
        ranked_eligible=match_type == "ranked_pvp", account_player_ids=(a, b),
    )
    engine = BattleEngine(state)
    for owner in (a, b):
        engine.add_player(owner)
        engine.grant_module(owner, owner + "-laser", "laser")
    state.status = BattleStatus.FINISHED
    state.winner_player_id, state.loser_player_id = a, b
    state.finish_reason = "core_destroyed"
    state.finished_at_ms = state.elapsed_ms = 120_000
    state.result_summary = {a: {"damage_dealt": 900}, b: {"damage_dealt": 450}}
    state.events.append(BattleEvent("module_placed", 100, {"player_id": a, "module_id": a + "-laser"}))
    return state


@pytest.fixture
def battle_db(team_db, monkeypatch):
    pool, players, _, ids, _ = team_db
    monkeypatch.setattr(gateway, "player_progression_service", PlayerProgressionService(gateway.player_profile_service))
    monkeypatch.setattr(gateway, "telemetry_service", InMemoryTelemetryService())
    monkeypatch.setattr(gateway.product_analytics_service, "record", lambda *args, **kwargs: False)
    yield pool, players, ids, PostgresBattleResults(pool)
    with pool.transaction() as connection:
        connection.execute("DELETE FROM battle_results WHERE account_player_ids && %s", (list(ids),))


def test_terminal_facts_round_trip_without_executable_engine_state():
    state = finished_state("a", "b")
    projection = terminal_projection(state)
    assert terminal_projection(restore_terminal(deepcopy(projection))) == projection
    state.status = BattleStatus.RUNNING
    with pytest.raises(BattleResultError):
        terminal_projection(state)


def test_failed_grant_survives_ram_loss_and_recovery_is_exactly_once(battle_db, monkeypatch):
    pool, players, (a, b, _), ledger = battle_db
    week = datetime.now(timezone.utc).isocalendar()
    for owner in (a, b):
        profile = gateway.player_profile_service.get_or_create(owner)
        profile.weekly_tournament_registered_period = f"{week.year}-W{week.week:02d}"
        gateway.player_data_store_service.save_player(owner)
    state = finished_state(a, b)
    before = {owner: players.load(owner).to_dict() for owner in (a, b)}
    original = PostgresBattleResults.apply

    def fail_after_ledger_write(self, battle_id, results):
        original(self, battle_id, results)
        raise RuntimeError("injected after result writes")

    with monkeypatch.context() as patch:
        patch.setattr(PostgresBattleResults, "apply", fail_after_ledger_write)
        with pytest.raises(RuntimeError, match="injected"):
            gateway.process_completed_pvp_battle(state)
    for owner in (a, b):
        assert players.load(owner).to_dict() == before[owner]
        assert gateway.player_profile_service.get_or_create(owner).rating == before[owner]["profile"]["rating"]
        assert ledger.player_result(state.battle_id, owner) is None
    assert len(ledger.pending()) == 1
    assert state.battle_id not in gateway.player_progression_service._processed_battle_ids
    gateway.pvp_service._sessions.clear()
    gateway.player_profile_service._profiles.clear()
    gateway.player_statistics_service._statistics.clear()
    gateway._recover_pending_battle_results()
    assert ledger.pending() == []
    result = ledger.player_result(state.battle_id, a)
    assert result["rating_delta"] > 0
    assert result["circuit_credits_awarded"] > 0
    saved = {owner: players.load(owner).to_dict() for owner in (a, b)}
    assert saved[a]["statistics"]["total_matches"] == 1
    assert saved[a]["profile"]["meta_progression_state"]["weekly_tournament_trophies_earned"] == result["rating_delta"]
    monkeypatch.setattr(gateway, "player_progression_service", PlayerProgressionService(gateway.player_profile_service))
    gateway.process_completed_pvp_battle(state)
    assert {owner: players.load(owner).to_dict() for owner in (a, b)} == saved
    assert gateway.get_battle_progression(state.battle_id, a) == result
    assert gateway.get_post_match_sync(state.battle_id, a)["progression"] == result
    assert gateway.get_player_battle_history(a)["battles"][0]["battle_id"] == state.battle_id
    state.is_draw = True
    with pytest.raises(BattleResultError, match="farklı"):
        gateway.process_completed_pvp_battle(state)


@pytest.mark.parametrize("mode", ["friend_battle", "team_training", "team_tournament"])
def test_durable_accounting_keeps_training_and_team_rewards_separate(battle_db, mode):
    _, players, (a, b, _), ledger = battle_db
    state = finished_state(a, b, mode)
    before = players.load(a).profile
    gateway.process_completed_pvp_battle(state)
    after = players.load(a)
    result = ledger.player_result(state.battle_id, a)
    assert result["rating_delta"] == result["xp_awarded"] == result["circuit_credits_awarded"] == 0
    assert after.profile["rating"] == before["rating"]
    assert after.statistics["total_matches"] == 0
    assert result["team_tournament_points_awarded"] == (1 if mode == "team_tournament" else 0)
    assert after.profile["meta_progression_state"]["circuit_credits"] == before["meta_progression_state"]["circuit_credits"]


def test_missing_participant_cannot_be_recreated_by_pending_result(battle_db):
    _, players, (a, b, _), ledger = battle_db
    state = finished_state(a, b)
    ledger.record_terminal(state)
    players.delete(a)
    gateway._recover_pending_battle_results()
    assert players.load(a) is None
    assert ledger.pending() == []
    assert ledger.player_result(state.battle_id, b) is None


@pytest.mark.parametrize('event,period,credits,flux', [
    (breakpoint_event, 'gridshard_2027_07_05', 0, 0),
    (eight_deployments_event, 'gridshard_2027_08_09', 85, 4),
], ids=['breakpoint', 'eight-deployments'])
def test_fixed_event_reward_replays_once_after_transaction_failure(battle_db, monkeypatch, event, period, credits, flux):
    _, players, (owner, opponent, _), ledger = battle_db

    def victory():
        state = finished_state(owner, opponent, event.MATCH_TYPE)
        state.battle_id = f'{event.SESSION_PREFIX}{period}_{uuid4()}'
        state.season_id = period
        state.account_player_ids = (owner,)
        state.finished_at_ms = state.elapsed_ms = 80_000
        if event is eight_deployments_event:
            state.result_summary[owner][event.MATCH_TYPE] = {'used': 6}
        return state

    state = victory()
    before = players.load(owner).to_dict()
    original = PostgresBattleResults.apply

    def fail_after_reward_write(self, battle_id, result):
        original(self, battle_id, result)
        raise RuntimeError('injected event result failure')

    with monkeypatch.context() as patch:
        patch.setattr(PostgresBattleResults, 'apply', fail_after_reward_write)
        with pytest.raises(RuntimeError, match='injected event'):
            gateway.process_completed_pvp_battle(state)
    assert players.load(owner).to_dict() == before
    assert ledger.player_result(state.battle_id, owner) is None

    gateway.player_profile_service._profiles.clear()
    gateway._recover_pending_battle_results()
    receipt = ledger.player_result(state.battle_id, owner)['event_reward']
    reward = receipt['contents']
    module_id = reward['module_definition_id']
    after = players.load(owner).to_dict()
    old_wallet = before['profile']['meta_progression_state']['module_shards']
    new_wallet = after['profile']['meta_progression_state']['module_shards']
    assert new_wallet[module_id] - old_wallet.get(module_id, 0) == reward['module_shards']
    assert (reward.get('circuit_credits', 0), reward.get('flux_shards', 0)) == (credits, flux)
    assert after['profile']['meta_progression_state']['circuit_credits'] - before['profile']['meta_progression_state']['circuit_credits'] == credits
    assert after['profile']['engagement']['flux_shards'] - before['profile']['engagement']['flux_shards'] == flux
    assert after['statistics'] == before['statistics']

    gateway.process_completed_pvp_battle(state)
    repeat = victory()
    gateway.process_completed_pvp_battle(repeat)
    assert ledger.player_result(repeat.battle_id, owner)['event_reward'] is None
    assert players.load(owner).to_dict() == after


def test_supply_weekend_recovers_admitted_contribution_and_replays_claim_once(battle_db, monkeypatch):
    _, players, (owner, second, third), ledger = battle_db
    service = gateway.team_service
    period = 'gridshard_2027_07_05'
    team = service.create_team(owner, 'İkmal Hafta Sonu', uuid4().hex)['team_id']
    for player in (second, third):
        service.join_team(player, team, uuid4().hex)
        service.review_application(team_id=team, owner_id=owner, applicant_id=player, accept=True,
                                   request_id=uuid4().hex)

    def loss(player):
        state = finished_state(player, 'bot', 'arena_ai')
        state.season_id = state.team_supply_period = period
        state.player_team_ids = {player: team}
        state.account_player_ids = (player,)
        state.winner_player_id, state.loser_player_id = 'bot', player
        return state

    for player, count in ((owner, 3), (second, 3), (third, 1)):
        for _ in range(count):
            gateway.process_completed_pvp_battle(loss(player))
    last = loss(third)
    original = PostgresBattleResults.apply

    def fail_after_contribution(self, battle_id, results):
        original(self, battle_id, results)
        raise RuntimeError('injected Supply ledger failure')

    with monkeypatch.context() as patch:
        patch.setattr(PostgresBattleResults, 'apply', fail_after_contribution)
        with pytest.raises(RuntimeError, match='Supply ledger'):
            gateway.process_completed_pvp_battle(last)
    assert service.repository.load()['tournaments'][team_shared_goal.STORE][period]['teams'][team]['total'] == 7
    assert any(item.battle_id == last.battle_id and item.team_supply_period == period for item in ledger.pending())
    gateway._recover_pending_battle_results()
    gateway.process_completed_pvp_battle(last)
    pending = gateway.get_s5_progress(owner)['team_goal']
    assert pending['pending_rewards'][period] == {'circuit_credits': 30, 'flux_shards': 2}

    before = players.load(owner).profile
    receipt = gateway.claim_team_goal(owner, period)['receipt']
    assert gateway.claim_team_goal(owner, period)['receipt'] == receipt
    after = players.load(owner).profile
    assert after['meta_progression_state']['circuit_credits'] == before['meta_progression_state']['circuit_credits'] + 30
    assert after['engagement']['flux_shards'] == before['engagement']['flux_shards'] + 2


def test_ad_bonus_uses_durable_result_after_restart_once(battle_db, monkeypatch):
    _, players, (a, b, _), ledger = battle_db
    state = finished_state(a, b)
    gateway.process_completed_pvp_battle(state)
    original = ledger.player_result(state.battle_id, a)
    before = players.load(a).profile["meta_progression_state"]["circuit_credits"]
    monkeypatch.setattr(gateway, "player_progression_service", PlayerProgressionService(gateway.player_profile_service))
    monkeypatch.setattr(gateway, "AD_TEST_MODE", True)
    request = gateway.AdRewardRequest(provider="test", request_id=uuid4().hex)
    first = gateway.claim_battle_ad_reward(a, state.battle_id, request)
    second = gateway.claim_battle_ad_reward(a, state.battle_id, request)
    assert first["receipt"]["replayed"] is False
    assert second["receipt"]["replayed"] is True
    assert players.load(a).profile["meta_progression_state"]["circuit_credits"] == before + original["circuit_credits_awarded"]


def test_live_signed_ad_bonus_survives_cache_loss_and_response_retry(battle_db, erasure_db, monkeypatch):
    _, players, (a, b, _), ledger = battle_db
    verifier, key = _admob()
    monkeypatch.setattr(gateway, "STORE_VERIFIERS", StoreVerifiers(admob=verifier))
    monkeypatch.setattr(gateway, "AD_ROLLOUT", AdRollout("live"))
    monkeypatch.setattr(gateway, "AD_TEST_MODE", False)
    state = finished_state(a, b)
    gateway.process_completed_pvp_battle(state)
    result = ledger.player_result(state.battle_id, a)
    before = deepcopy(players.load(a).profile)
    claim = f"/profile/{a}/battles/{state.battle_id}/ad-reward"
    body = {"provider":"admob", "request_id":uuid4().hex,
            "ad_protocol":AD_PROTOCOL, "ad_platform":"android"}
    client = TestClient(gateway.app)
    headers = {}
    for owner in (a, b):
        secret, device = "ssv-fixture-" + "x" * 40, "ssv-fixture-device"
        gateway.participant_auth_service.reset_device_secret(owner, secret, device)
        session = gateway.participant_auth_service.register_or_login(owner, secret, device)
        headers[owner] = {"Authorization":"Bearer " + session["access_token"]}
    assert client.post(claim, json=body).status_code == 401
    assert client.post(claim, json=body, headers=headers[a]).status_code == 422
    assert players.load(a).profile == before
    assert client.get("/ads/admob/ssv?user_id=fake&signature=fake").status_code == 403
    transaction_id = uuid4().hex
    callback = _ssv_query(key, user_id=a, custom_data=state.battle_id, transaction_id=transaction_id)
    for _ in range(2):
        assert client.get("/ads/admob/ssv?" + callback).status_code == 200
    recorded = players.load(a).profile
    assert len(recorded["meta_progression_state"]["verified_ad_views"]) == 1
    assert recorded["meta_progression_state"]["circuit_credits"] == before["meta_progression_state"]["circuit_credits"]
    assert client.post(claim.replace(a, b), json=body, headers=headers[a]).status_code == 403
    assert client.post(claim.replace(a, b), json=body, headers=headers[b]).status_code == 422  # Not the SSV owner.
    gateway.player_profile_service._profiles.clear()
    monkeypatch.setattr(gateway, "player_progression_service", PlayerProgressionService(gateway.player_profile_service))
    first = client.post(claim, json=body, headers=headers[a])
    assert first.status_code == 200, first.text
    assert first.json()["receipt"]["replayed"] is False
    assert first.json()["receipt"]["xp"] == result["xp_awarded"]
    saved = players.load(a).profile
    assert saved["meta_progression_state"]["circuit_credits"] == before["meta_progression_state"]["circuit_credits"] + result["circuit_credits_awarded"]
    assert saved["rating"] == before["rating"]
    assert saved["meta_progression_state"]["verified_ad_views"][transaction_id]["claimed"] is True
    gateway.player_profile_service._profiles.clear()
    second = client.post(claim, json={**body, "request_id":uuid4().hex}, headers=headers[a])
    assert second.status_code == 200, second.text
    assert second.json()["receipt"]["replayed"] is True
    assert players.load(a).profile == saved  # Even a new retry ID cannot double the reward.


def test_pending_result_precedes_rollover_after_a_multi_period_outage(battle_db, monkeypatch):
    pool, players, (a, b, _), ledger = battle_db
    # The fixture explicitly opens seasons on Sep 28. Recover a result from
    # an active season, then cross multiple complete 28-day periods offline.
    completed = datetime(2026, 10, 25, 22, tzinfo=timezone.utc)
    rebooted = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)
    service = gateway.player_profile_service
    monkeypatch.setattr(service, "_now_func", lambda: completed)
    for owner in (a, b):
        # Start with an isolated old-period snapshot, not a real player.
        profile = service.get(owner)
        profile.season_archives.clear()
        profile.active_meta_season_id = season_descriptor(completed)["id"]
        # The fixture was created at today's clock. Replace its empty earned
        # snapshot too when constructing this synthetic historical period;
        # runtime must continue rejecting mismatched, unclosed season rights.
        assert not profile.season_reward_state.get("earned")
        profile.season_reward_state = {}
        profile.rating = profile.highest_rating = 4000
        profile.season_xp = 100
        week = completed.isocalendar()
        profile.weekly_tournament_registered_period = f"{week.year}-W{week.week:02d}"
        gateway.player_data_store_service.save_player(owner)
    state = finished_state(a, b)
    state.season_id = season_descriptor(completed)["id"]
    ledger.record_terminal(state)
    with pool.transaction() as connection:
        connection.execute("UPDATE battle_results SET completed_at=%s WHERE battle_id=%s", (completed, state.battle_id))
    service._profiles.clear()
    monkeypatch.setattr(service, "_now_func", lambda: rebooted)
    # This ordinary profile operation must drain the old result BEFORE it
    # archives the old season, even if no explicit maintenance task ran yet.
    gateway.get_profile(a)
    result = ledger.player_result(state.battle_id, a)
    saved = players.load(a).profile["meta_progression_state"]
    archive = saved["season_archives"][-1]
    assert archive["season_id"] == state.season_id
    assert archive["season_xp"] == 100 + result["xp_awarded"]
    assert archive["final_rating"] == result["rating_after"]
    assert players.load(a).profile["engagement"]["season_xp"] == 0
    assert saved["active_season_id"] == season_descriptor(rebooted)["id"]
    assert saved["weekly_tournament_trophies_earned"] == result["rating_delta"]
    assert players.load(a).statistics["total_matches"] == 1
    gateway.get_profile(a)
    assert players.load(a).statistics["total_matches"] == 1
