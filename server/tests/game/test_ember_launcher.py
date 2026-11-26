from app.game.battle_actions_v2 import hit, shield, support_actions
from app.game.ember_launcher import BURN, IDENTITY, definition
from app.game.models import BattleModule, ModuleStatus
from app.game.module_effects_v7 import tick_delayed
from app.game.pvp_session import module_signature_badges
from app.module_roster import MODULE_SPECS
from test_main_current_only_v2 import battle, place


def launcher(engine, name='ember'):
    weapon = BattleModule.create(name, definition())
    weapon.status = ModuleStatus.ACTIVE
    engine.state.players['a'].modules[name] = weapon
    return weapon


def time(engine, moment):
    engine.state.elapsed_ms = moment
    tick_delayed(engine)


def test_candidate_applies_three_ticks_without_replaying_at_same_timestamp():
    assert IDENTITY not in MODULE_SPECS
    engine = battle()
    gun = launcher(engine)
    target = place(engine, 'b', 'repair')
    before = target.hp
    assert hit(engine, 'a', gun, 'b', target, 16) == 16
    for moment in (1000, 1000, 2000, 2000, 3000, 3000, 4000):
        time(engine, moment)
    ticks = [event for event in engine.state.events if event.type == 'attack_performed'
             and event.data['signature'] == BURN]
    assert [event.at_ms for event in ticks] == [1000, 2000, 3000]
    assert target.hp == before - 16 - 18 and BURN not in target.debuffs


def test_refresh_keeps_one_burn_and_updates_remaining_duration():
    engine = battle()
    gun = launcher(engine)
    second = launcher(engine, 'other')
    target = place(engine, 'b', 'repair')
    hit(engine, 'a', gun, 'b', target, 16)
    time(engine, 500)
    hit(engine, 'a', second, 'b', target, 16)
    time(engine, 1000)
    assert module_signature_badges(engine.state.players['b'], target, 1000)[0] == {
        'kind': BURN, 'value': 3, 'remaining_ms': 2501}
    time(engine, 1500)
    assert target.debuffs[BURN].data['source_module_id'] == second.instance_id
    assert target.debuffs[BURN].data['ticks'] == 2
    engine.apply_damage('a', second.instance_id, second.hp)
    time(engine, 1600)
    assert BURN not in target.debuffs


def test_full_shield_and_phase_prevent_ignition_and_cleanse_removes_pending_ticks():
    engine = battle()
    gun = launcher(engine)
    target = place(engine, 'b', 'phase_armor')
    assert hit(engine, 'a', gun, 'b', target, 16) == 0
    assert BURN not in target.debuffs
    target = place(engine, 'b', 'repair')
    shield(engine, 'b', target, target, 40)
    assert hit(engine, 'a', gun, 'b', target, 16) == 0
    assert BURN not in target.debuffs
    target.persistent_effects.clear()
    hit(engine, 'a', gun, 'b', target, 16)
    place(engine, 'b', 'cleanser')
    support_actions(engine, 'b', 'a')
    assert BURN not in target.debuffs
    remaining = target.hp
    time(engine, 1000)
    assert target.hp == remaining
