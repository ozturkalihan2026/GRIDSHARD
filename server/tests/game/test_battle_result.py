from app.game.engine import BattleEngine
from app.game.models import (
    BattleCommand,
    BattleState,
    BattleStatus,
    ModuleStatus,
    Position,
)


def add(engine, player, iid, did, x, y):
    module=engine.grant_module(player,iid,did)
    module.status=ModuleStatus.ACTIVE
    module.position=Position(x,y)
    return module


def base_engine():
    engine=BattleEngine(BattleState(battle_id="result"))
    engine.add_player("a")
    engine.add_player("b")
    for player in ("a","b"):
        add(engine,player,f"{player}-core","core",2,1)
    engine.state.status=BattleStatus.RUNNING
    return engine


def test_single_core_destruction_finishes_match():
    engine=base_engine()
    core=engine.state.players["b"].modules["b-core"]
    engine.apply_damage("b","b-core",core.hp)
    engine._evaluate_battle_end()

    assert engine.state.status==BattleStatus.FINISHED
    assert engine.state.winner_player_id=="a"
    assert engine.state.loser_player_id=="b"
    assert engine.state.is_draw is False
    assert engine.state.finish_reason=="core_destroyed"


def test_battle_finished_event_contains_summary():
    engine=base_engine()
    core=engine.state.players["b"].modules["b-core"]
    engine.apply_damage("b","b-core",core.hp)
    engine._evaluate_battle_end()

    event=engine.state.events[-1]
    assert event.type=="battle_finished"
    assert "a" in event.data["summary"]
    assert "b" in event.data["summary"]


def test_finished_match_no_longer_advances_on_next_step():
    engine=base_engine()
    core=engine.state.players["b"].modules["b-core"]
    engine.apply_damage("b","b-core",core.hp)
    engine._evaluate_battle_end()
    tick_before=engine.state.tick

    engine.step()

    assert engine.state.tick==tick_before


def test_simultaneous_equal_core_destruction_is_draw():
    engine=base_engine()
    for player in ("a","b"):
        core=engine.state.players[player].modules[f"{player}-core"]
        engine.apply_damage(player,f"{player}-core",core.hp)

    engine._evaluate_battle_end()

    assert engine.state.is_draw is True
    assert engine.state.winner_player_id is None
    assert engine.state.finish_reason=="simultaneous_core_destroyed"


def test_summary_contains_current_and_no_removed_energy_data():
    engine=base_engine()
    engine.state.players["a"].circuit_credits=42
    core=engine.state.players["b"].modules["b-core"]
    engine.apply_damage("b","b-core",core.hp)
    engine._evaluate_battle_end()

    summary=engine.state.result_summary["a"]
    assert summary["circuit_credits"]==42
    assert not any("energy" in key or "heat" in key for key in summary)
    assert all(row["definition_id"] != "core" for row in summary["damage_by_module"])


def test_match_end_does_not_pause_before_core_is_destroyed():
    engine=base_engine()
    engine._evaluate_battle_end()
    assert engine.state.status==BattleStatus.RUNNING


def test_forfeit_result_and_board_freeze_on_the_same_tick():
    engine = base_engine()
    engine.step()
    elapsed = engine.state.elapsed_ms
    engine.enqueue_command(BattleCommand("a", "forfeit_battle"))
    engine.step()
    assert engine.state.elapsed_ms == elapsed
    assert engine.state.finished_at_ms == elapsed
    assert engine.state.events[-1].data["finished_at_ms"] == elapsed
