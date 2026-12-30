from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import competition_control, main, pve_expedition as expedition, weekly_event_calendar
from app.auth import JsonIdentityRepository, ParticipantAuthService
from app.game.core_stats import CORE_BASE_HP
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionService
from app.player_data_store import JsonFilePlayerDataRepository, PlayerDataStoreService
from app.player_profile import PlayerProfile, PlayerProfileService
from app.player_settings import PlayerSettingsService
from app.player_statistics import PlayerStatisticsService
from app.postgres_battle_results import restore_terminal, terminal_projection


OWNER = 's4-expedition-test'


def core(session, owner):
    return next(unit for unit in session.engine.state.players[owner].modules.values() if unit.definition.id == 'core')


def finish(session, loser):
    unit = core(session, loser)
    session.engine.apply_damage(loser, unit.instance_id, unit.hp)
    session.engine.step()
    assert session.engine.state.status == BattleStatus.FINISHED
    return session.engine.state


@pytest.fixture
def checkpoints(tmp_path):
    profiles = PlayerProfileService(now_func=lambda: expedition.PILOT_OPENS)
    repository = JsonFilePlayerDataRepository(tmp_path / 'expedition-profiles.json')
    store = PlayerDataStoreService(repository=repository, profile_service=profiles,
                                  settings_service=PlayerSettingsService(), statistics_service=PlayerStatisticsService())
    profile = profiles.get_or_create(OWNER)
    return profile, profiles, store


def test_three_main_battles_bonus_and_first_clear_survive_profile_reload(checkpoints):
    profile, profiles, store = checkpoints
    persist = lambda: store.save_player(OWNER)
    original_wallet = (profile.circuit_credits, profile.flux_shards, profile.rating, profile.season_xp)
    service = PvPSessionService()
    started = expedition.start(profile, now=expedition.PILOT_OPENS, persist=persist)
    run_id = started['run']['id']
    assert expedition.start(profile, now=expedition.PILOT_CLOSES, persist=persist) == started

    for index, node in enumerate(expedition.ENCOUNTERS):
        if index == 1:
            assert expedition.view(profile)['route_choices'] == ['repair', 'reinforcement']
            with pytest.raises(expedition.ExpeditionError, match='sefer yolu seç'):
                expedition.open_battle(profile, run_id, node.id, service, persist=persist)
            repaired = expedition.choose_route(profile, run_id, 'repair', persist=persist)
            assert repaired['run']['core_hp'] == CORE_BASE_HP - 60
            assert expedition.choose_route(profile, run_id, 'repair', persist=persist) == repaired
        session = expedition.open_battle(profile, run_id, node.id, service, persist=persist)
        ai, = session.ai_player_ids
        assert session.engine.state.normalized and not session.engine.state.ranked_eligible
        assert session.engine.state.account_player_ids == (OWNER,)
        units = session.engine.state.players[ai].modules.values()
        assert {unit.definition.id for unit in units} == {'core', *(name for name, _, _ in node.formation)}
        assert expedition.open_battle(profile, run_id, node.id, service, persist=persist) is session
        if index == 0:
            unit = core(session, OWNER)
            session.engine.apply_damage(OWNER, unit.instance_id, 150)
        if index == 1:
            assert core(session, OWNER).hp == CORE_BASE_HP - 60

        battle = finish(session, ai)
        assert expedition.settle(profile, battle, persist=persist)['won']
        assert expedition.settle(profile, battle, persist=persist) is None
        profiles._profiles.clear()
        store.load_player(OWNER)
        profile = profiles.get(OWNER)

    progress = expedition.view(profile)
    assert [node['id'] for node in progress['nodes'] if node['cleared']] == [node.id for node in expedition.ENCOUNTERS]
    assert progress['next_node'] is None
    assert set(progress['first_clears']) == {expedition.FINAL_ID, expedition.BONUS_ID}
    assert (profile.circuit_credits, profile.flux_shards, profile.rating, profile.season_xp) == original_wallet
    final, bonus = progress['rewards']
    assert final['node_id'] == expedition.FINAL_ID and len(final['options']) == 3
    assert bonus['node_id'] == expedition.BONUS_ID and bonus['contents'] == {'circuit_credits': 60}
    assert final['status'] == bonus['status'] == 'pending'
    restarted = expedition.start(profile, now=expedition.PILOT_OPENS, restart_from=run_id, persist=persist)
    assert restarted['run']['id'] != run_id and restarted['next_node'] == expedition.ENCOUNTERS[0].id
    assert restarted['first_clears'] == progress['first_clears']
    assert restarted['rewards'] == progress['rewards']
    for _ in range(2):
        for node in expedition.ENCOUNTERS[:3]:
            if node is expedition.ENCOUNTERS[1]:
                expedition.choose_route(profile, restarted['run']['id'], 'repair', persist=persist)
            session = expedition.open_battle(profile, restarted['run']['id'], node.id, service, persist=persist)
            expedition.settle(profile, finish(session, next(iter(session.ai_player_ids))), persist=persist)
        restarted = expedition.start(profile, now=expedition.PILOT_OPENS, restart_from=restarted['run']['id'], persist=persist)
    assert [reward['node_id'] for reward in restarted['rewards']] == [
        expedition.FINAL_ID, expedition.REPEAT_ID, expedition.BONUS_ID,
    ]

    # The original choices are frozen. Claims survive the pilot, rollback and reload.
    first, second, _ = final['options']
    profile.preferred_battle_pool_ids = tuple(reversed(profile.preferred_battle_pool_ids))
    assert expedition.view(profile)['rewards'][0]['options'] == final['options']
    module_id = first['option_id']
    before_shards = profile.module_shards.get(module_id, 0)
    when = expedition.PILOT_CLOSES + timedelta(days=1)
    def fail():
        raise OSError('storage interrupted')
    with pytest.raises(OSError, match='interrupted'):
        expedition.claim_reward(profile, expedition.FINAL_ID, module_id, now=when, persist=fail)
    assert profile.module_shards.get(module_id, 0) == before_shards
    assert expedition.view(profile)['rewards'][0]['status'] == 'pending'

    receipt = expedition.claim_reward(profile, expedition.FINAL_ID, module_id, now=when, persist=persist)
    for node_id in (expedition.REPEAT_ID, expedition.BONUS_ID):
        delivery = expedition.claim_reward(profile, node_id, None, now=when, persist=persist)
        assert expedition.claim_reward(profile, node_id, None, now=when, persist=persist) == delivery
    assert profile.circuit_credits == original_wallet[0] + 90
    profiles._profiles.clear()
    store.load_player(OWNER)
    profile = profiles.get(OWNER)
    assert expedition.claim_reward(profile, expedition.FINAL_ID, module_id, now=when, persist=persist) == receipt
    assert profile.module_shards[module_id] == before_shards + first['contents']['module_shards']
    with pytest.raises(expedition.ExpeditionError, match='başka bir seçimle'):
        expedition.claim_reward(profile, expedition.FINAL_ID, second['option_id'], now=when, persist=persist)


def test_lost_or_missing_battle_keeps_checkpoint_and_replaces_attempt():
    profile = PlayerProfile(player_id=OWNER, display_name='Expedition test')
    service = PvPSessionService()
    persist = lambda: None
    route = expedition.start(profile, now=expedition.PILOT_OPENS, persist=persist)
    run_id, first = route['run']['id'], route['next_node']
    with pytest.raises(expedition.ExpeditionError, match='Sıradaki durak'):
        expedition.open_battle(profile, run_id, expedition.BONUS_ID, service, persist=persist)
    assert expedition.open_battle(profile, run_id, first, service, persist=persist).engine.state.status == BattleStatus.RUNNING
    stale_id = expedition.view(profile)['run']['attempt']['battle_id']
    stale = service.get_session(stale_id)
    restarted_service = PvPSessionService()
    retry = expedition.open_battle(profile, run_id, first, restarted_service, persist=persist)
    assert retry.session_id != stale_id
    assert expedition.settle(profile, finish(stale, next(iter(stale.ai_player_ids))), persist=persist) is None
    loss = expedition.settle(profile, finish(retry, OWNER), persist=persist)
    assert not loss['won']
    assert expedition.view(profile)['next_node'] == first
    assert expedition.view(profile)['run']['core_hp'] == CORE_BASE_HP


def test_reinforcement_swaps_one_loan_card_and_route_cannot_be_changed():
    profile = PlayerProfile(player_id=OWNER, display_name='Expedition test')
    service = PvPSessionService()
    persist = lambda: None
    route = expedition.start(profile, now=expedition.PILOT_OPENS, persist=persist)
    run_id = route['run']['id']
    first = expedition.open_battle(profile, run_id, route['next_node'], service, persist=persist)
    core(first, OWNER).hp = 250
    expedition.settle(profile, finish(first, next(iter(first.ai_player_ids))), persist=persist)
    chosen = expedition.choose_route(profile, run_id, 'reinforcement', persist=persist)
    with pytest.raises(expedition.ExpeditionError, match='değiştirilemez'):
        expedition.choose_route(profile, run_id, 'repair', persist=persist)
    next_battle = expedition.open_battle(profile, run_id, chosen['next_node'], service, persist=persist)
    deck = next_battle.engine.state.players[OWNER].battle_pool.module_definition_ids
    assert len(deck) == 6 and 'barrier' in deck and 'armor' not in deck
    assert core(next_battle, OWNER).hp == 250


def test_saved_expeditions_resume_with_their_original_deck_and_ai_pacing():
    profile = PlayerProfile(player_id=OWNER, display_name='Expedition test')
    service = PvPSessionService()
    persist = lambda: None
    route = expedition.start(profile, now=expedition.PILOT_OPENS, persist=persist)
    assert route['run']['revision'] == 2
    for revision, deck, first_decision, interval in (
        (2, expedition.PLAYER_DECK, 3_500, 6_600),
        (1, expedition.LEGACY_PLAYER_DECK, 0, None),
    ):
        saved = profile.pve_expedition_state['run']
        saved.update(revision=revision, attempt=None)
        session = expedition.open_battle(profile, saved['id'], route['next_node'], service, persist=persist)
        opponent, = session.ai_player_ids
        assert session.engine.state.players[OWNER].battle_pool.module_definition_ids == deck
        assert session.ai_next_decision_at_ms[opponent] == first_decision
        assert session.ai_profile_options.get(opponent, {}).get('decision_delay_ms') == interval


@pytest.mark.parametrize('route', ['repair', 'reinforcement'])
@pytest.mark.parametrize('season,season_start,revision,reward_id,credits,shards', [
    (8, datetime(2027, 8, 9, tzinfo=timezone.utc), expedition.ROUTE_REWARD_REVISION, expedition.ROUTE_REWARD_ID, 40, 10),
    (12, datetime(2027, 12, 27, tzinfo=timezone.utc), expedition.S12_ROUTE_REVISION, expedition.S12_ROUTE_REWARD_ID, 45, 12),
])
def test_season_route_freezes_first_final_and_delivers_once_after_close(
    route, season, season_start, revision, reward_id, credits, shards, checkpoints, monkeypatch,
):
    profile, profiles, store = checkpoints
    persist = lambda: store.save_player(OWNER)
    opens = season_start + timedelta(weeks=2)
    closes = opens + timedelta(days=7)
    period = dict(id=season_start.strftime('gridshard_%Y_%m_%d'), season_number=season, status='published',
                  starts_at=season_start.isoformat(), ends_at=(season_start + timedelta(weeks=4)).isoformat())
    monkeypatch.setattr(weekly_event_calendar, 'activity_periods', lambda: [period])
    monkeypatch.setattr(weekly_event_calendar, '_period_content_released', lambda *_: True)
    monkeypatch.setitem(weekly_event_calendar.SLOTS, (season, 3), ('circuit-expedition', 'ready'))

    older = expedition.start(profile, now=expedition.PILOT_OPENS, persist=persist)['run']
    assert older['revision'] == 2
    assert not expedition.can_switch_to_reward_period(older, expedition.route_reward_period(opens - timedelta(seconds=1), scheduled=True))
    assert expedition.can_switch_to_reward_period(older, expedition.route_reward_period(opens, scheduled=True))
    assert expedition.start(profile, now=opens, persist=persist, scheduled=True)['run'] == older
    started = expedition.start(profile, now=opens, persist=persist, scheduled=True, restart_from=older['id'])
    assert started['run']['revision'] == revision
    service = PvPSessionService()

    def clear(run_id, node_id, when):
        session = expedition.open_battle(profile, run_id, node_id, service, persist=persist)
        if node_id == expedition.ENCOUNTERS[0].id:
            core(session, OWNER).hp = 270
        return expedition.settle(profile, finish(session, next(iter(session.ai_player_ids))),
                                 persist=persist, completed_at=when)

    run_id = started['run']['id']
    clear(run_id, started['next_node'], opens)
    preview = {row['id']: row['contents'] for row in expedition.view(profile)['reward_routes']}
    assert preview['repair'] == {'circuit_credits': credits}
    assert preview['reinforcement'] == {'module_definition_id': 'laser', 'module_shards': shards}
    chosen = expedition.choose_route(profile, run_id, route, persist=persist)['run']
    assert chosen['core_hp'] == (360 if route == 'repair' else 270)
    assert chosen['route_reward_contents'] == preview[route]
    with pytest.raises(expedition.ExpeditionError, match='değiştirilemez'):
        expedition.choose_route(profile, run_id, next(other for other in expedition.ROUTES if other != route), persist=persist)
    profile.preferred_battle_pool_ids = ('pulse_cannon',)
    clear(run_id, expedition.ROUTE_NODE_ID, opens)
    completed = clear(run_id, expedition.FINAL_ID, closes)
    assert completed['reward_node'] == reward_id
    assert 'reward_node' not in clear(run_id, expedition.BONUS_ID, closes)
    before = profile.circuit_credits, profile.module_shards.get('laser', 0)

    def fail():
        raise OSError('storage interrupted')

    with pytest.raises(OSError, match='interrupted'):
        expedition.claim_reward(profile, reward_id, None, now=closes, persist=fail)
    assert (profile.circuit_credits, profile.module_shards.get('laser', 0)) == before
    rewards = expedition.view(profile)['rewards']
    assert len(rewards) == 1 and rewards[0]['status'] == 'pending'
    receipt = expedition.claim_reward(profile, reward_id, None, now=closes, persist=persist)
    assert receipt['rewards'] == preview[route]
    profiles._profiles.clear()
    store.load_player(OWNER)
    profile = profiles.get(OWNER)
    assert expedition.claim_reward(profile, reward_id, None, now=closes, persist=persist) == receipt
    assert (profile.circuit_credits, profile.module_shards.get('laser', 0)) == (
        before[0] + preview[route].get('circuit_credits', 0), before[1] + preview[route].get('module_shards', 0))

    repeated = expedition.start(profile, now=opens + timedelta(days=1), persist=persist, scheduled=True, restart_from=run_id)
    repeat_id = repeated['run']['id']
    clear(repeat_id, repeated['next_node'], opens)
    assert all(row['contents'] is None for row in expedition.view(profile)['reward_routes'])
    expedition.choose_route(profile, repeat_id, route, persist=persist)
    clear(repeat_id, expedition.ROUTE_NODE_ID, opens)
    assert 'reward_node' not in clear(repeat_id, expedition.FINAL_ID, opens)
    assert len(expedition.view(profile)['rewards']) == 1


def test_admission_window_and_save_error_recovery():
    profile = PlayerProfile(player_id=OWNER, display_name='Expedition test')
    service = PvPSessionService()

    def fail():
        raise OSError('storage interrupted')

    for now in (expedition.PILOT_OPENS - timedelta(seconds=1), expedition.PILOT_CLOSES):
        with pytest.raises(expedition.ExpeditionError, match='penceresi kapalı'):
            expedition.start(profile, now=now, persist=fail)
    with pytest.raises(OSError, match='storage interrupted'):
        expedition.start(profile, now=expedition.PILOT_OPENS, persist=fail)
    assert expedition.view(profile)['run'] is None
    persist = lambda: None
    route = expedition.start(profile, now=expedition.PILOT_OPENS, persist=persist)
    run_id, node_id = route['run']['id'], route['next_node']
    with pytest.raises(OSError, match='storage interrupted'):
        expedition.open_battle(profile, run_id, node_id, service, persist=fail)
    assert not service.active_session_ids() and expedition.view(profile) == route
    session = expedition.open_battle(profile, run_id, node_id, service, persist=persist)
    battle = finish(session, next(iter(session.ai_player_ids)))
    with pytest.raises(OSError, match='storage interrupted'):
        expedition.settle(profile, battle, persist=fail)
    assert expedition.view(profile)['run']['attempt']['battle_id'] == session.session_id
    restored = restore_terminal(terminal_projection(battle))
    assert expedition.settle(profile, restored, persist=persist)['won']


def test_signed_http_starts_and_resumes_under_the_season_window(checkpoints, monkeypatch, tmp_path):
    profile, profiles, store = checkpoints
    clock = [expedition.PILOT_OPENS - timedelta(seconds=1)]
    service = PvPSessionService()
    auth = ParticipantAuthService(JsonIdentityRepository(tmp_path / 'auth.json'), b'expedition-fixture-signing-key-32-bytes')
    owner = {'Authorization': 'Bearer ' + auth.register_or_login(OWNER, 'a' * 40)['access_token']}
    stranger = {'Authorization': 'Bearer ' + auth.register_or_login('other-account', 'b' * 40)['access_token']}
    monkeypatch.setattr(profiles, '_now_func', lambda: clock[0])
    monkeypatch.setattr(main, 'player_profile_service', profiles)
    monkeypatch.setattr(main, 'player_data_store_service', store)
    monkeypatch.setattr(main, 'player_data_repository', store.repository)
    monkeypatch.setattr(main, 'participant_auth_service', auth)
    monkeypatch.setattr(main, 'pvp_service', service)
    monkeypatch.setattr(main, 'RUNTIME_STRICT', False)
    monkeypatch.setattr(main, '_expedition_uses_calendar', lambda: main.RUNTIME_STRICT)
    monkeypatch.setenv('GRIDSHARD_AUTH_REQUIRED', '1')
    monkeypatch.setenv('GRIDSHARD_EXPEDITION_LOCAL', '1')
    monkeypatch.delenv('GRIDSHARD_PAUSE_NEW_CONTENT', raising=False)

    async def ensure_started(_):
        return None

    monkeypatch.setattr(main.pvp_tick_runner, 'ensure_started', ensure_started)
    client = TestClient(main.app)
    path = f'/profile/{OWNER}/expedition'
    assert client.get(path).status_code == 401
    assert client.get(path, headers=stranger).status_code == 403
    assert client.get(path, headers=owner).status_code == 404
    clock[0] = expedition.PILOT_OPENS
    with monkeypatch.context() as production:
        production.setattr(main, 'RUNTIME_STRICT', True)
        production.setattr(competition_control, 'released_season_content', lambda *_: False)
        with pytest.raises(main.HTTPException) as closed:
            main._expedition_profile(OWNER)
        assert closed.value.status_code == 404
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT', expedition.MATCH_TYPE)
    assert client.post(path, json={}, headers=owner).status_code == 409
    monkeypatch.delenv('GRIDSHARD_PAUSE_NEW_CONTENT')

    started = client.post(path, json={}, headers=owner).json()
    run_id = started['run']['id']
    start_battle = {'player_id': OWNER, 'battle_pool_ids': ['client-proposal'],
                    'expedition': {'run_id': run_id, 'node_id': started['next_node']}}
    opening = client.post('/local-ai/sessions', json=start_battle, headers=owner)
    assert opening.status_code == 200
    battle_id = opening.json()['session_id']
    assert client.post('/local-ai/sessions', json=start_battle, headers=stranger).status_code == 403
    assert client.post('/local-ai/sessions', json=start_battle, headers=owner).json()['session_id'] == battle_id
    session = service.get_session(battle_id)
    bot, = session.ai_player_ids
    assert session.engine.state.players[OWNER].battle_pool.module_definition_ids == expedition.PLAYER_DECK
    main.process_completed_pvp_battle(finish(session, bot))
    envelope = client.get(f'/local-ai/sessions/{battle_id}/snapshot?player_id={OWNER}', headers=owner).json()
    assert envelope['snapshot']['expedition_result']['won']
    claim = f'{path}/rewards/{expedition.FINAL_ID}'
    assert client.post(claim, json={'option_id': 'laser'}, headers=stranger).status_code == 403
    assert client.post(claim, json={'option_id': 'laser'}, headers=owner).status_code == 409

    clock[0] = expedition.PILOT_CLOSES
    after_close = client.get(path, headers=owner).json()
    assert after_close['can_start'] is False and after_close['next_node'] == 'pressure_line'
    choice = client.post(f'{path}/{run_id}/route', json={'route': 'reinforcement'}, headers=owner)
    assert choice.status_code == 200 and choice.json()['run']['route'] == 'reinforcement'
    assert not profile.pve_expedition_state.get('first_clears')
