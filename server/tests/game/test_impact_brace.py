import pytest

from app.arena_canon import module_stats, unlocked_module_ids
from app.game import impact_brace
from app.game.battle_actions_v2 import hit, shield
from app.game.catalog import BASIC_MODULE_DEFINITIONS
from app.game.core_actions_v5 import strike
from app.game.models import BattleCommand, BattlePool, TimedModuleEffect
from app.game.pvp_session import PvPSessionService
from app.game.result import damage_by_module_from_events
from app.liveops_calendar import utc
from app.module_roster import MODULE_SPECS
from app.season_module_releases import MANIFEST
from test_main_current_only_v2 import advance, battle, place


IDENTITY = impact_brace.IDENTITY
DECK = (IDENTITY, 'armor', 'shield', 'laser', 'reflector', 'repair')


@pytest.fixture
def deploy_braces(monkeypatch):
    monkeypatch.setitem(BASIC_MODULE_DEFINITIONS, IDENTITY, impact_brace.definition())

    def deploy(engine, count=1):
        player = engine.state.players['a']
        player.battle_pool = BattlePool(DECK)
        player.circuit_credits = 12
        for _ in range(count):
            engine.enqueue_command(BattleCommand('a', 'deploy_module', {'definition_id': IDENTITY}))
        engine.step()
        return [unit for unit in player.modules.values() if unit.definition.id == IDENTITY]

    return deploy


@pytest.fixture
def linked_battle(deploy_braces):
    def setup(target_definition='armor'):
        engine = battle()
        target = place(engine, 'a', target_definition)
        brace, = deploy_braces(engine)
        advance(engine, impact_brace.CYCLE_MS)
        assert events(engine, 'bond_started')
        attacker = place(engine, 'b', 'laser')
        return engine, brace, target, attacker

    return setup


def events(engine, suffix):
    return [event for event in engine.state.events if event.type == 'impact_brace_' + suffix]


def test_base_stats_and_planned_release_do_not_unlock_the_candidate():
    card = impact_brace.definition()
    assert (card.rarity, card.combat_class, card.current_cost, card.max_hp, card.base_damage, card.cooldown_ms) == (
        'legendary', 'savunma', 4, 310, 0, 9000,
    )
    planned, = (release for release in MANIFEST['roadmap'] if any(m['id'] == IDENTITY for m in release['modules']))
    assert planned['status'] == 'planned' and planned['season_offset'] == 9
    assert planned['modules'][0]['arena_unlock'] == 8
    assert IDENTITY not in unlocked_module_ids(2650, moment=utc('2027-10-18T00:00:00Z'))


def test_placement_starts_its_own_clock_and_selects_lowest_hp_ratio_with_stable_tie(deploy_braces):
    engine = battle()
    reflector = place(engine, 'a', 'reflector')
    armor = place(engine, 'a', 'armor')
    shield_unit = place(engine, 'a', 'shield')
    advance(engine, 3300)
    brace, = deploy_braces(engine)
    advance(engine, 8900)
    assert not events(engine, 'bond_started')
    engine.state.players['a'].modules['a-core'].hp = 1
    armor.hp = armor.definition.max_hp // 2
    reflector.hp = reflector.definition.max_hp // 2
    shield_unit.hp = shield_unit.definition.max_hp * 3 // 4
    # Equal ratios with different HP and the later placement first by ID.
    assert armor.hp * reflector.definition.max_hp == reflector.hp * armor.definition.max_hp
    engine.step()
    opened, = events(engine, 'bond_started')
    assert (opened.at_ms, opened.data['ends_at_ms'], opened.data['target_module_id']) == (
        12300, 15300, armor.instance_id,
    )
    assert opened.data['source_module_id'] == brace.instance_id
    assert engine.state.players['a'].total_circuit_credits_spent == 4
    assert not any(event.type == 'attack_performed' and event.data['attacker_module_id'] == brace.instance_id
                   for event in engine.state.events)


def test_transfer_follows_armor_and_shields_and_counts_each_hp_once(linked_battle):
    engine, brace, armor, attacker = linked_battle()
    shield(engine, 'a', armor, armor, 15)
    shield(engine, 'a', brace, brace, 100)
    before = armor.hp
    assert hit(engine, 'b', attacker, 'a', armor, 100) == 39
    assert armor.hp == before - 39 and brace.hp == 310 - 21
    assert brace.persistent_effects['v2_shield_guard'].data['shield_hp'] == 100
    transfer, = events(engine, 'damage_redirected')
    assert (transfer.data['damage'], transfer.data['remaining_hp']) == (21, 39)
    defender = engine.state.players['a']
    enemy = engine.state.players['b']
    assert (enemy.attack_current_total, defender.defense_current_total) == (39, 39)
    dealt = {row['definition_id']: row for row in damage_by_module_from_events(enemy, engine.state.events)}
    defense = {row['definition_id']: row for row in damage_by_module_from_events(defender, engine.state.events)}
    assert dealt['laser']['damage'] == 60
    assert defense[IDENTITY]['damage_absorbed'] == 21


def test_each_bond_has_one_cumulative_cap_and_no_overflow_to_another_brace(deploy_braces):
    engine = battle()
    target = place(engine, 'a', 'repair')
    first, second = deploy_braces(engine, count=2)
    advance(engine, impact_brace.CYCLE_MS)
    opened, = events(engine, 'bond_started')
    assert opened.data['source_module_id'] == first.instance_id
    attacker = place(engine, 'b', 'laser')
    assert hit(engine, 'b', attacker, 'a', target, 100) == 65
    assert hit(engine, 'b', attacker, 'a', target, 100) == 75
    assert first.hp == 250 and second.hp == 310
    assert [event.data['damage'] for event in events(engine, 'damage_redirected')] == [35, 25]
    ended, = events(engine, 'bond_ended')
    assert ended.data['reason'] == 'transfer_limit'
    assert hit(engine, 'b', attacker, 'a', target, 1) == 1
    assert len(events(engine, 'damage_redirected')) == 2


def test_overkill_does_not_inflate_transfer_and_brace_keeps_one_hp(linked_battle):
    engine, brace, target, attacker = linked_battle('repair')
    target.hp = 20
    brace.hp = 8
    assert hit(engine, 'b', attacker, 'a', target, 200) == 13
    assert (target.hp, brace.hp) == (7, 1)
    ended, = events(engine, 'bond_ended')
    assert ended.data['reason'] == 'source_hp_limit'
    assert events(engine, 'damage_redirected')[0].data['damage'] == 7


@pytest.mark.parametrize('kind', ['secondary', 'dot', 'echo', 'followup'])
def test_delayed_and_secondary_damage_do_not_transfer(linked_battle, kind):
    engine, brace, target, attacker = linked_battle('repair')
    assert hit(engine, 'b', attacker, 'a', target, 20, damage_kind=kind) == 20
    assert brace.hp == 310 and not events(engine, 'damage_redirected')


def test_friendly_damage_shield_absorption_and_reflection_do_not_chain(linked_battle):
    engine, brace, reflector, attacker = linked_battle('reflector')
    assert hit(engine, 'a', brace, 'a', reflector, 10, reflect=False) == 10
    shield(engine, 'a', reflector, reflector, 10)
    # Isolate shield absorption from the following reflection.
    assert hit(engine, 'b', attacker, 'a', reflector, 10, reflect=False) == 0
    assert not events(engine, 'damage_redirected')
    assert hit(engine, 'b', attacker, 'a', reflector, 100) == 65
    reflected, = [event for event in engine.state.events if event.type == 'damage_reflected']
    assert reflected.data['damage'] == int(65 * .30)
    assert len(events(engine, 'damage_redirected')) == 1


def test_heal_then_rehit_cannot_turn_redirected_damage_into_current(linked_battle):
    engine, brace, target, attacker = linked_battle('repair')
    hit(engine, 'b', attacker, 'a', target, 100)
    enemy = engine.state.players['b']
    defender = engine.state.players['a']
    assert (enemy.attack_current_total, defender.defense_current_total) == (65, 0)
    brace.hp = 310
    assert hit(engine, 'b', attacker, 'a', brace, 35) == 35
    assert (enemy.attack_current_total, defender.defense_current_total) == (65, 0)


def test_core_hit_records_both_parts_without_counting_any_hp_twice(linked_battle):
    engine, brace, target, _ = linked_battle('repair')
    assert strike(engine, 'b', 'a', target, 100) == 65
    assert brace.hp == 275
    assert engine.state.players['b'].core_contributions['direct_damage'] == 100


@pytest.mark.parametrize('endpoint,reason', [('brace', 'source_lost'), ('ally', 'target_lost')])
def test_destroying_either_endpoint_ends_the_bond_immediately(linked_battle, endpoint, reason):
    engine, brace, target, _ = linked_battle()
    victim = brace if endpoint == 'brace' else target
    engine.apply_damage('a', victim.instance_id, victim.hp)
    ended, = events(engine, 'bond_ended')
    assert ended.data['reason'] == reason
    assert impact_brace.bond_view(engine.state.players['a'], brace, engine.state.elapsed_ms) is None


@pytest.mark.parametrize('endpoint', ['brace', 'ally'])
def test_emp_ends_bond_before_a_hit_on_the_same_tick(linked_battle, endpoint):
    engine, brace, target, attacker = linked_battle('repair')
    victim = brace if endpoint == 'brace' else target
    victim.debuffs['emp_disabled'] = TimedModuleEffect('emp_disabled', 'EMP', engine.state.elapsed_ms + 300)
    assert hit(engine, 'b', attacker, 'a', target, 20) == 20
    ended, = events(engine, 'bond_ended')
    assert ended.data['reason'] == 'emp'
    assert brace.hp == 310


@pytest.mark.parametrize('with_emp', [False, True])
def test_live_weapon_and_emp_follow_bond_order(linked_battle, with_emp):
    engine, brace, armor, laser = linked_battle()
    if with_emp:
        place(engine, 'b', 'emp')
    engine.step()
    shot, = [event for event in engine.state.events if event.type == 'attack_performed'
             and event.data['attacker_module_id'] == laser.instance_id]
    assert shot.data['target_module_id'] == armor.instance_id
    if with_emp:
        ended, = events(engine, 'bond_ended')
        assert ended.data['reason'] == 'emp' and ended.at_ms == shot.at_ms
        assert brace.hp == 310 and not events(engine, 'damage_redirected')
    else:
        transfer, = events(engine, 'damage_redirected')
        assert transfer.at_ms == shot.at_ms and transfer.data['damage'] == 3
        assert (armor.hp, brace.hp) == (armor.definition.max_hp - 6, 307)


def test_bond_window_excludes_exact_expiry_and_next_pulse_keeps_placement_cadence(deploy_braces):
    engine = battle()
    target = place(engine, 'a', 'repair')
    brace, = deploy_braces(engine)
    advance(engine, 11_900)
    assert engine.state.elapsed_ms == 12_000
    attacker = place(engine, 'b', 'laser')
    assert hit(engine, 'b', attacker, 'a', target, 20) == 20
    ended, = events(engine, 'bond_ended')
    assert (ended.at_ms, ended.data['reason']) == (12_000, 'expired')
    assert brace.hp == 310
    # A paused pulse is skipped rather than fired as soon as EMP lifts.
    brace.debuffs['emp_disabled'] = TimedModuleEffect('emp_disabled', 'EMP', 18_200)
    engine.state.players['b'].modules.pop(attacker.instance_id)
    advance(engine, 15_100)
    assert [event.at_ms for event in events(engine, 'bond_started')] == [9000, 27_000]


def test_live_bond_snapshot_is_public_and_a_copy(deploy_braces):
    pvp = PvPSessionService(now_func=lambda: 0)
    session = pvp.create_session('impact-brace-snapshot')
    engine = session.engine
    for side in ('a', 'b'):
        pvp.join(session.session_id, side)
        engine.grant_module(side, side + '-core', 'core')
        engine.set_initial_active_module(side, side + '-core', 2, 1)
    pvp.start(session.session_id)
    target = place(engine, 'a', 'armor')
    brace, = deploy_braces(engine)
    advance(engine, impact_brace.CYCLE_MS)

    def snapshot_bond(viewer):
        modules = pvp.snapshot(session.session_id, viewer)['players']['a']['modules']
        return next(module for module in modules if module['instance_id'] == brace.instance_id).get('impact_brace_bond')

    expected = {'target_module_id': target.instance_id, 'ends_at_ms': 12_000,
                'duration_ms': 3000, 'remaining_hp': 60}
    assert snapshot_bond('a') == snapshot_bond('b') == expected
    snapshot_bond('a')['remaining_hp'] = 1
    assert snapshot_bond('a') == expected
    advance(engine, impact_brace.BOND_MS)
    assert snapshot_bond('b') is None


@pytest.mark.parametrize('choice,expected_duration,expected_hp', [
    (None, 3000, 310), ('power', 3300, 310), ('resilience', 3000, 335),
])
def test_talents_trade_late_protection_for_hp_without_raising_the_damage_cap(
    monkeypatch, deploy_braces, choice, expected_duration, expected_hp,
):
    definition = impact_brace.definition()
    monkeypatch.setitem(MODULE_SPECS, IDENTITY, {
        'category': definition.combat_class, 'rarity': definition.rarity,
        'cooldown_ms': definition.cooldown_ms, 'parameters': definition.runtime_parameters,
    })
    picks = {'1': choice} if choice else {}
    specials = {row['key']: row['value'] for row in module_stats(definition, 0, picks)['specials']}
    assert specials == {'brace_bond_ms': expected_duration / 1000,
                        'brace_transfer_percent': 35, 'brace_transfer_limit': 60}
    if choice:
        later = module_stats(definition, 14, {'0': 'power', '1': choice, '2': 'power', '3': 'power'})
        limits = {row['key']: row['value'] for row in later['specials']}
        assert (limits['brace_transfer_percent'], limits['brace_transfer_limit']) == (35, 60)

    engine = battle()
    engine.state.player_module_talents['a'] = {IDENTITY: picks}
    ally = place(engine, 'a', 'repair')
    brace, = deploy_braces(engine)
    assert brace.hp == expected_hp
    advance(engine, 12_000)
    laser = place(engine, 'b', 'laser')
    hit(engine, 'b', laser, 'a', ally, 180)
    assert brace.hp == expected_hp - (60 if choice == 'power' else 0)
    assert len(events(engine, 'damage_redirected')) == int(choice == 'power')
    if choice == 'power':
        assert events(engine, 'bond_ended')[0].data['reason'] == 'transfer_limit'
    engine.apply_damage('a', brace.instance_id, 315)
    assert brace.hp == (20 if choice == 'resilience' else 0)
