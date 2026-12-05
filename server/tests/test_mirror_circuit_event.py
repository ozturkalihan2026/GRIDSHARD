from dataclasses import replace
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app import mirror_circuit_event as event
from app.game.models import BattleState, BattleStatus
from app.player_profile import PlayerProfile


OPEN = datetime(2027, 5, 24, tzinfo=timezone.utc)
PERIOD = 'gridshard_2027_05_24'


def win():
    return BattleState(battle_id=f'{event.SESSION_PREFIX}{PERIOD}_{uuid4()}', season_id=PERIOD,
                       match_type=event.MATCH_TYPE, status=BattleStatus.FINISHED,
                       account_player_ids=('player',), winner_player_id='player', finish_reason='core_destroyed')


def test_pause_only_closes_admission_and_calendar_is_required(monkeypatch):
    profile = PlayerProfile(player_id='player', display_name='Pilot')
    monkeypatch.setattr(event, 'current_period', lambda kind, at: {'id': PERIOD} if at == OPEN else None)
    assert event.status(profile, OPEN)['can_start']
    assert event.status(profile, OPEN + timedelta(days=7)) is None
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT', event.MATCH_TYPE)
    assert event.status(profile, OPEN) is None
    reward = event.settle(profile, win(), OPEN + timedelta(days=7), lambda: None)
    after = event.status(profile, OPEN + timedelta(days=7))
    assert not after['can_start'] and after['pending'] == [reward]


def test_only_one_reward_can_be_earned_and_claimed_after_retry():
    profile = PlayerProfile(player_id='player', display_name='Pilot')
    match = win()

    def fail():
        raise OSError('Interrupted persistence')

    for invalid in (replace(match, battle_id='local-ai-preview'), replace(match, season_id='other'),
                    replace(match, finish_reason='player_forfeit'), replace(match, winner_player_id='ai')):
        assert event.settle(profile, invalid, OPEN, fail) is None
    with pytest.raises(OSError):
        event.settle(profile, match, OPEN, fail)
    assert event.reward_for_battle(profile, match.battle_id) is None

    reward = event.settle(profile, match, OPEN, lambda: None)
    assert [option['option_id'] for option in reward['options']] == ['attack', 'defense', 'tactical']
    assert event.settle(profile, match, OPEN, fail) == reward
    assert event.settle(profile, win(), OPEN, fail) is None
    before = profile.module_shards.copy()
    with pytest.raises(OSError):
        event.claim(profile, PERIOD, 'defense', OPEN, fail)
    assert profile.module_shards == before
    receipt = event.claim(profile, PERIOD, 'defense', OPEN, lambda: None)
    assert event.claim(profile, PERIOD, 'defense', OPEN, fail) == receipt
    with pytest.raises(ValueError):
        event.claim(profile, PERIOD, 'attack', OPEN, fail)
    body = receipt['rewards']
    target = body['module_definition_id']
    assert profile.module_shards == {**before, target: before.get(target, 0) + body['module_shards']}
    assert event.reward_for_battle(profile, match.battle_id)['receipt'] == receipt
