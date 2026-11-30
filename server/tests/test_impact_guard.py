from app.game import impact_guard
from app.game.battle_actions_v2 import hit, shield
from app.game.engine import BattleEngine
from app.game.models import BattleModule, BattleState, ModuleStatus, Position, TimedModuleEffect
from app.game.pvp_session import module_signature_badges


def encounter():
    engine = BattleEngine(BattleState('guard-contract'))
    engine.add_player('attack')
    defense = engine.add_player('defend')
    weapon = engine.grant_module('attack', 'gun', 'laser')
    guard = BattleModule.create('guard', impact_guard.definition())
    guard.status, guard.position = ModuleStatus.ACTIVE, Position(0, 0)
    defense.modules[guard.instance_id] = guard
    return engine, weapon, guard


def strike(engine, weapon, guard, amount, **kwargs):
    hit(engine, 'attack', weapon, 'defend', guard, amount, **kwargs)


def test_four_hostile_hp_hits_arm_one_block_with_a_hard_cap():
    engine, weapon, guard = encounter()
    for expected in range(1, 5):
        strike(engine, weapon, guard, 15)
        assert impact_guard.charge(guard) == expected
    assert module_signature_badges(engine.state.players['defend'], guard, 0)[0]['value'] == 4
    hp = guard.hp
    strike(engine, weapon, guard, 100)
    assert hp - guard.hp == 100 - impact_guard.BLOCK_LIMIT
    assert impact_guard.charge(guard) == 0
    strike(engine, weapon, guard, 20)
    assert impact_guard.charge(guard) == 1
    assert [event.type for event in engine.state.events if event.type.startswith('impact_guard')] == [
        'impact_guard_ready', 'impact_guard_blocked']


def test_shields_periodic_piercing_and_emp_do_not_prime_the_guard():
    engine, weapon, guard = encounter()
    shield(engine, 'defend', guard, guard, 20)
    strike(engine, weapon, guard, 20)
    assert guard.hp == guard.definition.max_hp
    strike(engine, weapon, guard, 15, damage_kind='dot')
    strike(engine, weapon, guard, 15, piercing=True)
    guard.debuffs['emp_disabled'] = TimedModuleEffect('emp_disabled', 'EMP', 1_000)
    strike(engine, weapon, guard, 15)
    assert impact_guard.charge(guard) == 0


def test_sparse_heavy_hits_generate_less_protection_at_equal_raw_damage():
    rapid, light, rapid_guard = encounter()
    sparse, heavy, sparse_guard = encounter()
    for _ in range(8):
        strike(rapid, light, rapid_guard, 10)
    for _ in range(2):
        strike(sparse, heavy, sparse_guard, 40)
    assert rapid_guard.hp > sparse_guard.hp
    assert impact_guard.charge(sparse_guard) == 2
