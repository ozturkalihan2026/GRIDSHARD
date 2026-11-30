from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'server'))

from app.game.board import CORE_POSITION
from app.game.engine import TICK_MS
from app.game.models import BattleCommand, BattleStatus, ModuleStatus, Position
from tools.gate_defense_prototype import (
    BREACH_DAMAGE,
    BREACH_LIMIT,
    CURRENT_INTERVAL_MS,
    DEFENSE,
    LANE,
    MERGE_COSTS,
    MOVE_INTERVAL_MS,
    PLAYER,
    GateDefensePrototype,
    merge_level,
)


DECK = ('laser', 'pulse_cannon', 'railgun', 'missile_launcher', 'drone_bay', 'arc_cannon')


@pytest.fixture
def run():
    return GateDefensePrototype(DECK, owned=set(DECK))


def defenders(run):
    return [unit for unit in run.defense.modules.values() if unit.status == ModuleStatus.ACTIVE]


def advance(run, milliseconds):
    for _ in range(milliseconds // TICK_MS):
        run.step()


def test_real_deploy_and_attack_damage_a_moving_defense(run):
    target, = defenders(run)
    assert run.player.battle_pool.module_definition_ids == DECK
    assert target.position == Position(4, 2)
    run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
    advance(run, MOVE_INTERVAL_MS)

    assert target.position == Position(3, 2)
    assert 0 < target.hp < target.definition.max_hp
    assert any(event.type == 'module_placed' and event.data['player_id'] == PLAYER
               for event in run.state.events)


def test_route_snakes_through_fourteen_cells_before_the_upper_left_gate(run):
    assert LANE == tuple(Position(x, y) for y, columns in (
        (2, range(4, -1, -1)), (1, range(5)), (0, range(4, -1, -1)),
    ) for x in columns)
    assert len(LANE[:-1]) == 14
    assert CORE_POSITION in LANE[:-1]
    assert LANE[-1] == Position(0, 0)
    current = run.player.circuit_credits
    core_hp = run.core.hp
    first, = defenders(run)
    for index, cell in enumerate(LANE[:-1]):
        assert first.position == cell
        assert {unit.position for unit in defenders(run)} == set(LANE[:index + 1])
        assert run.defenders_spawned == index + 1
        assert run.core.hp == core_hp
        advance(run, MOVE_INTERVAL_MS - TICK_MS)
        assert run.defenders_spawned == index + 1
        if index == 0:
            assert run.state.elapsed_ms < CURRENT_INTERVAL_MS
            assert run.player.circuit_credits == current
        run.step()
        if index == 0:
            assert run.player.circuit_credits == current + 1
    assert run.core.hp == core_hp - BREACH_DAMAGE


def test_remove_only_an_own_active_module_and_redeploy_in_the_same_cell(run):
    run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
    run.step()
    laser = next(unit for unit in run.player.modules.values() if unit.definition.id == 'laser')
    with pytest.raises(ValueError, match='sökülemez'):
        run.remove_module(run.core.instance_id)
    with pytest.raises(ValueError, match='sökülemez'):
        run.remove_module(defenders(run)[0].instance_id)
    credits = run.player.circuit_credits
    slot = laser.position
    run.remove_module(laser.instance_id)
    assert laser.instance_id not in run.player.modules
    assert run.player.circuit_credits == credits
    assert run.replacement_cell == slot
    run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'pulse_cannon'}))
    run.step()
    replacement = next(unit for unit in run.player.modules.values() if unit.definition.id == 'pulse_cannon')
    assert replacement.position == slot
    assert run.replacement_cell is None
    assert run.player.circuit_credits == credits - replacement.definition.current_cost


def deploy(run, definition_id):
    before = set(run.player.modules)
    run.player.circuit_credits = run.circuit_credit_config.maximum_current
    run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': definition_id}))
    run.step()
    instance_id, = set(run.player.modules) - before
    return run.player.modules[instance_id]


def test_merge_keeps_the_first_cell_upgrades_attack_and_charges_once(run):
    first = deploy(run, 'laser')
    second = deploy(run, 'laser')
    original_hp, original_damage = first.definition.max_hp, first.definition.base_damage
    first.hp = second.hp = original_hp // 2
    second.cooldowns_ready_at_ms['attack'] = run.state.elapsed_ms + 3000
    current = run.player.circuit_credits
    first_position, second_position = first.position, second.position

    upgraded = run.merge_modules(first.instance_id, second.instance_id, expected_level=1)

    assert upgraded is first and merge_level(first) == 2
    assert upgraded.definition.id == 'laser'
    assert first.position == first_position
    assert not any(unit.position == second_position for unit in run.player.modules.values())
    assert upgraded.definition.max_hp > original_hp
    assert upgraded.definition.base_damage > original_damage
    assert upgraded.hp == round(upgraded.definition.max_hp / 2)
    assert upgraded.cooldowns_ready_at_ms['attack'] == second.cooldowns_ready_at_ms['attack']
    assert run.player.circuit_credits == current - MERGE_COSTS[1]
    with pytest.raises(ValueError):
        run.merge_modules(first.instance_id, second.instance_id, expected_level=1)
    assert run.player.circuit_credits == current - MERGE_COSTS[1]


def test_higher_merge_cost_and_invalid_pairs_leave_the_board_and_current_intact(run):
    first, second, third, fourth = (deploy(run, 'laser') for _ in range(4))
    other = deploy(run, 'pulse_cannon')
    level_two = run.merge_modules(first.instance_id, second.instance_id, expected_level=1)
    with pytest.raises(ValueError, match='türü ve seviyesi'):
        run.merge_modules(third.instance_id, other.instance_id, expected_level=1)
    with pytest.raises(ValueError, match='türü ve seviyesi'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=2)
    run.merge_modules(third.instance_id, fourth.instance_id, expected_level=1)

    run.player.circuit_credits = MERGE_COSTS[2] - 1
    before = dict(run.player.modules)
    with pytest.raises(ValueError, match='güncel değil'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=1)
    with pytest.raises(ValueError, match='Yetersiz Akım'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=2)
    assert run.player.modules == before
    assert run.player.circuit_credits == MERGE_COSTS[2] - 1
    run.player.circuit_credits = MERGE_COSTS[2]
    assert merge_level(run.merge_modules(level_two.instance_id, third.instance_id, expected_level=2)) == 3
    assert run.player.circuit_credits == 0


def test_normal_deploys_earn_first_boost_without_scripted_damage(run):
    for tick in range(900):
        if tick % (1_000 // TICK_MS) == 0 and run.player.circuit_credits >= 3:
            run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
        run.step()
        if run.offers:
            break
    assert run.kills == 5
    assert run.level == 2
    assert run.offers == ('charge_core', 'extra_current')
    maximum = run.circuit_credit_config.maximum_current
    run.player.circuit_credits = maximum - 1
    earned = run.player.total_circuit_credits_earned
    run.choose_boost('extra_current')
    assert run.player.circuit_credits == maximum
    assert run.player.total_circuit_credits_earned == earned + 1


def test_third_breach_finishes_even_while_core_is_alive(run):
    hp = run.core.hp
    first, = defenders(run)
    advance(run, MOVE_INTERVAL_MS * (len(LANE) - 2))
    for breaches in range(1, BREACH_LIMIT + 1):
        advance(run, MOVE_INTERVAL_MS)
        assert run.breaches == breaches
        assert run.core.hp == hp - BREACH_DAMAGE * breaches
        assert first.instance_id not in run.defense.modules
        if breaches < BREACH_LIMIT:
            assert run.state.status == BattleStatus.RUNNING
    assert run.state.status == BattleStatus.FINISHED
    assert run.state.finish_reason == 'gate_breach_limit'
    assert run.core.hp > 0
    assert run.kills == 0
    elapsed, spawned = run.state.elapsed_ms, run.defenders_spawned
    advance(run, 3_000)
    assert (run.state.elapsed_ms, run.defenders_spawned, run.breaches) == (elapsed, spawned, BREACH_LIMIT)


def test_five_kills_raise_all_active_and_new_defenders_to_the_same_level(run):
    advance(run, 6_000)
    dead, survivors = defenders(run)[:5], defenders(run)[5:]
    for target in dead:
        run.apply_damage(DEFENSE, target.instance_id, target.hp, source_player_id=PLAYER)
    damaged = survivors[0]
    start_hp = damaged.definition.max_hp
    run.apply_damage(DEFENSE, damaged.instance_id, start_hp // 2, source_player_id=PLAYER)
    run.step()

    assert run.kills == 5 and run.level == 2
    assert defenders(run) == survivors
    assert all(merge_level(target) == 2 and target.definition.max_hp > start_hp for target in survivors)
    assert damaged.hp == round(damaged.definition.max_hp / 2)
    assert len(set(run.offers)) == 2
    paused = run.state.elapsed_ms
    advance(run, 2_000)
    assert run.state.elapsed_ms == paused and run.defenders_spawned == 7
    run.choose_boost('charge_core')
    assert run.player.core_power_charge == 100
    assert run.offers == ()
    with pytest.raises(ValueError, match='güçlendirme'):
        run.choose_boost('extra_current')
    advance(run, MOVE_INTERVAL_MS)
    assert run.defenders_spawned == 8
    assert all(merge_level(target) == 2 for target in defenders(run))
    assert defenders(run)[-1].position == LANE[0]


def test_simultaneous_kills_preserve_each_five_kill_boost(run):
    advance(run, 10_000)
    for target in defenders(run)[:10]:
        run.apply_damage(DEFENSE, target.instance_id, target.hp, source_player_id=PLAYER)
    run.step()
    assert run.kills == 10 and run.level == 3
    assert run.boost_level == 2
    target, = defenders(run)
    assert merge_level(target) == 3
    run.choose_boost('extra_current')
    assert run.boost_level == 3
    hp = target.hp
    run.choose_boost('weaken_line')
    assert 0 < target.hp < hp
    assert not run.offers


def test_all_merge_price_bands_and_a_reachable_level_fifteen(run):
    assert [MERGE_COSTS[level] for level in range(1, 15)] == [3] * 5 + [4] * 5 + [5] * 4
    for tick in range(1100):
        if run.level == 15 or run.state.status == BattleStatus.FINISHED:
            break
        if run.offers:
            run.choose_boost('extra_current' if 'extra_current' in run.offers else run.offers[0])
        if tick % 15 == 0 and run.player.circuit_credits >= 3:
            lasers = [unit for unit in run.player.modules.values() if unit.definition.id == 'laser']
            if len(lasers) == len(LANE) - 1:
                run.remove_module(min(lasers, key=merge_level).instance_id)
            run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
        run.step()
    assert run.level == 15 and run.kills >= 70
    run.choose_boost(run.offers[0])
    for module in [unit for unit in run.player.modules.values() if unit.definition.id == 'laser'][:4]:
        run.remove_module(module.instance_id)
    assert run.deployment_level == 14
    first, second, third, fourth = (deploy(run, 'laser') for _ in range(4))
    assert all(merge_level(unit) == 14 for unit in (first, second, third, fourth))
    current = run.player.circuit_credits
    run.merge_modules(first.instance_id, second.instance_id, expected_level=14)
    assert merge_level(first) == 15 and run.player.circuit_credits == current - 5
    run.player.circuit_credits = 5
    run.merge_modules(third.instance_id, fourth.instance_id, expected_level=14)
    with pytest.raises(ValueError, match='seviye sınırında'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=15)


@pytest.mark.parametrize('deck, owned', [
    (DECK[:-1], set(DECK)),
    (DECK[:-1] + (DECK[0],), set(DECK)),
    (DECK, set(DECK[:-1])),
    (DECK[:-1] + ('armor',), set(DECK) | {'armor'}),
])
def test_deck_requires_six_distinct_owned_attack_modules(deck, owned):
    with pytest.raises(ValueError, match='altı farklı saldırı modülü'):
        GateDefensePrototype(deck, owned=owned)
