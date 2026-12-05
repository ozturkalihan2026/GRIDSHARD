from app.game import threshold_shield as card
from app.game.engine import BattleEngine
from app.game.models import BattleModule, BattleState, ModuleStatus, Position, TimedModuleEffect


def fixture(*, emp=False):
    engine = BattleEngine(BattleState('threshold-test'))
    defender = engine.add_player('defender')
    engine.add_player('opponent')
    unit = BattleModule.create('bulwark', card.definition())
    unit.status = ModuleStatus.ACTIVE
    unit.position = Position(1, 1)
    defender.modules[unit.instance_id] = unit
    if emp:
        unit.debuffs['emp_disabled'] = TimedModuleEffect('emp_disabled', 'EMP', 1000)
    return engine, unit


def hit(engine, unit, damage, source='opponent'):
    return engine.apply_damage('defender', unit.instance_id, damage, source_player_id=source)


def test_first_surviving_crossing_shields_subsequent_hits_for_four_seconds():
    engine, unit = fixture()
    assert hit(engine, unit, 134) == 134 and not unit.persistent_effects
    assert hit(engine, unit, 1) == 1 and unit.hp == 135
    shield = unit.persistent_effects['v2_shield_threshold']
    assert shield.data['shield_hp'] == 54 and shield.expires_at_ms == 4_000
    assert hit(engine, unit, 60) == 6
    engine.state.elapsed_ms = 4_000
    unit.hp = 270
    assert hit(engine, unit, 150) == 150
    assert hit(engine, unit, 5) == 5
    assert sum(event.type == 'core_effect_applied' for event in engine.state.events) == 1


def test_emp_self_damage_and_lethal_damage_produce_no_shield():
    for damage, source, emp in ((135, 'opponent', True), (135, 'defender', False), (270, 'opponent', False)):
        engine, unit = fixture(emp=emp)
        assert hit(engine, unit, damage, source) == damage
        assert not unit.persistent_effects and not unit.mechanic_state
