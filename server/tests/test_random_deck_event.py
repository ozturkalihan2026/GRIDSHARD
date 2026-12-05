import asyncio
from collections import Counter
from datetime import datetime, timezone
from random import Random

from app import main, random_deck_event as event
from app.game.catalog import get_module_definition
from app.game.models import BattleState, BattleStatus
from app.game.pvp_session import PvPSessionService
from app.player_profile import PlayerProfile
from fastapi import HTTPException
import pytest


AT_OPEN = datetime(2027, 1, 25, tzinfo=timezone.utc)


def test_pilot_draws_distinct_normalized_roles_and_can_pause(monkeypatch):
    variants = {event.draw_deck(AT_OPEN, Random(seed)) for seed in range(20)}
    assert len(variants) == 20
    for deck in variants:
        assert len(set(deck)) == 6
        assert Counter(get_module_definition(card).combat_class for card in deck) == {
            'saldırı': 2, 'savunma': 2, 'taktik': 2,
        }
    assert event.available(AT_OPEN)
    assert not event.available(datetime(2027, 2, 1, tzinfo=timezone.utc))
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT', 'random_deck_event')
    assert not event.available(AT_OPEN)


def test_only_first_authoritative_win_gets_persisted_daily_reward():
    profile = PlayerProfile(player_id='pilot', display_name='Pilot')
    opening_balance = profile.circuit_credits, profile.flux_shards, profile.rating, profile.season_xp
    match = BattleState(battle_id=event.SESSION_PREFIX + '2027-01-25_one', match_type=event.MATCH_TYPE,
                        account_player_ids=('pilot',), ranked_eligible=False, status=BattleStatus.FINISHED,
                        winner_player_id='AI', finish_reason='core_destroyed')
    assert event.settle(profile, match, lambda: None) is None
    match.winner_player_id = 'pilot'
    match.finish_reason = 'inactivity_forfeit'
    assert event.settle(profile, match, lambda: None) is None
    match.finish_reason = 'core_destroyed'

    def fail():
        raise OSError('Interrupted persistence')

    with pytest.raises(OSError):
        event.settle(profile, match, fail)
    assert not event.status(profile, AT_OPEN)['rewarded']
    assert (profile.circuit_credits, profile.flux_shards, profile.rating, profile.season_xp) == opening_balance
    receipt = event.settle(profile, match, lambda: None)
    assert event.receipt_for(profile, match.battle_id) == receipt
    assert event.settle(profile, match, fail) == receipt
    match.battle_id = event.SESSION_PREFIX + '2027-01-25_two'
    assert event.settle(profile, match, fail) is None
    assert (profile.circuit_credits, profile.flux_shards, profile.rating, profile.season_xp) == (
        opening_balance[0] + 30, opening_balance[1] + 3, *opening_balance[2:])


def test_real_session_draws_server_deck_and_leaves_ranked_progression_out(monkeypatch):
    service = PvPSessionService()
    profile = PlayerProfile(player_id='pilot', display_name='Pilot')
    monkeypatch.setattr(main.player_profile_service, '_now_func', lambda: AT_OPEN)
    monkeypatch.setattr(main.player_profile_service, 'get_or_create', lambda _: profile)
    monkeypatch.setattr(main, 'pvp_service', service)
    monkeypatch.setattr(main, 'RUNTIME_STRICT', False)

    async def ensure_started(_):
        return None

    monkeypatch.setattr(main.pvp_tick_runner, 'ensure_started', ensure_started)
    request = main.LocalAiBattleStartRequest(player_id='pilot', battle_pool_ids=['ignored'], random_deck=True)
    monkeypatch.delenv('GRIDSHARD_S3_ACTIVITY_LOCAL', raising=False)
    with pytest.raises(HTTPException) as closed:
        asyncio.run(main.create_local_ai_session(request))
    assert closed.value.status_code == 404
    monkeypatch.setenv('GRIDSHARD_S3_ACTIVITY_LOCAL', '1')
    response = asyncio.run(main.create_local_ai_session(request))
    snapshot = response['snapshot']
    assert snapshot['match_type'] == event.MATCH_TYPE and snapshot['normalized'] and not snapshot['ranked_eligible']
    assert len(snapshot['players']['pilot']['battle_pool_ids']) == 6
    assert 'ignored' not in snapshot['players']['pilot']['battle_pool_ids']
    session = service.get_session(response['session_id'])
    assert session.engine.state.account_player_ids == ('pilot',)
    ai, = session.ai_player_ids
    core, = [unit for unit in session.engine.state.players[ai].modules.values() if unit.definition.id == 'core']
    session.engine.apply_damage(ai, core.instance_id, core.hp)
    session.engine.step()
    assert session.engine.state.winner_player_id == 'pilot'
    monkeypatch.setattr(main, '_team_member_profile', lambda _: profile)
    persisted = []
    monkeypatch.setattr(main, 'persist_player_data', persisted.append)
    main.process_completed_pvp_battle(session.engine.state)
    envelope = main._local_ai_snapshot_envelope(response['session_id'], 'pilot')
    assert persisted == ['pilot']
    assert envelope['snapshot']['event_reward']['contents'] == event.REWARD
    assert main.get_s3_activities('pilot')['random_deck']['rewarded']
