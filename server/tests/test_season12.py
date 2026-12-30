import asyncio
from datetime import timedelta
from uuid import uuid4

import pytest

from app import competition_control, countershot_trial_event as trial, deck_relay_event as relay, free_economy_rewards
from app import liveops_calendar as calendar, pve_expedition as expedition, version, weekly_event_calendar as weekly
from app.arena_canon import unlocked_module_ids
from app.first_season_profile import PROFILE
from app.game import countershot_cannon as cannon
from app.game.battle_actions_v2 import hit
from app.game.models import BattleCommand, BattleStatus, TimedModuleEffect
from app.game.pvp_runner import PvPTickRunner
from app.game.pvp_session import PvPSessionService
from app.game.pvp_websocket import PvPWebSocketAdapter
from app.game.season12_events import CountershotTrial, DeckRelayBattle, DEFENSE, RELAY_DECKS, SEASON_ID
from app.player_profile import PlayerProfile


START = calendar.utc('2027-12-27T00:00:00Z')
END = START + 4 * weekly.WEEK
SECOND = timedelta(seconds=1)


def make_battle(event, owner, **options):
    cls = CountershotTrial if event is trial else DeckRelayBattle
    return cls(battle_id=f'{event.SESSION_PREFIX}{SEASON_ID}_{uuid4()}', player_id=owner,
               season_id=SEASON_ID, **options)


def play(engine, deck):
    cards = iter(deck)
    next_card = next(cards, None)
    while engine.state.status == BattleStatus.RUNNING and engine.state.tick < 1_100:
        if next_card and engine.state.players[engine.player_id].circuit_credits >= engine._module_definition(next_card).current_cost:
            engine.enqueue_command(BattleCommand(engine.player_id, 'deploy_module', {'definition_id': next_card}))
            next_card = next(cards, None)
        engine.step()
    assert engine.state.status == BattleStatus.FINISHED
    return engine.state


def test_trial_earns_a_countershot_and_only_one_reward():
    player = PlayerProfile('trial-owner', 'Trial')
    writes = []
    save = lambda: writes.append(player.circuit_credits)
    first = make_battle(trial, player.player_id)
    state = play(first, [cannon.IDENTITY])
    shot, = [event for event in state.events if event.type == 'attack_performed'
             and event.data['signature'] == cannon.SIGNATURE]
    assert shot.data['raw_damage'] == 58
    assert shot.data['attacker_player_id'] == player.player_id
    receipt = trial.settle(player, state, save)
    assert receipt['contents'] == {'circuit_credits': 50, 'flux_shards': 4}
    assert trial.settle(player, state, save) == receipt
    second = make_battle(trial, player.player_id)
    assert trial.settle(player, play(second, [cannon.IDENTITY]), save) is None
    assert len(writes) == 1


def test_countershot_counts_only_unabsorbed_direct_hits_and_loses_charge_to_emp():
    battle = make_battle(trial, 'pilot')
    gun = battle.deploy_scripted_module('pilot', cannon.IDENTITY)
    source = battle.state.players[DEFENSE].modules['defender-0']
    gun.persistent_effects['v2_shield_test'] = TimedModuleEffect('shield', 'Shield', 10_000, {'shield_hp': 15})
    assert hit(battle, DEFENSE, source, 'pilot', gun, 10) == 0
    assert not cannon.status(gun, 0)
    hit(battle, DEFENSE, source, 'pilot', gun, 8, damage_kind='dot')
    hit(battle, DEFENSE, source, 'pilot', gun, 8, secondary=True)
    assert not cannon.status(gun, 0)
    hit(battle, DEFENSE, source, 'pilot', gun, 8)
    assert cannon.status(gun, 0)['hits'] == 1
    battle.state.elapsed_ms = 4_000
    assert not cannon.status(gun, 4_000)
    for _ in range(3):
        hit(battle, DEFENSE, source, 'pilot', gun, 8)
    assert cannon.is_ready(gun, 7_999) and not cannon.is_ready(gun, 8_000)
    battle.add_debuff('pilot', gun.instance_id, 'emp_disabled', 'EMP', 1_000)
    cannon.clear_expired(gun, 4_000)
    gun.debuffs.clear()
    assert not cannon.status(gun, 4_001)
    cannon.consume(gun, 4_100)
    assert cannon.record_hit(gun, 11_099) is None
    assert cannon.record_hit(gun, 11_100)['hits'] == 1


def test_relay_continues_after_close_and_never_combines_separate_runs():
    player = PlayerProfile('relay-owner', 'Relay')
    owner = player.player_id
    writes = []
    save = lambda: writes.append(player.circuit_credits)
    before = player.circuit_credits, player.flux_shards, player.universal_module_shards

    def first_leg(deck, at):
        first = make_battle(relay, owner, stage=1, deck_id=deck)
        assert relay.settle(player, play(first, RELAY_DECKS[deck]), at, save) is None
        return first

    def second_leg(first, deck, at):
        second = make_battle(relay, owner, stage=2, deck_id=deck, first_won=first.view()['won'],
                             first_battle_id=first.state.battle_id)
        cards = tuple(reversed(RELAY_DECKS[deck]))
        return second, relay.settle(player, play(second, cards), at, save)

    win = first_leg('raid', END - timedelta(minutes=8))
    assert win.view()['won'] is True and before[0] == player.circuit_credits
    loss, raid_receipt = second_leg(win, 'balanced', END - timedelta(minutes=7))
    assert loss.view()['won'] is False and raid_receipt['earned'] == ['raid']
    failure = first_leg('cover', END - timedelta(minutes=6))
    assert failure.view()['won'] is False
    success, receipt = second_leg(failure, 'raid', END - timedelta(minutes=5))
    assert success.view()['won'] is True and receipt['earned'] == []

    win = first_leg('raid', END - SECOND)
    assert relay.continuation(player, END)['deck_id'] == 'raid'
    assert relay.continuation(player, END + relay.RESUME_WINDOW) is None
    success, receipt = second_leg(win, 'cover', END + SECOND)
    assert success.state.finished_at_ms == 55_000
    assert receipt['earned'] == ['double']
    assert relay.settle(player, success.state, END + SECOND, save) == receipt
    assert (player.circuit_credits, player.flux_shards, player.universal_module_shards) == (
        before[0] + 85, before[1] + 4, before[2] + 12)
    assert all(reward['claimed'] for reward in relay.reward_status(player).values())
    assert len(writes) == 6


@pytest.mark.parametrize('hp,won', [(224, False), (225, True)])
def test_relay_defense_uses_the_inclusive_half_hp_threshold(hp, won):
    battle = make_battle(relay, 'pilot', stage=2, deck_id='cover')
    battle.state.players['pilot'].modules['starting-core'].hp = hp
    battle.state.elapsed_ms = 54_900
    battle._evaluate_battle_end()
    assert battle.state.finished_at_ms == 55_000
    assert battle.view()['won'] is won


def test_relay_disconnect_pauses_the_same_board_for_ten_minutes():
    clock = [100.0]
    service = PvPSessionService(now_func=lambda: clock[0])
    runner = PvPTickRunner(service, PvPWebSocketAdapter(service))
    battle = make_battle(relay, 'pilot', stage=2, deck_id='cover')
    identity = battle.state.battle_id
    session = service.create_session(identity, match_type=relay.MATCH_TYPE)
    session.engine = battle
    session.polling_only = True
    session.idle_pause_seconds = 3
    session.disconnected_ttl_seconds = relay.RESUME_WINDOW.total_seconds()
    for player in ('pilot', DEFENSE):
        service.join(identity, player)

    async def exercise():
        assert await runner.run_single_tick(identity)
        assert battle.state.tick == 1
        clock[0] += 599
        assert await runner.run_single_tick(identity)
        assert battle.state.tick == 1
        assert not service.cleanup_expired_sessions()
        assert service.snapshot(identity, 'pilot')['tick'] == 1
        assert await runner.run_single_tick(identity)
        assert battle.state.tick == 2
        clock[0] += 600
        assert not await runner.run_single_tick(identity)
        assert identity not in service.active_session_ids()

    asyncio.run(exercise())


def test_candidate_calendar_activates_exactly_one_weekly_event_and_gates_free_unlock(monkeypatch):
    if SEASON_ID not in calendar.load_calendar().periods:
        pytest.skip('Requires a staged 2.15.0 candidate')
    monkeypatch.setattr(competition_control, '_s1_closeout_verified', True)
    monkeypatch.setattr(competition_control, '_followup_closeouts', set())
    monkeypatch.setenv('GRIDSHARD_FREE_ECONOMY_FROM', free_economy_rewards.POLICY['earliest_effective_at'])
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', PROFILE['starts_at'])
    for period in calendar.load_calendar().periods.values():
        if period['season_number'] < 11:
            competition_control.confirm_followup_closeout(period['id'])
    assert not competition_control.launch_status(START)['active']
    competition_control.confirm_followup_closeout('gridshard_2027_11_22')
    rest = competition_control.launch_status(START - weekly.WEEK)
    assert not rest['active'] and calendar.utc(rest['starts_at']) == START
    with monkeypatch.context() as outdated:
        outdated.setattr(version, 'VERSION', '2.14.0')
        assert not competition_control.launch_status(START)['active']
    assert cannon.IDENTITY not in unlocked_module_ids(3150, moment=START - SECOND)
    assert cannon.IDENTITY not in unlocked_module_ids(3149, moment=START)
    assert cannon.IDENTITY in unlocked_module_ids(3150, moment=START)
    assert cannon.IDENTITY in unlocked_module_ids(3150, moment=END)
    kinds = ('countershot_trial', 'mirror_circuit', 'pve_expedition', 'deck_relay')
    for index, kind in enumerate(kinds):
        opens, closes = START + index * weekly.WEEK, START + (index + 1) * weekly.WEEK
        assert weekly.current_period(kind, opens - SECOND) is None
        assert weekly.current_period(kind, opens)['id'] == SEASON_ID
        assert weekly.current_period(kind, closes - SECOND)['id'] == SEASON_ID
        assert weekly.current_period(kind, closes) is None
        for at in (opens, closes - SECOND):
            active = [event for event in {*weekly.EVENT_IDS.values(), weekly.TEAM_SUPPLY}
                      if weekly.active_activity_period(event, at)]
            assert active == [weekly.EVENT_IDS[kind]]
    assert not competition_control.launch_status(END)['active']
    for route, contents in (
        ('repair', {'circuit_credits': 45}),
        ('reinforcement', {'module_definition_id': 'laser', 'module_shards': 12}),
    ):
        player = PlayerProfile('expedition-' + route, 'Expedition', preferred_battle_pool_ids=('laser',))
        run = expedition.start(player, now=START + 2 * weekly.WEEK, persist=lambda: None, scheduled=True)['run']
        assert run['revision'] == expedition.S12_ROUTE_REVISION
        assert expedition._route_contents(player, route, run['revision']) == contents
