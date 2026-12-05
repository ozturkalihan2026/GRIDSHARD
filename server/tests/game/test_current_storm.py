import asyncio

import pytest
from fastapi import HTTPException

from app.game import current_storm
from app.game.engine import TICK_MS, BattleEngine
from app.game.models import BattleState


def test_warning_and_active_windows_repeat_on_the_battle_clock():
    assert current_storm.phase_at(24_900) == {"phase": "calm", "remaining_ms": 5_100}
    for start in (30_000, 70_000):
        assert current_storm.phase_at(start - 5_000) == {"phase": "warning", "remaining_ms": 5_000}
        assert current_storm.phase_at(start) == {"phase": "active", "remaining_ms": 10_000}
        pulses = [tick for tick in range(start - 5_000, start + 10_001, TICK_MS)
                  if current_storm.bonus_due(tick)]
        assert pulses == [start, start + 5_000]
    assert current_storm.phase_at(40_000) == {"phase": "calm", "remaining_ms": 30_000}
    assert current_storm.phase_at(80_000) == {"phase": "ended", "remaining_ms": 0}
    assert not current_storm.bonus_due(110_000)


def test_storm_pulse_grants_the_same_bonus_to_both_sides_without_restarting_regen():
    engine = BattleEngine(BattleState(battle_id="storm-fixture", match_type=current_storm.MATCH_TYPE))
    arena = BattleEngine(BattleState(battle_id="arena-fixture"))
    for battle in (engine, arena):
        battle.state.elapsed_ms = 30_000 - TICK_MS
        for owner in ("alpha", "beta"):
            player = battle.add_player(owner)
            player.current_regen_remainder_ms = 1_000
        battle._apply_passive_circuit_credit_income()

    for owner in ("alpha", "beta"):
        storm_player = engine.state.players[owner]
        arena_player = arena.state.players[owner]
        assert storm_player.circuit_credits == arena_player.circuit_credits + 1
        assert storm_player.total_circuit_credits_earned == arena_player.total_circuit_credits_earned + 1
        assert storm_player.current_regen_remainder_ms == arena_player.current_regen_remainder_ms
    pulses = [event.data["grants"] for event in engine.state.events if event.type == "current_storm_pulse"]
    assert pulses == [{"alpha": 1, "beta": 1}]


def test_storm_and_ordinary_income_share_the_same_cap():
    engine = BattleEngine(BattleState(battle_id="storm-fixture", match_type=current_storm.MATCH_TYPE))
    engine.state.elapsed_ms = 35_000 - TICK_MS
    player = engine.add_player("alpha")
    cap = engine.circuit_credit_config.maximum_current
    player.circuit_credits = cap - 1
    player.current_regen_remainder_ms = engine.circuit_credit_config.current_regen_interval_ms - TICK_MS
    before = player.total_circuit_credits_earned
    engine._apply_passive_circuit_credit_income()
    assert player.circuit_credits == cap
    assert player.total_circuit_credits_earned == before + 1
    assert engine.state.events[-1].data["grants"] == {"alpha": 0}


@pytest.mark.parametrize(("strict", "preview"), [(False, "0"), (True, "1")])
def test_preview_admission_is_closed_by_default_and_in_production(monkeypatch, strict, preview):
    from app import main

    monkeypatch.setattr(main, "RUNTIME_STRICT", strict)
    monkeypatch.setenv("GRIDSHARD_CURRENT_STORM_PREVIEW", preview)
    assert main.current_storm_preview() == {"available": False}
    request = main.LocalAiBattleStartRequest(player_id="storm-fixture", battle_pool_ids=[], current_storm=True)
    with pytest.raises(HTTPException) as rejected:
        asyncio.run(main.create_local_ai_session(request))
    assert rejected.value.status_code == 404
