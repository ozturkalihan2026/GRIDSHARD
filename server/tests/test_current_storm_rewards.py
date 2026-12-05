from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app import current_storm_event as storm
from app.game.models import BattleStatus
from app.player_profile import PlayerProfile


def victory(owner, day, *, admitted=True):
    prefix = f"{storm.SESSION_PREFIX}{day}_" if admitted else "local-ai-"
    return SimpleNamespace(battle_id=prefix + str(uuid4()), match_type=storm.MATCH_TYPE,
                           status=BattleStatus.FINISHED, account_player_ids=(owner,),
                           winner_player_id=owner, is_draw=False, finish_reason="core_destroyed")


def test_only_first_admitted_win_per_day_earns_a_choice_that_survives_closure(monkeypatch):
    monkeypatch.setattr(storm, "available", lambda _: False)
    profile = PlayerProfile(player_id="storm-pilot", display_name="Storm Pilot")
    close = datetime(2027, 4, 26, tzinfo=timezone.utc)
    day = "2027-04-25"
    persist = lambda: None
    assert not storm.settle(profile, victory(profile.player_id, day, admitted=False), close, persist)
    battle = victory(profile.player_id, day)
    right = storm.settle(profile, battle, close, persist)
    assert right["day"] == day and right["receipt"] is None
    assert storm.settle(profile, battle, close, persist) == right
    other_battle = victory(profile.player_id, day)
    assert storm.settle(profile, other_battle, close, persist) is None
    assert storm.reward_for_battle(profile, battle.battle_id) == right
    assert storm.reward_for_battle(profile, other_battle.battle_id) is None
    assert storm.status(profile, close)["pending"] == [right]
    assert not storm.status(profile, close)["can_start"]

    old = profile.circuit_credits
    receipt = storm.claim(profile, day, "credits", close + timedelta(seconds=1), persist)
    assert profile.circuit_credits == old + 45
    assert storm.claim(profile, day, "credits", close, persist) == receipt
    assert storm.reward_for_battle(profile, battle.battle_id)["receipt"] == receipt
    with pytest.raises(ValueError, match="başka"):
        storm.claim(profile, day, "flux", close, persist)
    assert storm.status(profile, close) is None


def test_failed_claim_rolls_back_wallet_and_choice():
    profile = PlayerProfile(player_id="storm-pilot", display_name="Storm Pilot")
    now = datetime(2027, 4, 20, tzinfo=timezone.utc)
    day = now.date().isoformat()
    right = storm.settle(profile, victory(profile.player_id, day), now, lambda: None)
    assert right["receipt"] is None
    old_flux = profile.flux_shards

    def fail():
        raise OSError("write interrupted")

    with pytest.raises(OSError):
        storm.claim(profile, day, "flux", now, fail)
    assert profile.flux_shards == old_flux
    assert storm.claim(profile, day, "flux", now, lambda: None)["rewards"] == {"flux_shards": 5}
    assert profile.flux_shards == old_flux + 5
