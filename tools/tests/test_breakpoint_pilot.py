import pytest

from tools.breakpoint_pilot import BreakpointBattle, DEFENSE, PLAYER, simulate
from app.game.breakpoint import ROUTE_COMMANDS, ROUTE_FORMATIONS
from app.game.engine import TICK_MS
from app.game.models import BattleCommand, BattleStatus, ModuleStatus


@pytest.mark.parametrize('route', ROUTE_COMMANDS)
def test_route_requires_clearing_every_defender_and_uses_its_formation(route):
    battle = BreakpointBattle()
    assert battle.inner_core.status == ModuleStatus.RESERVE
    for defender in battle.outer_defenders:
        with pytest.raises(ValueError, match='ilk hattı'):
            battle.choose_route(route)
        battle.apply_damage(DEFENSE, defender.instance_id, defender.hp, source_player_id=PLAYER, ignore_shields=True)
        battle.step()

    assert battle.state.status == BattleStatus.RUNNING
    battle.enqueue_command(BattleCommand(PLAYER, ROUTE_COMMANDS[route], {}))
    battle.step()
    assert battle.inner_core.status == ModuleStatus.ACTIVE
    assert battle.view()['route'] == route
    assert tuple((unit.definition.id, unit.position.x, unit.position.y) for unit in battle.inner_defenders) == ROUTE_FORMATIONS[route]
    with pytest.raises(ValueError):
        battle.choose_route(route)


@pytest.mark.parametrize(('deck', 'preferred'), [
    (('shield_breaker',), 'shield'),
    (('laser', 'armor', 'pulse_cannon', 'repair'), 'artillery'),
])
def test_different_fighting_styles_benefit_from_different_routes(deck, preferred):
    results = {route: simulate(route, deck=deck) for route in ROUTE_COMMANDS}
    for result in results.values():
        assert [stage for stage, _, _ in result['stages']] == [
            'breakpoint_preparation_started', 'breakpoint_inner_opened',
        ]
        assert result['winner'] == PLAYER
    _, shield_at, shield = results['shield']['stages'][-1]
    _, artillery_at, artillery = results['artillery']['stages'][-1]
    assert shield_at == artillery_at and shield['player_current'] == artillery['player_current']
    assert min(results, key=lambda route: results[route]['finished_at_ms']) == preferred


def test_decision_pauses_the_battle_until_the_player_commits():
    battle = BreakpointBattle()
    for defender in battle.outer_defenders:
        battle.apply_damage(DEFENSE, defender.instance_id, defender.hp, ignore_shields=True)
    battle.step()
    at_choice = battle.state.elapsed_ms
    current = battle.state.players[PLAYER].circuit_credits
    battle.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
    for _ in range(12_000 // TICK_MS):
        battle.step()
    assert battle.phase == 'preparing' and battle.view()['route'] is None
    assert battle.state.elapsed_ms == at_choice and battle.state.players[PLAYER].circuit_credits == current
    assert list(battle.state.players[PLAYER].modules) == ['pilot-core']
    assert battle.inner_core.status == ModuleStatus.RESERVE

    battle.choose_route('artillery')
    with pytest.raises(ValueError):
        battle.choose_route('shield')
    assert battle.phase == 'inner' and battle.route == 'artillery'
