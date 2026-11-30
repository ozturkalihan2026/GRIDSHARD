from app.game import recovery_beacon
from app.game.catalog import get_module_definition
from app.game.engine import BattleEngine
from app.game.models import BattleModule, BattleState, ModuleStatus, Position, TimedModuleEffect


def fixture():
    engine = BattleEngine(BattleState("recovery-beacon-test"))
    defender = engine.add_player("defender")
    engine.add_player("opponent")

    def place(name, kind, hp=None):
        spec = recovery_beacon.definition() if kind == recovery_beacon.IDENTITY else get_module_definition(kind)
        module = BattleModule.create(name, spec)
        module.status = ModuleStatus.ACTIVE
        module.position = Position(1, 1)
        if hp is not None:
            module.hp = hp
        defender.modules[name] = module
        return module

    return engine, place


def kill(engine, module, source="opponent"):
    engine.apply_damage("defender", module.instance_id, module.hp, source_player_id=source, ignore_shields=True)


def test_loss_heals_weakest_once_even_with_two_beacons_and_simultaneous_deaths():
    engine, place = fixture()
    place("beacon-a", recovery_beacon.IDENTITY)
    place("beacon-b", recovery_beacon.IDENTITY)
    low = place("low", "shield", 10)
    high = place("high", "shield", 30)
    kill(engine, place("lost-one", "laser"))
    kill(engine, place("lost-two", "laser"))
    assert low.hp == 54 and high.hp == 30
    assert len([event for event in engine.state.events if event.type == "recovery_beacon_pulse"]) == 1
    engine.state.elapsed_ms += recovery_beacon.COOLDOWN_MS
    kill(engine, place("lost-three", "laser"))
    assert high.hp == 74


def test_beacon_loss_self_damage_and_emp_do_not_trigger_a_pulse():
    engine, place = fixture()
    beacon = place("beacon", recovery_beacon.IDENTITY)
    other = place("other-beacon", recovery_beacon.IDENTITY)
    target = place("target", "shield", 12)
    kill(engine, other)
    kill(engine, place("self", "laser"), "defender")
    beacon.debuffs["emp_disabled"] = TimedModuleEffect("emp_disabled", "EMP", 1000)
    kill(engine, place("emp-blocked", "laser"))
    assert target.hp == 12
    assert not any(event.type == "recovery_beacon_pulse" for event in engine.state.events)
