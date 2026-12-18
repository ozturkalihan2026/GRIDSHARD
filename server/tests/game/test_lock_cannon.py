from dataclasses import replace

import pytest

from app.game.battle_actions_v2 import shield, tick
from app.arena_canon import MODULES, unlocked_module_ids
from app.game.catalog import BASIC_MODULE_DEFINITIONS
from app.game.lock_cannon import IDENTITY, SIGNATURE, definition
from app.game.models import BattleCommand, BattlePool, TimedModuleEffect
from app.liveops_calendar import utc
from test_main_current_only_v2 import advance, battle, place


@pytest.fixture
def deploy_candidate(monkeypatch):
    def deploy(engine, talent=None):
        if IDENTITY in MODULES:
            if talent:
                choice = 'power' if talent == 'quick_aim' else 'resilience'
                engine.state.player_module_talents['a'] = {IDENTITY: {'1': choice}}
        else:
            monkeypatch.setitem(BASIC_MODULE_DEFINITIONS, IDENTITY, definition(talent))
        player = engine.state.players['a']
        player.battle_pool = BattlePool((IDENTITY, 'laser', 'shield', 'armor', 'repair', 'amplifier'))
        player.circuit_credits = 12
        engine.enqueue_command(BattleCommand('a', 'deploy_module', {'definition_id': IDENTITY}))
        engine.step()
        return next(module for module in player.modules.values() if module.definition.id == IDENTITY)

    return deploy


def gun_attacks(engine, gun):
    return [
        event for event in engine.state.events
        if event.type == 'attack_performed' and event.data['attacker_module_id'] == gun.instance_id
    ]


def aims(engine):
    return [event for event in engine.state.events if event.type == 'lock_cannon_aim_started']


def test_level_one_stats_and_no_early_acquisition():
    card = definition()
    assert (card.rarity, card.current_cost, card.max_hp, card.base_damage, card.cooldown_ms) == (
        'legendary', 4, 155, 27, 2_100,
    )
    assert IDENTITY not in unlocked_module_ids(1700, moment=utc('2027-09-12T23:59:59Z'))


def test_normal_deployment_starts_its_own_clock_and_aim_replaces_one_shot(deploy_candidate):
    engine = battle()
    advance(engine, 3_300)
    gun = deploy_candidate(engine)
    assert gun.position in engine.board.placeable_positions
    assert engine.state.players['a'].total_circuit_credits_spent == 4
    advance(engine, 6_200)
    assert not aims(engine)
    assert [(event.at_ms, event.data['raw_damage']) for event in gun_attacks(engine, gun)] == [
        (3_300, 27), (5_400, 27), (7_500, 27),
    ]
    advance(engine, 200)
    aim, = aims(engine)
    assert (aim.at_ms, aim.data['ready_at_ms']) == (9_600, 10_800)
    gun.mechanic_state['v2_damage_charge'] = {'value': 0.5, 'source': 'a-core'}
    gun.mechanic_state['v2_speed_charge'] = {'value': 0.5, 'source': 'a-core'}
    advance(engine, 1_000)
    assert len(gun_attacks(engine, gun)) == 3
    tick(engine)
    tick(engine)
    shot = gun_attacks(engine, gun)[-1]
    assert (shot.at_ms, shot.data['signature'], shot.data['raw_damage'], shot.data['damage']) == (
        10_800, SIGNATURE, 76, 76,
    )
    assert len(gun_attacks(engine, gun)) == 4
    assert gun.cooldowns_ready_at_ms['attack'] == 12_900


@pytest.mark.parametrize('counter,reason', [
    ('emp', 'source_disabled'),
    ('phase', 'target_phased'),
    ('destroy', 'target_lost'),
    ('deploy', 'target_changed'),
])
def test_counterplay_ends_aim_and_starts_a_fresh_charge(deploy_candidate, counter, reason):
    engine = battle()
    target = place(engine, 'b', 'phase_armor' if counter == 'phase' else 'repair')
    if counter == 'phase':
        target.definition = replace(target.definition, cooldown_ms=6_500)
    gun = deploy_candidate(engine)
    advance(engine, 6_300)
    assert [event.at_ms for event in aims(engine)] == [6_300]

    if counter == 'emp':
        gun.debuffs['emp_disabled'] = TimedModuleEffect('emp_disabled', 'EMP', 7_000)
    elif counter == 'destroy':
        engine.apply_damage('b', target.instance_id, target.hp)
    elif counter == 'deploy':
        place(engine, 'b', 'barrier')
    advance(engine, 1_300)

    cancel, = [event for event in engine.state.events if event.type == 'lock_cannon_aim_cancelled']
    assert cancel.data['reason'] == reason
    assert cancel.data['target_module_id'] == target.instance_id
    assert all(event.data['signature'] != SIGNATURE for event in gun_attacks(engine, gun))
    advance(engine, cancel.at_ms + 6_000 - engine.state.elapsed_ms)
    assert len(aims(engine)) == 1
    advance(engine, 2_200)
    assert aims(engine)[1].at_ms >= cancel.at_ms + 6_000


def test_lock_shot_uses_existing_armor_and_shields_and_reports_actual_hp_loss(deploy_candidate):
    engine = battle()
    target = place(engine, 'b', 'armor')
    gun = deploy_candidate(engine)
    advance(engine, 7_400)
    before = target.hp
    shield(engine, 'b', target, target, 100)
    engine.step()
    shot, = [event for event in gun_attacks(engine, gun) if event.data['signature'] == SIGNATURE]
    assert shot.data['raw_damage'] == 76
    assert shot.data['reduced_damage'] == 19
    assert shot.data['damage'] == 0 and target.hp == before
    assert target.persistent_effects['v2_shield_guard'].data['shield_hp'] == 43


@pytest.mark.parametrize('talent,windup,hp', [
    (None, 1_200, 155), ('quick_aim', 1_100, 155), ('reinforced_frame', 1_200, 167),
])
@pytest.mark.parametrize('upgrade_level', [0, 14])
def test_talents_change_only_aim_time_or_max_hp(deploy_candidate, talent, windup, hp, upgrade_level):
    engine = battle()
    engine.state.player_upgrade_levels['a'] = {IDENTITY: upgrade_level}
    gun = deploy_candidate(engine, talent)
    advance(engine, 7_500)
    scale = 1.04 ** upgrade_level
    assert gun.definition.max_hp == round(hp * scale)
    aim, = aims(engine)
    assert aim.data['windup_ms'] == windup
    attacks = gun_attacks(engine, gun)
    assert [attack.data['raw_damage'] for attack in attacks] == [round(27 * scale)] * 3 + [76]
    assert attacks[-1].at_ms - aim.at_ms == windup


@pytest.mark.parametrize('talent', [None, 'quick_aim', 'reinforced_frame'])
@pytest.mark.parametrize('emp_at', range(6_400, 7_801, 100))
def test_emp_timing_across_the_counterplay_window(deploy_candidate, talent, emp_at):
    engine = battle()
    gun = deploy_candidate(engine, talent)
    advance(engine, emp_at - engine.state.elapsed_ms)
    gun.debuffs['emp_disabled'] = TimedModuleEffect('emp_disabled', 'EMP', 8_000)
    advance(engine, 8_100 - engine.state.elapsed_ms)

    start, = aims(engine)
    lock_shots = [attack for attack in gun_attacks(engine, gun) if attack.data['signature'] == SIGNATURE]
    assert bool(lock_shots) == (start.data['ready_at_ms'] < emp_at)
    if lock_shots:
        assert lock_shots[0].data['raw_damage'] == 76


@pytest.mark.parametrize('talent', [None, 'quick_aim', 'reinforced_frame'])
@pytest.mark.parametrize('damage', [154, 155, 160, 166, 167])
def test_armor_branch_survives_its_hp_threshold_without_changing_damage(deploy_candidate, talent, damage):
    engine = battle()
    gun = deploy_candidate(engine, talent)
    advance(engine, 7_200)
    engine.apply_damage('a', gun.instance_id, damage, source_player_id='b', source_module_id='b-core')
    advance(engine, 500)
    survived = damage < (167 if talent == 'reinforced_frame' else 155)
    lock_shots = [attack for attack in gun_attacks(engine, gun) if attack.data['signature'] == SIGNATURE]
    assert bool(gun.hp) == survived
    assert [shot.data['raw_damage'] for shot in lock_shots] == ([76] if survived else [])
