from pathlib import Path
import sys
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'server'))

from app.game.board import CORE_POSITION
from app import gate_defense_event as event
from app.game.engine import TICK_MS
from app.game.models import BattleCommand, BattleStatus, ModuleStatus, Position
from app.game.pvp_session import PvPSessionService
from app.player_profile import PlayerProfile
from app.postgres_battle_results import restore_terminal, terminal_projection
from app.game.gate_defense import (
    BOOST_INTERVAL_MS,
    BREACH_DAMAGE,
    BREACH_LIMIT,
    CURRENT_INTERVAL_MS,
    DEFENSE,
    LANE,
    MAX_MERGE_LEVEL,
    PLAYER,
    WAVE_INTERVAL_MS,
    GateDefenseBattle,
    merge_level,
)


DECK = ('laser', 'pulse_cannon', 'railgun', 'missile_launcher', 'drone_bay', 'arc_cannon')
TEST_POOL = (*DECK, 'armor')


@pytest.fixture
def run():
    return GateDefenseBattle(TEST_POOL)


def defenders(run):
    return [unit for unit in run.defense.modules.values() if unit.status == ModuleStatus.ACTIVE]


def advance(run, milliseconds, *, choose_boosts=False):
    for _ in range(milliseconds // TICK_MS):
        if choose_boosts and run.offers:
            run.choose_boost(run.offers[0])
        run.step()


def test_real_deploy_and_attack_damage_a_moving_defense(run):
    target, = defenders(run)
    assert set(run.player.battle_pool.module_definition_ids) == set(DECK)
    assert target.position == Position(4, 2)
    run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
    advance(run, CURRENT_INTERVAL_MS)

    assert target.position == Position(4, 2)
    assert 0 < target.hp < target.definition.max_hp
    laser = next(unit for unit in run.player.modules.values() if unit.definition.id == 'laser')
    assert run.player.circuit_credits == run.circuit_credit_config.starting_credits - laser.definition.current_cost + 1
    assert any(battle_event.type == 'module_placed' and battle_event.data['player_id'] == PLAYER
               for battle_event in run.state.events)


def test_route_snakes_through_fourteen_cells_before_the_upper_left_gate(run):
    assert LANE == tuple(Position(x, y) for y, columns in (
        (2, range(4, -1, -1)), (1, range(5)), (0, range(4, -1, -1)),
    ) for x in columns)
    assert len(LANE[:-1]) == 14
    assert CORE_POSITION in LANE[:-1]
    assert LANE[-1] == Position(0, 0)
    core_hp = run.core.hp
    first, = defenders(run)
    for index, cell in enumerate(LANE[:-1]):
        assert run.state.elapsed_ms == index * 2_000
        assert first.position == cell
        occupied = set(LANE[:index + 1])
        assert {unit.position for unit in defenders(run)} == occupied
        assert run.defenders_spawned == index + 1
        assert run.core.hp == core_hp
        advance(run, WAVE_INTERVAL_MS - TICK_MS, choose_boosts=True)
        assert {unit.position for unit in defenders(run)} == occupied
        assert run.defenders_spawned == index + 1
        advance(run, TICK_MS, choose_boosts=True)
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


@pytest.mark.parametrize('definition_id, cost', [('laser', 3), ('railgun', 4)])
def test_merge_keeps_the_first_cell_upgrades_attack_and_charges_once(run, definition_id, cost):
    first = deploy(run, definition_id)
    second = deploy(run, definition_id)
    original_hp, original_damage = first.definition.max_hp, first.definition.base_damage
    first.hp = second.hp = original_hp // 2
    hp_ratio = first.hp / original_hp
    second.cooldowns_ready_at_ms['attack'] = run.state.elapsed_ms + 3000
    current = run.player.circuit_credits
    first_position, second_position = first.position, second.position

    upgraded = run.merge_modules(first.instance_id, second.instance_id, expected_level=1)

    assert upgraded is first and merge_level(first) == 2
    assert upgraded.definition.id == definition_id
    assert first.position == first_position
    assert not any(unit.position == second_position for unit in run.player.modules.values())
    assert upgraded.definition.max_hp > original_hp
    assert upgraded.definition.base_damage > original_damage
    assert upgraded.hp == round(upgraded.definition.max_hp * hp_ratio)
    assert upgraded.cooldowns_ready_at_ms['attack'] == second.cooldowns_ready_at_ms['attack']
    assert run.player.circuit_credits == current - cost
    with pytest.raises(ValueError):
        run.merge_modules(first.instance_id, second.instance_id, expected_level=1)
    assert run.player.circuit_credits == current - cost


def test_higher_level_uses_the_same_module_cost_and_rejects_invalid_pairs(run):
    first, second, third, fourth = (deploy(run, 'railgun') for _ in range(4))
    other = deploy(run, 'pulse_cannon')
    level_two = run.merge_modules(first.instance_id, second.instance_id, expected_level=1)
    with pytest.raises(ValueError, match='türü ve seviyesi'):
        run.merge_modules(third.instance_id, other.instance_id, expected_level=1)
    with pytest.raises(ValueError, match='türü ve seviyesi'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=2)
    run.merge_modules(third.instance_id, fourth.instance_id, expected_level=1)

    run.player.circuit_credits = 3
    before = dict(run.player.modules)
    with pytest.raises(ValueError, match='güncel değil'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=1)
    with pytest.raises(ValueError, match='Yetersiz Akım'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=2)
    assert run.player.modules == before
    assert run.player.circuit_credits == 3
    run.player.circuit_credits = 4
    assert merge_level(run.merge_modules(level_two.instance_id, third.instance_id, expected_level=2)) == 3
    assert run.player.circuit_credits == 0


@pytest.mark.parametrize('definition_id, cost', [('laser', 3), ('railgun', 4)])
def test_shelf_merge_upgrades_in_place_once_and_requires_a_matching_card_and_current(run, definition_id, cost):
    target = deploy(run, definition_id)
    position = target.position
    target.hp //= 2
    hp_ratio = target.hp / target.definition.max_hp
    run.player.circuit_credits = cost - 1
    with pytest.raises(ValueError, match='türü ve seviyesi'):
        run.merge_from_shelf(target.instance_id, 'pulse_cannon', expected_level=1)
    with pytest.raises(ValueError, match='Yetersiz Akım'):
        run.merge_from_shelf(target.instance_id, definition_id, expected_level=1)
    assert merge_level(target) == 1
    run.player.circuit_credits = cost
    upgraded = run.merge_from_shelf(target.instance_id, definition_id, expected_level=1)
    assert upgraded is target and merge_level(target) == 2
    assert target.position == position
    assert target.hp == round(target.definition.max_hp * hp_ratio)
    assert run.player.circuit_credits == 0
    with pytest.raises(ValueError):
        run.merge_from_shelf(target.instance_id, definition_id, expected_level=2)


def test_real_battle_with_deployed_modules_reaches_the_first_timed_boost(run):
    for tick in range(900):
        if tick % (1_000 // TICK_MS) == 0 and run.player.circuit_credits >= 3:
            run.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
        run.step()
        if run.offers:
            break
    assert run.kills >= 3
    assert run.state.elapsed_ms == BOOST_INTERVAL_MS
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
    for breaches in range(1, BREACH_LIMIT + 1):
        reaches_gate_at = WAVE_INTERVAL_MS * (len(LANE) + breaches - 2)
        advance(run, reaches_gate_at - run.state.elapsed_ms, choose_boosts=True)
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


def test_five_kills_raise_survivors_and_next_defender_to_the_same_level(run):
    advance(run, 4 * WAVE_INTERVAL_MS)
    for target in defenders(run)[:4]:
        run.apply_damage(DEFENSE, target.instance_id, target.hp, source_player_id=PLAYER)
    advance(run, WAVE_INTERVAL_MS)
    fifth, damaged = defenders(run)
    run.apply_damage(DEFENSE, fifth.instance_id, fifth.hp, source_player_id=PLAYER)
    survivors = [damaged]
    start_hp = damaged.definition.max_hp
    run.apply_damage(DEFENSE, damaged.instance_id, start_hp // 2, source_player_id=PLAYER)
    run.step()

    assert run.kills == 5 and run.level == 2
    assert defenders(run) == survivors
    assert all(merge_level(target) == 2 and target.definition.max_hp > start_hp for target in survivors)
    assert damaged.hp == round(damaged.definition.max_hp / 2)
    assert run.offers == ()
    with pytest.raises(ValueError, match='güçlendirme'):
        run.choose_boost('extra_current')
    advance(run, WAVE_INTERVAL_MS - TICK_MS)
    assert run.defenders_spawned == 7
    survivor, new = defenders(run)
    assert merge_level(survivor) == merge_level(new) == 2
    assert new.position == LANE[0]


def test_boosts_pause_at_twenty_second_intervals_even_after_simultaneous_kills(run):
    advance(run, 2 * WAVE_INTERVAL_MS)
    for target in defenders(run)[:2]:
        run.apply_damage(DEFENSE, target.instance_id, target.hp, source_player_id=PLAYER)
    run.step()
    assert run.kills == 2 and run.level == 1
    assert run.boost_level is None
    target, = defenders(run)
    assert merge_level(target) == 1
    run.next_wave_at_ms = 3 * BOOST_INTERVAL_MS
    advance(run, BOOST_INTERVAL_MS - run.state.elapsed_ms - TICK_MS)
    assert not run.offers
    run.step()
    assert run.boost_level == 1
    advance(run, 2_000)
    assert run.state.elapsed_ms == BOOST_INTERVAL_MS
    run.choose_boost('extra_current')
    assert not run.offers
    advance(run, BOOST_INTERVAL_MS)
    assert run.state.elapsed_ms == 2 * BOOST_INTERVAL_MS
    assert run.boost_level == 2
    hp = target.hp
    run.choose_boost('weaken_line')
    assert 0 < target.hp < hp
    assert not run.offers


def test_defense_level_does_not_raise_deployed_or_shelf_attack_modules(run):
    first = deploy(run, 'railgun')
    for _ in range(10):
        target = defenders(run)[-1]
        run.apply_damage(DEFENSE, target.instance_id, target.hp, source_player_id=PLAYER, ignore_shields=True)
        advance(run, WAVE_INTERVAL_MS, choose_boosts=True)
    assert run.level >= 3 and merge_level(defenders(run)[-1]) == run.level
    assert merge_level(first) == 1
    second = deploy(run, 'railgun')
    assert merge_level(second) == 1
    run.merge_from_shelf(second.instance_id, 'railgun', expected_level=1)
    assert merge_level(first) == 1 and merge_level(second) == 2
    with pytest.raises(ValueError, match='türü ve seviyesi'):
        run.merge_from_shelf(second.instance_id, 'railgun', expected_level=2)


def test_merge_cap_does_not_change_cost(run):
    first, second, third, fourth = (deploy(run, 'laser') for _ in range(4))
    source_level = MAX_MERGE_LEVEL - 1
    for module in (first, second, third, fourth):
        run._set_attack_level(module, source_level)
    run.player.circuit_credits = 6
    run.merge_modules(first.instance_id, second.instance_id, expected_level=source_level)
    assert merge_level(first) == MAX_MERGE_LEVEL and run.player.circuit_credits == 3
    run.merge_modules(third.instance_id, fourth.instance_id, expected_level=source_level)
    with pytest.raises(ValueError, match='seviye sınırında'):
        run.merge_modules(first.instance_id, third.instance_id, expected_level=MAX_MERGE_LEVEL)


def test_each_match_deals_a_new_attack_deck_and_mixes_defender_types():
    attacks = (*DECK, 'burst_cannon', 'plasma_mortar')
    armor_types = ('armor', 'shield', 'barrier')
    pool = (*attacks, *armor_types, 'emp')
    first = GateDefenseBattle(pool, battle_id='gate-defense-alpha')
    other = GateDefenseBattle(pool, battle_id='gate-defense-beta')
    deck = set(first.player.battle_pool.module_definition_ids)
    assert len(deck) == 6 and deck <= set(attacks)
    assert deck != set(other.player.battle_pool.module_definition_ids)

    arrivals = []
    for _ in range(10):
        target = defenders(first)[-1]
        assert target.position == LANE[0] and merge_level(target) == 1
        arrivals.append(target.definition.id)
        advance(first, WAVE_INTERVAL_MS)
    assert 1 < len(set(arrivals)) and set(arrivals) <= set(armor_types)


@pytest.mark.parametrize('pool', [
    (*DECK[:-1], 'armor'),
    (*DECK[:-1], DECK[0], 'armor'),
    DECK,
    (*DECK[:-1], 'armor', 'emp'),
])
def test_gate_requires_six_distinct_attack_modules_and_at_least_one_defender(pool):
    with pytest.raises(ValueError, match='Altı farklı saldırı modülü'):
        GateDefenseBattle(pool)


def test_gate_reward_uses_the_admitted_period_and_cannot_pay_again():
    profile = PlayerProfile(player_id=PLAYER, display_name='Pilot')
    starting_balance = profile.circuit_credits, profile.flux_shards
    period = 'gridshard_2027_05_24'

    def finish(kills, reason):
        battle_id = f'{event.SESSION_PREFIX}{period}_{uuid4()}'
        battle = GateDefenseBattle(TEST_POOL, battle_id=battle_id, season_id=period)
        battle.kills = kills
        battle._finish_battle(DEFENSE, PLAYER, False, reason)
        return restore_terminal(terminal_projection(battle.state))

    def fail():
        raise OSError('write interrupted')

    assert event.settle(profile, finish(15, 'player_forfeit'), fail) is None
    assert event.settle(profile, finish(9, 'gate_breach_limit'), lambda: None) is None
    assert event.view(profile, period)['best']['kills'] == 9
    eligible = finish(10, 'gate_breach_limit')
    with pytest.raises(OSError, match='interrupted'):
        event.settle(profile, eligible, fail)
    assert (profile.circuit_credits, profile.flux_shards) == starting_balance
    assert event.reward_for_battle(profile, eligible.battle_id) is None
    receipt = event.settle(profile, eligible, lambda: None)
    assert receipt['contents'] == {'circuit_credits': 60, 'flux_shards': 6}
    assert event.settle(profile, eligible, fail) == receipt
    assert event.settle(profile, finish(12, 'gate_breach_limit'), lambda: None) is None
    assert event.view(profile, None)['best']['kills'] == 12
    assert event.view(profile, period)['rewarded']
    assert (profile.circuit_credits, profile.flux_shards) == (starting_balance[0] + 60, starting_balance[1] + 6)


def test_survival_rewards_use_active_time_and_preserve_a_legacy_kill_receipt():
    profile = PlayerProfile(player_id=PLAYER, display_name='Pilot')
    credits, flux = profile.circuit_credits, profile.flux_shards
    period = 'gridshard_2027_05_24'

    def finish(milliseconds, reason='gate_breach_limit'):
        battle_id = f'{event.SESSION_PREFIX}{period}_{uuid4()}'
        run = GateDefenseBattle(TEST_POOL, battle_id=battle_id, season_id=period)
        run.kills = 12
        run.state.elapsed_ms = milliseconds
        run._finish_battle(DEFENSE, PLAYER, False, reason, at_tick_end=False)
        return restore_terminal(terminal_projection(run.state))

    old = finish(40_000)
    profile.daily_challenge_state[event.STATE_KEY] = {period: {
        'best': old.result_summary[PLAYER]['gate_defense'],
        'receipt': {'battle_id': old.battle_id, 'contents': dict(event.REWARD)},
    }}
    persist = lambda: None
    assert event.settle(profile, finish(100_000, 'player_forfeit'), persist) is None
    assert event.settle(profile, finish(60_000 - TICK_MS), persist) is None
    assert (profile.circuit_credits, profile.flux_shards) == (credits, flux)

    first = finish(60_000)
    reward = event.settle(profile, first, persist)
    assert reward['milestones'] == ['survival_60']
    assert reward['contents'] == {'circuit_credits': 45, 'flux_shards': 4}
    assert event.settle(profile, first, persist) == reward
    assert event.settle(profile, finish(90_000 - TICK_MS), persist) is None
    longer = finish(90_000)

    def fail():
        raise OSError('write interrupted')

    with pytest.raises(OSError, match='interrupted'):
        event.settle(profile, longer, fail)
    assert event.view(profile, period)['longest_ms'] == 90_000 - TICK_MS
    assert (profile.circuit_credits, profile.flux_shards) == (credits + 45, flux + 4)
    last = event.settle(profile, longer, persist)
    assert last['milestones'] == ['survival_90']
    assert last['contents'] == {'circuit_credits': 75, 'flux_shards': 6}
    assert event.settle(profile, finish(120_000), persist) is None
    assert event.reward_for_battle(profile, old.battle_id)['contents'] == event.REWARD
    assert event.view(profile, period)['longest_ms'] == 120_000
    assert all(row['rewarded'] for row in event.view(profile, period)['milestones'])
    assert (profile.circuit_credits, profile.flux_shards) == (credits + 120, flux + 10)


def test_a_paused_gate_run_expires_when_the_player_stops_polling(run):
    clock = [0.0]
    service = PvPSessionService(now_func=lambda: clock[0], disconnected_ttl_seconds=90)
    session = service.create_session(run.state.battle_id, match_type=run.state.match_type, ranked_eligible=False)
    session.polling_only = True
    session.engine = run
    service.join(session.session_id, PLAYER)
    service.join(session.session_id, DEFENSE)
    advance(run, BOOST_INTERVAL_MS)
    assert run.offers
    clock[0] = 89
    service.snapshot(session.session_id, PLAYER)
    assert service.cleanup_expired_sessions() == ()
    clock[0] = 179
    assert service.cleanup_expired_sessions() == (session.session_id,)
