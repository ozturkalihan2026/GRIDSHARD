import pytest

from tools.breakpoint_pilot import BreakpointBattle, DEFENSE, PLAYER, PREPARATION_MS, simulate
from app.game.models import BattleStatus, ModuleStatus


def test_early_entry_requires_clearing_every_defender():
    battle = BreakpointBattle()
    assert battle.inner_core.status == ModuleStatus.RESERVE
    for defender in battle.outer_defenders:
        with pytest.raises(ValueError, match='ilk hattı'):
            battle.push_in()
        battle.apply_damage(DEFENSE, defender.instance_id, defender.hp, source_player_id=PLAYER, ignore_shields=True)
        battle.step()

    assert battle.state.status == BattleStatus.RUNNING
    battle.push_in()
    assert battle.inner_core.status == ModuleStatus.ACTIVE
    assert 'inner-reinforcement' not in battle.state.players[DEFENSE].modules
    with pytest.raises(ValueError):
        battle.push_in()


def test_waiting_gains_current_but_reinforces_the_second_line():
    early, waited = (simulate(wait) for wait in (False, True))
    for result in (early, waited):
        assert [stage for stage, _, _ in result['stages']] == [
            'breakpoint_preparation_started', 'breakpoint_inner_opened',
        ]
        assert result['winner'] == PLAYER
    _, early_at, early_line = early['stages'][-1]
    _, waited_at, stronger_line = waited['stages'][-1]
    assert waited_at - early_at == PREPARATION_MS
    assert not early_line['reinforced'] and stronger_line['reinforced']
    assert stronger_line['player_current'] > early_line['player_current']
