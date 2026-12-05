"""Real transaction/cache tests. Only the isolated social_db fixture is used."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from threading import Barrier
from uuid import uuid4
from datetime import datetime, timedelta, timezone

import pytest

from app import main as gateway
from app import release_announcements as announcements
from app.postgres_team import PostgresTeamRepository
from app.team_service import TeamService
from app.store_catalog import process_purchase
from app.premium_reward_recovery import POLICY_VERSION, wallet_snapshot
from app.player_profile import SEASON_PREMIUM_REWARD_TRACK, SEASON_REWARD_TRACK
from fastapi import HTTPException
from test_postgres_social_api import social_db  # noqa: F401 -- shared guarded DB fixture
from test_postgres_social_api import erasure_db  # noqa: F401


def test_announcement_ack_rolls_back_and_survives_cache_loss(social_db, monkeypatch):
    _, players, _, (player, _, _) = social_db
    # Persistence must survive campaign replacement/expiry. Use an explicit
    # published popup fixture rather than a particular production notice ID.
    identity = 'preview-persistence-fixture'
    item = deepcopy(announcements.CATALOG['announcements'][0])
    item.pop('superseded_by', None)  # This fixture is an independent one-item campaign.
    major, minor, _ = map(int, gateway.VERSION.split('.'))
    item.update(notice_id=identity, status='published', delivery='popup_and_system',
                target_version=f'{major}.{minor + 1}.0', publish_at='2026-11-04T00:00:00Z')
    monkeypatch.setattr(announcements, 'CATALOG',
                        announcements.validate({'schema_version':1, 'announcements':[item]}))
    monkeypatch.setattr(gateway.player_profile_service, '_now_func',
                        lambda: datetime(2026, 11, 5, tzinfo=timezone.utc))
    before = deepcopy(players.load(player).profile)
    assert gateway._reward_inbox_view(gateway.player_profile_service.get_or_create(player))['announcement']['notice_id'] == identity
    save = gateway.persist_player_data
    def fail_after_save(player_id):
        save(player_id)
        raise RuntimeError('injected announcement write failure')
    with monkeypatch.context() as patch:
        patch.setattr(gateway, 'persist_player_data', fail_after_save)
        with pytest.raises(RuntimeError, match='announcement write failure'):
            gateway.acknowledge_release_announcement(player, identity)
    assert players.load(player).profile == before
    assert gateway.acknowledge_release_announcement(player, identity)['announcement'] is None
    saved = deepcopy(players.load(player).profile)
    gateway.player_profile_service._profiles.clear()
    assert gateway.acknowledge_release_announcement(player, identity)['announcement'] is None
    assert players.load(player).profile == saved
    assert saved['meta_progression_state']['acknowledged_announcement_ids'] == [identity]


def test_inbox_collect_and_open_rolls_back_then_replays_original_core_receipt(social_db, monkeypatch):
    _, players, _, (player, _, _) = social_db
    message_id = 'fixed-core-' + uuid4().hex
    with gateway._store_economy_transaction(player):
        profile = gateway.player_profile_service.get_or_create(player)
        profile.core_shards_by_type.setdefault('core_resonance', 0)
        profile.reward_inbox.append(dict(message_id=message_id, status='unclaimed', source='season_leaderboard',
            chest=dict(chest_tier='gold', circuit_credits=100, core_type_id='core_resonance', core_shards=3)))
        gateway.persist_player_data(player)
    before = deepcopy(players.load(player).profile)
    core_before = profile.core_shards_by_type['core_resonance']
    request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    with monkeypatch.context() as patch:
        def fail(*args):
            raise RuntimeError('injected inbox open persistence failure')
        patch.setattr(gateway, 'persist_player_data', fail)
        with pytest.raises(RuntimeError, match='inbox open persistence failure'):
            gateway.claim_reward_inbox_item(player, message_id, request, chest_delivery='open')
    assert players.load(player).profile == before
    result = gateway.claim_reward_inbox_item(player, message_id, request, chest_delivery='open')
    gateway.player_profile_service._profiles.pop(player)
    gateway.player_data_store_service.load_player(player)
    replay = gateway.claim_reward_inbox_item(player, message_id, request, chest_delivery='open')
    assert replay['opened_receipt'] == result['opened_receipt']
    assert gateway.player_profile_service.get_or_create(player).core_shards_by_type['core_resonance'] == core_before + 3


def test_random_deck_win_reward_recovers_from_a_pending_postgres_result(social_db, monkeypatch):
    from app.game.models import BattleState, BattleStatus, PlayerBattleState
    from app.postgres_battle_results import PostgresBattleResults
    from app.random_deck_event import MATCH_TYPE, SESSION_PREFIX

    pool, players, _, (player, _, _) = social_db
    battle_id = SESSION_PREFIX + '2027-01-25_' + uuid4().hex
    battle = BattleState(battle_id=battle_id, match_type=MATCH_TYPE, account_player_ids=(player,),
                         ranked_eligible=False, status=BattleStatus.FINISHED, winner_player_id=player,
                         loser_player_id='bot', finish_reason='core_destroyed',
                         players={owner: PlayerBattleState(player_id=owner) for owner in (player, 'bot')})
    before = deepcopy(players.load(player).profile)
    save = gateway.persist_player_data

    def fail_after_save(player_id):
        save(player_id)
        raise RuntimeError('injected random deck write failure')

    with monkeypatch.context() as patch:
        patch.setattr(gateway, 'persist_player_data', fail_after_save)
        with pytest.raises(RuntimeError, match='random deck write failure'):
            gateway._process_durable_battle_result(battle)
    assert players.load(player).profile == before
    assert any(item.battle_id == battle_id for item in PostgresBattleResults(pool).pending())

    gateway.player_profile_service._profiles.pop(player, None)
    gateway._drain_pending_battle_results()
    saved = players.load(player).profile
    assert saved['meta_progression_state']['circuit_credits'] == before['meta_progression_state']['circuit_credits'] + 30
    assert saved['engagement']['flux_shards'] == before['engagement']['flux_shards'] + 3
    assert saved['meta_progression_state']['daily_challenge_state']['random_deck_rewards']['2027-01-25']['battle_id'] == battle_id
    gateway._process_durable_battle_result(battle)
    assert players.load(player).profile == saved


def test_current_storm_choice_recovers_after_rollback_and_can_only_be_spent_once(social_db, monkeypatch):
    from app.current_storm_event import MATCH_TYPE, SESSION_PREFIX
    from app.game.models import BattleState, BattleStatus, PlayerBattleState
    from app.postgres_battle_results import PostgresBattleResults

    pool, players, _, (player, _, _) = social_db
    day = "2027-04-25"
    battle = BattleState(
        battle_id=f"{SESSION_PREFIX}{day}_{uuid4()}", match_type=MATCH_TYPE, account_player_ids=(player,),
        ranked_eligible=False, status=BattleStatus.FINISHED, winner_player_id=player, loser_player_id="bot",
        finish_reason="core_destroyed", players={owner: PlayerBattleState(owner) for owner in (player, "bot")},
    )
    before = deepcopy(players.load(player).profile)
    save = gateway.persist_player_data

    def fail_after_save(owner):
        save(owner)
        raise RuntimeError("injected Storm save failure")

    with monkeypatch.context() as patch:
        patch.setattr(gateway, "persist_player_data", fail_after_save)
        with pytest.raises(RuntimeError, match="Storm save failure"):
            gateway.process_completed_pvp_battle(battle)
    assert players.load(player).profile == before
    assert any(item.battle_id == battle.battle_id for item in PostgresBattleResults(pool).pending())
    gateway._drain_pending_battle_results()
    earned = deepcopy(players.load(player).profile)
    assert earned["meta_progression_state"]["daily_challenge_state"]["current_storm_rewards"][day]["battle_id"] == battle.battle_id

    request = gateway.CurrentStormRewardRequest(option_id="credits")
    with monkeypatch.context() as patch:
        patch.setattr(gateway, "persist_player_data", fail_after_save)
        with pytest.raises(RuntimeError, match="Storm save failure"):
            gateway.claim_current_storm(player, day, request)
    assert players.load(player).profile == earned
    receipt = gateway.claim_current_storm(player, day, request)["receipt"]
    gateway.player_profile_service._profiles.clear()
    assert gateway.claim_current_storm(player, day, request)["receipt"] == receipt
    assert players.load(player).profile["meta_progression_state"]["circuit_credits"] == (
        before["meta_progression_state"]["circuit_credits"] + 45
    )


def test_mirror_reward_replays_after_rollback_and_concurrent_claims_pay_once(social_db, monkeypatch):
    from app import mirror_circuit_event as mirror
    from app.game.models import BattleState, BattleStatus, PlayerBattleState
    from app.postgres_battle_results import PostgresBattleResults

    pool, players, _, (owner, _, _) = social_db
    period = 'gridshard_2027_05_24'
    battle = BattleState(
        battle_id=f'{mirror.SESSION_PREFIX}{period}_{uuid4()}', season_id=period, match_type=mirror.MATCH_TYPE,
        account_player_ids=(owner,), ranked_eligible=False, status=BattleStatus.FINISHED, winner_player_id=owner,
        loser_player_id='bot', finish_reason='core_destroyed',
        players={player: PlayerBattleState(player) for player in (owner, 'bot')},
    )
    before = deepcopy(players.load(owner).profile)
    save = gateway.persist_player_data

    def fail_after_save(player):
        save(player)
        raise RuntimeError('interrupted Mirror write')

    with monkeypatch.context() as patch:
        patch.setattr(gateway, 'persist_player_data', fail_after_save)
        with pytest.raises(RuntimeError, match='interrupted Mirror write'):
            gateway.process_completed_pvp_battle(battle)
    assert players.load(owner).profile == before
    assert any(item.battle_id == battle.battle_id for item in PostgresBattleResults(pool).pending())
    gateway._drain_pending_battle_results()
    earned = deepcopy(players.load(owner).profile)
    balance = gateway.player_profile_service.get_or_create(owner).module_shards.copy()
    request = gateway.CurrentStormRewardRequest(option_id='defense')

    with monkeypatch.context() as patch:
        patch.setattr(gateway, 'persist_player_data', fail_after_save)
        with pytest.raises(RuntimeError, match='interrupted Mirror write'):
            gateway.claim_mirror_circuit(owner, period, request)
    assert players.load(owner).profile == earned

    gate = Barrier(2)

    def claim():
        gate.wait(timeout=5)
        return gateway.claim_mirror_circuit(owner, period, request)['receipt']

    with ThreadPoolExecutor(max_workers=2) as executor:
        first, second = list(executor.map(lambda _: claim(), range(2)))
    assert first == second
    gateway.player_profile_service._profiles.clear()
    contents = first['rewards']
    card = contents['module_definition_id']
    actual = gateway._team_member_profile(owner).module_shards
    assert actual == {**balance, card: balance.get(card, 0) + contents['module_shards']}


def test_team_supply_replays_one_terminal_contribution_and_pays_once_across_concurrent_claims(team_db, monkeypatch):
    from app import postgres_battle_results, team_shared_goal
    from app.current_storm_event import MATCH_TYPE, SESSION_PREFIX
    from app.game.models import BattleState, BattleStatus, PlayerBattleState

    pool, players, _, (owner, other, _), service = team_db
    period = "gridshard_2027_04_19"
    start = datetime(2027, 4, 19, tzinfo=timezone.utc)
    moment = start

    class SettlementClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return moment

    monkeypatch.setattr(postgres_battle_results, "datetime", SettlementClock)
    monkeypatch.setattr(gateway.player_profile_service, "_now_func", lambda: moment)
    monkeypatch.setattr(team_shared_goal, "active_period",
                        lambda at: period if start <= at < start + timedelta(days=28) else None)
    team = service.create_team(owner, "İkmal Test Devresi", uuid4().hex)["team_id"]
    before = deepcopy(players.load(owner).profile)

    def storm_win(day):
        return BattleState(
            battle_id=f"{SESSION_PREFIX}{day.date()}_{uuid4()}", season_id=period, match_type=MATCH_TYPE,
            account_player_ids=(owner,), player_team_ids={owner: team}, ranked_eligible=False,
            status=BattleStatus.FINISHED, winner_player_id=owner, loser_player_id="bot", finish_reason="core_destroyed",
            players={actor: PlayerBattleState(actor) for actor in (owner, "bot")},
        )

    first = storm_win(moment)
    apply = postgres_battle_results.PostgresBattleResults.apply

    def fail_after_settlement(ledger, battle_id, results):
        apply(ledger, battle_id, results)
        raise RuntimeError("injected team settlement failure")

    with monkeypatch.context() as patch:
        patch.setattr(postgres_battle_results.PostgresBattleResults, "apply", fail_after_settlement)
        with pytest.raises(RuntimeError, match="team settlement failure"):
            gateway.process_completed_pvp_battle(first)
    assert players.load(owner).profile == before
    stored = service.repository.load()["tournaments"]
    assert team_shared_goal.STORE not in stored or period not in stored[team_shared_goal.STORE]
    ledger = postgres_battle_results.PostgresBattleResults(pool)
    assert any(state.battle_id == first.battle_id and state.player_team_ids == {owner: team} for state in ledger.pending())
    gateway._drain_pending_battle_results()
    gateway.process_completed_pvp_battle(first)
    gateway.process_completed_pvp_battle(storm_win(moment))
    assert gateway.get_s5_progress(owner)["team_goal"]["current"]["total"] == 1

    for day in range(1, 5):
        moment = start + timedelta(days=day)
        gateway.process_completed_pvp_battle(storm_win(moment))
    moment = start + timedelta(days=28)
    assert gateway.get_s5_progress(owner)["team_goal"]["pending"] == [period]
    with pytest.raises(HTTPException) as invalid:
        gateway.claim_team_goal(other, period)
    assert invalid.value.status_code == 409

    start_claims = Barrier(2)

    def claim_from_device():
        start_claims.wait(timeout=5)
        return gateway.claim_team_goal(owner, period)["receipt"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = [executor.submit(claim_from_device) for _ in range(2)]
        first_receipt, second_receipt = [result.result(timeout=10) for result in results]
    assert first_receipt == second_receipt
    assert first_receipt["rewards"] == {"circuit_credits": 120, "flux_shards": 9}
    saved = players.load(owner).profile
    assert saved["meta_progression_state"]["circuit_credits"] == before["meta_progression_state"]["circuit_credits"] + 120
    assert saved["engagement"]["flux_shards"] == before["engagement"]["flux_shards"] + 9
    gateway.player_profile_service._profiles.clear()
    assert gateway.get_s5_progress(owner)["team_goal"]["pending"] == []
    assert gateway.claim_team_goal(owner, period)["receipt"] == first_receipt


def test_expedition_discards_failed_admission_and_recovers_the_terminal_checkpoint(social_db, monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    from app import pve_expedition, weekly_event_calendar
    from app.game.pvp_session import PvPSessionService
    from app.postgres_battle_results import PostgresBattleResults

    pool, players, _, (player, _, _) = social_db
    service = PvPSessionService()
    monkeypatch.setattr(gateway, 'pvp_service', service)
    monkeypatch.setattr(gateway.player_profile_service, '_now_func', lambda: pve_expedition.PILOT_OPENS)
    season_id = pve_expedition.LEGACY_SEASON_ID
    season = dict(id=season_id, status='published', season_number=4,
                  starts_at=pve_expedition.PILOT_OPENS.isoformat(), ends_at=pve_expedition.PILOT_CLOSES.isoformat())
    monkeypatch.setattr(weekly_event_calendar, 'load_calendar', lambda: SimpleNamespace(periods={season_id: season}))
    monkeypatch.setattr(weekly_event_calendar, 'released_season_content', lambda identity, _: identity == season_id)
    started = gateway.start_expedition(player, gateway.ExpeditionStartRequest())
    encounter = gateway.ExpeditionEncounterRequest(run_id=started['run']['id'], node_id=started['next_node'])
    before = deepcopy(players.load(player).profile)
    operation = gateway._persistent_operation

    @contextmanager
    def abort_admission(*args):
        with operation(*args):
            yield
            raise RuntimeError('admission save interrupted')

    with monkeypatch.context() as failure:
        failure.setattr(gateway, '_persistent_operation', abort_admission)
        with pytest.raises(RuntimeError, match='admission save interrupted'):
            gateway._open_expedition_battle(player, encounter)
    assert not service.active_session_ids() and players.load(player).profile == before

    session = gateway._open_expedition_battle(player, encounter)
    in_battle = deepcopy(players.load(player).profile)
    bot, = session.ai_player_ids
    core = next(unit for unit in session.engine.state.players[bot].modules.values() if unit.definition.id == 'core')
    session.engine.apply_damage(bot, core.instance_id, core.hp)
    session.engine.step()
    state = session.engine.state
    assert state.winner_player_id == player
    save = gateway.persist_player_data

    def fail_checkpoint(player_id):
        save(player_id)
        raise RuntimeError('checkpoint write interrupted')

    with monkeypatch.context() as failure:
        failure.setattr(gateway, 'persist_player_data', fail_checkpoint)
        with pytest.raises(RuntimeError, match='checkpoint write interrupted'):
            gateway.process_completed_pvp_battle(state)
    assert players.load(player).profile == in_battle
    assert any(item.battle_id == session.session_id for item in PostgresBattleResults(pool).pending())

    gateway.player_profile_service._profiles.pop(player, None)
    gateway._drain_pending_battle_results()
    saved = players.load(player).profile
    progress = gateway.get_expedition(player)
    assert progress['next_node'] == 'pressure_line'
    assert progress['run']['attempt'] is None
    assert progress['run']['last_result']['battle_id'] == session.session_id
    gateway.process_completed_pvp_battle(state)
    assert players.load(player).profile == saved

    gateway.choose_expedition_route(player, started['run']['id'], gateway.ExpeditionRouteRequest(route='repair'))
    for node in pve_expedition.ENCOUNTERS[1:3]:
        encounter = gateway.ExpeditionEncounterRequest(run_id=started['run']['id'], node_id=node.id)
        session = gateway._open_expedition_battle(player, encounter)
        bot, = session.ai_player_ids
        core = next(unit for unit in session.engine.state.players[bot].modules.values() if unit.definition.id == 'core')
        session.engine.apply_damage(bot, core.instance_id, core.hp)
        session.engine.step()
        gateway.process_completed_pvp_battle(session.engine.state)

    saved = players.load(player).profile
    reward = gateway.get_expedition(player)['rewards'][0]
    target = reward['options'][0]
    option_id = target['option_id']
    claim = gateway.ExpeditionRewardRequest(option_id=option_id)
    monkeypatch.setattr(gateway.player_profile_service, '_now_func', lambda: pve_expedition.PILOT_CLOSES)
    with monkeypatch.context() as failure:
        failure.setattr(gateway, 'persist_player_data', fail_checkpoint)
        with pytest.raises(RuntimeError, match='checkpoint write interrupted'):
            gateway.claim_expedition_reward(player, pve_expedition.FINAL_ID, claim)
    assert players.load(player).profile == saved
    assert gateway.get_expedition(player)['rewards'][0]['status'] == 'pending'
    receipt = gateway.claim_expedition_reward(player, pve_expedition.FINAL_ID, claim)['receipt']
    delivered = players.load(player).profile
    assert delivered['meta_progression_state']['module_shards'][option_id] == (
        saved['meta_progression_state']['module_shards'].get(option_id, 0) + target['contents']['module_shards']
    )
    gateway.player_profile_service._profiles.pop(player, None)
    assert gateway.claim_expedition_reward(player, pve_expedition.FINAL_ID, claim)['receipt'] == receipt
    assert players.load(player).profile == delivered


def test_season_mission_claim_rolls_back_then_replays_after_reload(social_db, monkeypatch):
    _, players, _, (player, _, _) = social_db
    with gateway._store_economy_transaction(player):
        for i in range(4):
            profile = gateway.player_profile_service.record_battle_engagement(
                player, battle_id=f'mission-{uuid4().hex}', match_type='arena_ai',
                season_xp_awarded=0, damage_dealt=0, circuit_actions=0,
            )
        gateway.persist_player_data(player)
    before = deepcopy(players.load(player).profile)
    xp_before = profile.season_xp
    request = gateway.SeasonMissionClaimRequest(request_id=uuid4().hex,
        season_id=profile.active_meta_season_id, day_key=profile.daily_mission_day)
    with monkeypatch.context() as patch:
        def fail(*args):
            raise RuntimeError('injected mission persistence failure')
        patch.setattr(gateway, 'persist_player_data', fail)
        with pytest.raises(RuntimeError, match='mission persistence failure'):
            gateway.claim_season_mission_reward(player, 'daily_battles_4', request)
    assert players.load(player).profile == before
    result = gateway.claim_season_mission_reward(player, 'daily_battles_4', request)
    gateway.player_profile_service._profiles.pop(player)
    gateway.player_data_store_service.load_player(player)
    replay = gateway.claim_season_mission_reward(player, 'daily_battles_4', request)
    assert result['season_mission_receipt'] == replay['season_mission_receipt']
    assert gateway.player_profile_service.get_or_create(player).season_xp == xp_before + 15


def test_road_rollover_read_rolls_back_then_survives_reload(social_db, monkeypatch):
    _, players, _, (player, _, _) = social_db
    clock = [datetime(2026, 11, 4, tzinfo=timezone.utc)]
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', '2026-11-02T00:00:00Z')
    monkeypatch.setattr(gateway.player_profile_service, '_now_func', lambda: clock[0])
    with gateway._store_economy_transaction(player):
        profile = gateway.player_profile_service.get_or_create(player)
        profile.season_xp = SEASON_REWARD_TRACK[4]['required_xp']
        gateway.persist_player_data(player)
    before = deepcopy(players.load(player).profile)
    clock[0] += timedelta(days=28)
    with monkeypatch.context() as patch:
        def fail(*args):
            raise RuntimeError('injected rollover save failure')
        patch.setattr(gateway.player_data_store_service, 'save_player', fail)
        with pytest.raises(RuntimeError, match='rollover save failure'):
            gateway.get_profile(player)
    assert players.load(player).profile == before
    gateway.get_profile(player)
    saved = deepcopy(players.load(player).profile)
    gateway.player_profile_service._profiles.pop(player)
    gateway.player_data_store_service.load_player(player)
    gateway.get_profile(player)
    restored = gateway.player_profile_service.get_or_create(player)
    assert len([a for a in restored.season_archives if a['season_id'] == 'gridshard_2026_11_02']) == 1
    assert restored.reward_inbox == saved['meta_progression_state']['reward_inbox']


def _premium_fixture(social_db, request):
    pool, _, platform, (player, _, _) = social_db
    with gateway._store_economy_transaction(player):
        profile = gateway.player_profile_service.get_or_create(player)
        profile.season_xp = 20000
        # Her sandık çekirdek parçası verebilir; iade o kaydı silmez, sıfıra indirir.
        # Kayıt baştan açılır ki cüzdan karşılaştırması şansa bağlı olmasın.
        profile.core_shards_by_type.setdefault("core_resonance", 0)
        receipt = process_purchase(profile, "season_pass_premium", "test", uuid4().hex,
                                   test_mode=True, now_iso="2026-10-10T00:00:00Z", premium_refund_policy=POLICY_VERSION)
        gateway.persist_player_data(player)
        platform.record_store_receipt(receipt["key"], player_id=player, receipt=receipt)
    def cleanup():
        with pool.transaction(), platform._lock:
            data = platform._read()
            data.get("store_receipts", {}).pop(receipt["key"], None)
            data.get("store_notifications", {}).pop("premium-refund-" + receipt["transaction_id"], None)
            platform._write(data)
    request.addfinalizer(cleanup)
    return player, receipt


def test_premium_chest_refund_rollback_and_restart_are_one_database_transaction(social_db, monkeypatch, request):
    _, players, platform, _ = social_db
    player, receipt = _premium_fixture(social_db, request)
    baseline = wallet_snapshot(gateway.player_profile_service.get_or_create(player))
    tier = next(item["tier"] for item in SEASON_PREMIUM_REWARD_TRACK if item.get("chest_tier"))
    request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    gateway.claim_premium_season_tier_reward(player, tier, request, chest_delivery="inbox-v1")
    messages = list(gateway.player_profile_service.get_or_create(player).reward_inbox)
    for message in messages:
        collected = gateway.claim_reward_inbox_item(player, message["message_id"], gateway.MetaOperationRequest(request_id=uuid4().hex))
        gateway.open_player_progression_chest(player, collected["receipt"]["chest"]["chest_id"], gateway.MetaOperationRequest(request_id=uuid4().hex))
    before = deepcopy(players.load(player).profile)
    original_receipt = deepcopy(platform.store_receipt(receipt["key"]))
    event = "premium-refund-" + receipt["transaction_id"]
    kwargs = dict(provider="test", source="fixture", transaction_id=receipt["transaction_id"], event_id=event)
    def fail(*_args):
        raise RuntimeError("injected premium notification failure")
    with monkeypatch.context() as patch:
        patch.setattr(platform, "queue_notification", fail)
        with pytest.raises(RuntimeError, match="premium notification failure"):
            gateway._apply_store_refund(**kwargs)
    assert players.load(player).profile == before
    assert platform.store_receipt(receipt["key"]) == original_receipt
    assert not platform.store_notification_seen(event)
    assert gateway._apply_store_refund(**kwargs)["changed"]
    gateway.player_profile_service._profiles.pop(player)
    gateway.player_data_store_service.load_player(player)
    profile = gateway.player_profile_service.get_or_create(player)
    assert wallet_snapshot(profile) == baseline and not profile.premium_pass_active()
    assert profile.premium_reward_recovery[profile.active_meta_season_id]["recovered"]
    assert not gateway._apply_store_refund(**kwargs)["changed"]
    replay = gateway.claim_premium_season_tier_reward(player, tier, request, chest_delivery="inbox-v1")
    assert replay["replayed"] and wallet_snapshot(gateway.player_profile_service.get_or_create(player)) == baseline


def test_premium_chest_interruption_rolls_back_claim_ledger_wallet_and_operation_id(social_db, monkeypatch, request):
    pool, players, _, _ = social_db
    player, _ = _premium_fixture(social_db, request)
    before = deepcopy(players.load(player).profile)
    tier = next(item["tier"] for item in SEASON_PREMIUM_REWARD_TRACK if item.get("chest_tier"))
    award = gateway.meta_progression_service.deliver_reward_chest
    def fail(*args, **kwargs):
        award(*args, **kwargs)
        raise RuntimeError("injected premium chest failure")
    request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    with monkeypatch.context() as patch:
        patch.setattr(gateway.meta_progression_service, "deliver_reward_chest", fail)
        with pytest.raises(RuntimeError, match="premium chest failure"):
            gateway.claim_premium_season_tier_reward(player, tier, request, chest_delivery="inbox-v1")
    assert players.load(player).profile == before
    with pool.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM player_economic_operations WHERE player_id = %s", (player,)).fetchone()[0] == 0
    gateway.claim_premium_season_tier_reward(player, tier, request, chest_delivery="inbox-v1")
    saved = players.load(player).profile["meta_progression_state"]
    assert saved["claimed_premium_season_tiers"] == [tier]
    assert len(saved["premium_reward_recovery"][saved["active_season_id"]]["claims"]) >= 1
    assert len(saved["reward_inbox"]) == 2
    assert not saved["chest_receipts"]


def test_mailbox_collect_and_open_roll_back_and_replay_without_recreating_stock(social_db, monkeypatch):
    pool, players, _, (player, _, _) = social_db
    profile = gateway.player_profile_service.get_or_create(player)
    gateway.meta_progression_service.deliver_reward_chest(profile, "core_24h", "fixture", "fixture-chest")
    gateway.persist_player_data(player)
    baseline = deepcopy(players.load(player).profile)
    collect_request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    save = gateway.persist_player_data
    def fail_after_save(player_id):
        save(player_id)
        raise RuntimeError("injected after chest write")
    with monkeypatch.context() as patch:
        patch.setattr(gateway, "persist_player_data", fail_after_save)
        with pytest.raises(RuntimeError, match="after chest write"):
            gateway.claim_reward_inbox_item(player, "fixture-chest", collect_request)
    assert players.load(player).profile == baseline
    collected = gateway.claim_reward_inbox_item(player, "fixture-chest", collect_request)
    chest_id = collected["receipt"]["chest"]["chest_id"]
    before_open = deepcopy(players.load(player).profile)
    open_request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    with monkeypatch.context() as patch:
        patch.setattr(gateway, "persist_player_data", fail_after_save)
        with pytest.raises(RuntimeError, match="after chest write"):
            gateway.open_player_progression_chest(player, chest_id, open_request)
    assert players.load(player).profile == before_open
    opened = gateway.open_player_progression_chest(player, chest_id, open_request)
    after = deepcopy(players.load(player).profile)
    gateway.player_profile_service._profiles.pop(player)
    assert gateway.claim_reward_inbox_item(player, "fixture-chest", collect_request)["replayed"]
    assert gateway.claim_reward_inbox_item(player, "fixture-chest", gateway.MetaOperationRequest(request_id=uuid4().hex))["replayed"]
    replay = gateway.open_player_progression_chest(player, chest_id, open_request)["receipt"]
    assert replay["replayed"]
    assert {key: value for key, value in replay.items() if key != "replayed"} == opened["receipt"]
    assert players.load(player).profile == after
    assert not gateway.get_reward_inbox(player)["messages"]
    assert not gateway.player_profile_service.get_or_create(player).chest_slots


def test_soft_currency_purchase_wallet_chest_and_receipt_commit_or_roll_back_together(social_db, monkeypatch):
    _, players, _, (player, _, _) = social_db
    profile = gateway.player_profile_service.get_or_create(player)
    profile.circuit_credits = 10000
    gateway.persist_player_data(player)
    before = deepcopy(players.load(player).profile)
    save = gateway.persist_player_data
    def fail_after_save(player_id):
        save(player_id)
        raise RuntimeError("injected purchase notice rollback")
    request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    with monkeypatch.context() as patch:
        patch.setattr(gateway, "persist_player_data", fail_after_save)
        with pytest.raises(RuntimeError, match="purchase notice rollback"):
            gateway.buy_store_chest(player, "field_3h", request)
    assert players.load(player).profile == before
    purchased = gateway.buy_store_chest(player, "field_3h", request)
    after = deepcopy(players.load(player).profile)
    assert after != before
    before_meta = before["meta_progression_state"]
    after_meta = after["meta_progression_state"]
    receipt = purchased["receipt"]
    assert after_meta["circuit_credits"] == (
        before_meta["circuit_credits"] - receipt["cost"] + receipt["rewards"]["circuit_credits"]
    )
    # Store chests open immediately; neither a closed slot nor a purchase notice remains.
    assert after_meta["chest_slots"] == before_meta["chest_slots"]
    assert after_meta["shop_receipts"][request.request_id] == receipt
    assert gateway.get_reward_inbox(player)["purchases"] == []
    replay = gateway.buy_store_chest(player, "field_3h", request)
    assert replay["receipt"]["chest"]["chest_id"] == receipt["chest"]["chest_id"]
    assert players.load(player).profile == after
    assert gateway.get_reward_inbox(player)["purchases"] == []


def test_v7_default_query_preserves_previous_economic_hash_and_v8_delivery_replay(social_db, request):
    _, players, _, _ = social_db
    player, _ = _premium_fixture(social_db, request)
    tier = next(item["tier"] for item in SEASON_PREMIUM_REWARD_TRACK if item.get("chest_tier"))
    old_request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    old = gateway.claim_premium_season_tier_reward(player, tier, old_request)
    replay = gateway.claim_premium_season_tier_reward(player, tier, old_request, chest_delivery="")
    assert replay["replayed"] and replay["season_chest_receipts"] == old["season_chest_receipts"]
    with pytest.raises(HTTPException) as conflict:
        gateway.claim_premium_season_tier_reward(player, tier, old_request, chest_delivery="inbox-v1")
    assert conflict.value.status_code == 409
    next_tier = next(item["tier"] for item in SEASON_PREMIUM_REWARD_TRACK if item.get("chest_tier") and item["tier"] > tier)
    new_request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    first = gateway.claim_premium_season_tier_reward(player, next_tier, new_request, chest_delivery="inbox-v1")
    assert first["season_chest_deliveries"] and not first["season_chest_receipts"]
    before = deepcopy(players.load(player).profile)
    gateway.player_profile_service._profiles.pop(player)
    replay = gateway.claim_premium_season_tier_reward(player, next_tier, new_request, chest_delivery="inbox-v1")
    assert replay["season_chest_deliveries"] == first["season_chest_deliveries"]
    assert players.load(player).profile == before


def test_recovery_rolls_back_code_identity_and_revocations_together(erasure_db, monkeypatch):
    (pool, _, platform, (a, _, _)), identities, _, _ = erasure_db
    auth = gateway.participant_auth_service
    old_secret = "old-secret-" + "x" * 40
    auth.reset_device_secret(a, old_secret, "old-device")
    session = auth.register_or_login(a, old_secret, "old-device")
    identity = auth.verify_access_token(session["access_token"])
    platform.register_device(a, "old-device", "Fixture", "android", identity.token_id, identity.expires_at)
    with platform._lock:
        data = platform._read()
        platform._account(data, a)["recovery"] = {"code_hash": platform._code_hash("123456"), "expires_at": int(platform.now_func()) + 300}
        platform._write(data)
    before_identity = deepcopy(identities.get(a))
    before_account = platform.account_view(a)
    revoke = platform.revoke_device
    def fail_after_revoke(*args):
        revoke(*args)
        raise RuntimeError("injected recovery failure")
    request = gateway.RecoveryConfirmRequest(player_id=a, code="123456", new_device_secret="new-secret-" + "y" * 40, device_id="new-device")
    with monkeypatch.context() as patch:
        patch.setattr(platform, "revoke_device", fail_after_revoke)
        with pytest.raises(RuntimeError, match="recovery failure"):
            gateway.confirm_account_recovery(request)
    assert identities.get(a) == before_identity
    assert platform.account_view(a) == before_account
    assert not platform.token_is_revoked(a, identity.token_id)
    assert gateway.confirm_account_recovery(request)["recovered"] is True
    assert platform.token_is_revoked(a, identity.token_id)
    with pytest.raises(gateway.AuthenticationError):
        auth.register_or_login(a, old_secret, "old-device")
    assert auth.register_or_login(a, request.new_device_secret, "new-device")["player_id"] == a


def test_economic_replay_survives_profile_receipt_pruning_and_payload_conflict(social_db):
    pool, players, _, (a, _, _) = social_db
    profile = gateway.player_profile_service.get_or_create(a)
    profile.circuit_credits = 10000
    profile.module_shards["laser"] = 100
    gateway.persist_player_data(a)
    request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    first = gateway.upgrade_player_collection_module(a, "laser", request)
    saved = players.load(a).profile["meta_progression_state"]
    profile = gateway.player_profile_service.get_or_create(a)
    profile.module_upgrade_receipts.clear()
    profile.circuit_credits += 9  # A later mutation must remain visible on replay.
    gateway.persist_player_data(a)
    replay = gateway.upgrade_player_collection_module(a, "laser", request)
    current = players.load(a).profile["meta_progression_state"]
    assert replay["receipt"]["level_after"] == first["receipt"]["level_after"]
    assert replay["replayed"] is True
    assert current["circuit_credits"] == saved["circuit_credits"] + 9
    assert current["module_upgrade_levels"] == saved["module_upgrade_levels"]
    assert replay["meta_progression"]["circuit_credits"] == current["circuit_credits"]
    with pytest.raises(HTTPException) as conflict:
        gateway.upgrade_player_collection_module(a, "shield", request)
    assert conflict.value.status_code == 409
    with pytest.raises(HTTPException) as conflict:
        gateway.buy_store_chest(a, "field_3h", request)
    assert conflict.value.status_code == 409


def test_failed_economic_operation_does_not_reserve_request_id(social_db):
    pool, _, _, (a, _, _) = social_db
    request = gateway.MetaOperationRequest(request_id=uuid4().hex)
    with pytest.raises(HTTPException):
        gateway.upgrade_player_collection_module(a, "does-not-exist", request)
    with pool.connection() as connection:
        assert connection.execute("SELECT COUNT(*) FROM player_economic_operations WHERE player_id = %s", (a,)).fetchone()[0] == 0


@pytest.fixture
def team_db(social_db, monkeypatch):
    pool, players, platform, ids = social_db
    repository = PostgresTeamRepository(pool)
    baseline = deepcopy(repository.load())
    service = TeamService(repository)
    monkeypatch.setattr(gateway, "team_service", service)
    # Kurma bedeli: fixture oyuncularının kredisi takım kurmaya yetsin.
    for player_id in ids:
        gateway.player_profile_service.get_or_create(player_id).circuit_credits = (
            gateway.TEAM_CREATION_COST_CIRCUIT_CREDITS
        )
        gateway.persist_player_data(player_id)
    yield pool, players, platform, ids, service
    with pool.transaction():
        baseline["_revision"] = repository.load()["_revision"]
        repository.save(baseline)


def test_failed_membership_rolls_back_team_receipt_profile_and_cache(team_db, monkeypatch):
    pool, players, _, (a, b, _), teams = team_db
    created = gateway.create_team(gateway.TeamCreateRequest(
        player_id=a, name="Atomic circuit", request_id=uuid4().hex,
    ))
    team_id = created["team_id"]
    gateway.join_team(team_id, gateway.TeamJoinRequest(player_id=b, request_id=uuid4().hex))
    operation_id = uuid4().hex
    request = gateway.TeamApplicationActionRequest(
        player_id=a, applicant_id=b, accept=True, request_id=operation_id,
    )
    before = players.load(b).to_dict()
    save = gateway.persist_player_data

    def fail_after_save(player_id):
        save(player_id)
        if player_id == b:
            raise RuntimeError("injected after profile write")

    with monkeypatch.context() as patch:
        patch.setattr(gateway, "persist_player_data", fail_after_save)
        with pytest.raises(RuntimeError, match="injected"):
            gateway.review_team_application(team_id, request)
    assert players.load(b).to_dict() == before
    assert gateway.player_profile_service.get_or_create(b).team_id is None
    assert b not in teams.get_team(team_id)["member_ids"]
    assert operation_id not in teams.repository.load()["receipts"]
    gateway.review_team_application(team_id, request)
    assert teams.team_for_player(b)["team_id"] == team_id
    assert players.load(b).profile["team_id"] == team_id


def test_old_team_receipts_do_not_restore_later_membership(team_db):
    _, players, _, (a, b, c), teams = team_db
    create_request = gateway.TeamCreateRequest(player_id=a, name="First circuit", request_id=uuid4().hex)
    first = gateway.create_team(create_request)["team_id"]
    gateway.join_team(first, gateway.TeamJoinRequest(player_id=b, request_id=uuid4().hex))
    accept_request = gateway.TeamApplicationActionRequest(
        player_id=a, applicant_id=b, accept=True, request_id=uuid4().hex,
    )
    gateway.review_team_application(first, accept_request)
    leave_request = gateway.TeamActionRequest(player_id=b, request_id=uuid4().hex)
    gateway.leave_team(first, leave_request)
    second = gateway.create_team(gateway.TeamCreateRequest(
        player_id=c, name="Second circuit", request_id=uuid4().hex,
    ))["team_id"]
    gateway.join_team(second, gateway.TeamJoinRequest(player_id=b, request_id=uuid4().hex))
    gateway.review_team_application(second, gateway.TeamApplicationActionRequest(
        player_id=c, applicant_id=b, accept=True, request_id=uuid4().hex,
    ))
    assert gateway.review_team_application(first, accept_request)["replayed"] is True
    assert gateway.leave_team(first, leave_request)["replayed"] is True
    assert teams.team_for_player(b)["team_id"] == second
    assert players.load(b).profile["team_id"] == second
    gateway.leave_team(first, gateway.TeamActionRequest(player_id=a, request_id=uuid4().hex))
    assert gateway.create_team(create_request)["replayed"] is True
    assert teams.team_for_player(a) is None
    assert gateway.player_profile_service.get_or_create(a).team_id is None


def test_parallel_cache_mutations_refresh_canonical_state_and_rollback(team_db):
    _, players, _, (a, _, _), _ = team_db
    initial_credits = players.load(a).profile["meta_progression_state"]["circuit_credits"]
    start = Barrier(2)

    @gateway.persistent_operation
    def credit(player_id, amount, fail=False):
        profile = gateway.player_profile_service.get_or_create(player_id)
        profile.circuit_credits += amount
        gateway.persist_player_data(player_id)
        if fail:
            raise RuntimeError("injected")
        return profile.circuit_credits

    def parallel(amount):
        start.wait(timeout=5)
        return credit(a, amount)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(parallel, amount) for amount in (7, 11)]
        for future in futures:
            future.result(timeout=15)
    assert players.load(a).profile["meta_progression_state"]["circuit_credits"] == initial_credits + 18
    with pytest.raises(RuntimeError, match="injected"):
        credit(a, 1000, fail=True)
    assert gateway.player_profile_service.get_or_create(a).circuit_credits == initial_credits + 18
    assert credit(a, 1) == initial_credits + 19


def test_failed_settings_opt_out_rolls_back_settings_and_cache(team_db, monkeypatch):
    _, players, _, (a, _, _), _ = team_db
    from app.product_analytics import ProductAnalyticsStorageError
    before = players.load(a).to_dict()

    def fail(_player_id):
        raise ProductAnalyticsStorageError("injected erase failure")

    monkeypatch.setattr(gateway.product_analytics_service, "erase_player", fail)
    with pytest.raises(gateway.HTTPException) as rejected:
        gateway.update_player_settings(a, gateway.PlayerSettingsRequest(
            music_volume=20, analytics_consent=False,
        ))
    assert rejected.value.status_code == 503
    assert players.load(a).to_dict() == before
    assert gateway.player_settings_service.get_or_create(a).music_volume == before["settings"]["music_volume"]
