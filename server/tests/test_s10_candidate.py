from datetime import timedelta
from uuid import uuid4

import pytest

from app import brace_trial_event, competition_control as control, free_economy_rewards
from app import liveops_calendar as calendar, pve_expedition, signal_line_event, team_shared_goal
from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, MODULES, unlocked_module_ids
from app.first_season_profile import PROFILE
from app.game.impact_brace import IDENTITY
from app.game.models import BattleState, BattleStatus
from app.game.pvp_session import PvPSessionService
from app.game.signal_line import SEASON_ID
from app.meta_progression import MetaProgressionService
from app.player_profile import PlayerProfile, PlayerProfileService
from app.season_module_releases import FREE_ACQUISITION
from app.team_service import JsonTeamRepository, TeamService
from test_pve_expedition import finish


START = calendar.utc('2027-10-18T00:00:00Z')
END = calendar.utc('2027-11-15T00:00:00Z')
PREVIOUS = 'gridshard_2027_09_13'
REST = START - timedelta(days=7)
SECOND = timedelta(seconds=1)
pytestmark = pytest.mark.skipif(SEASON_ID not in calendar.load_calendar().periods,
                               reason='Run against the staged Season 10 candidate')


@pytest.fixture
def clock(monkeypatch):
    current = [START]
    original_utc = control.utc
    monkeypatch.setattr(control, 'utc', lambda at=None: original_utc(current[0] if at is None else at))
    monkeypatch.setattr(control, '_s1_closeout_verified', True)
    monkeypatch.setattr(control, '_followup_closeouts', set())
    monkeypatch.setenv('GRIDSHARD_FREE_ECONOMY_FROM', free_economy_rewards.POLICY['earliest_effective_at'])
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', PROFILE['starts_at'])
    return current


def test_calendar_requires_previous_close_and_opens_exactly_one_of_four_events(clock):
    assert not control.launch_status(START)['active']
    assert IDENTITY not in unlocked_module_ids(2650, moment=START)
    control.confirm_followup_closeout(PREVIOUS)
    events = (
        (START, START + timedelta(days=7), lambda at: pve_expedition.available(at, scheduled=True)),
        (START + timedelta(days=7), START + timedelta(days=14), brace_trial_event.open_period),
        (START + timedelta(days=18), START + timedelta(days=21), team_shared_goal.active_period),
        (START + timedelta(days=21), END, signal_line_event.open_period),
    )
    for opens, closes, _ in events:
        for time in (opens - SECOND, opens, closes - SECOND, closes):
            clock[0] = time
            active = [entry for begin, end, entry in events if begin <= time < end]
            assert [entry for _, _, entry in events if entry(time)] == active
    assert calendar.utc(control.launch_status(REST)['starts_at']) == START
    assert calendar.utc(control.launch_status(END)['starts_at']) == END + timedelta(days=7)
    assert control.launch_status(START)['active']
    assert not control.launch_status(END)['active']
    assert ARENA_MINIMUM_RATING_BY_INDEX[8] == 2650 and MODULES[IDENTITY]['unlock_arena'] == 8
    assert IDENTITY not in unlocked_module_ids(2649, moment=START)
    assert IDENTITY in unlocked_module_ids(2650, moment=START)


def test_protection_route_loans_brace_and_freezes_one_final_choice_after_close(clock):
    control.confirm_followup_closeout(PREVIOUS)
    profile = PlayerProfile(player_id='protection-pilot', display_name='Brace Pilot')
    service = PvPSessionService()
    writes = []
    persist = lambda: writes.append(True)
    period = pve_expedition.route_reward_period(START, scheduled=True)
    assert len(pve_expedition.view(profile, upcoming_period=period)['nodes']) == 3
    state = pve_expedition.start(profile, now=START, persist=persist, scheduled=True)
    assert state['run']['revision'] == pve_expedition.PROTECTION_REVISION
    run_id = state['run']['id']
    assert len(state['nodes']) == 3
    for index, encounter in enumerate(pve_expedition.PROTECTION_ENCOUNTERS):
        if index == 1:
            assert pve_expedition.view(profile)['route_choices'] == ['protection']
            pve_expedition.choose_route(profile, run_id, 'protection', persist=persist)
        session = pve_expedition.open_battle(profile, run_id, encounter.id, service, persist=persist)
        deck = session.engine.state.players[profile.player_id].battle_pool.module_definition_ids
        assert (IDENTITY in deck) == bool(index)
        result = pve_expedition.settle(profile, finish(session, next(iter(session.ai_player_ids))),
                                       persist=persist, completed_at=START + timedelta(days=8))
        assert result['won']
    completed = pve_expedition.view(profile)
    assert completed['main_completed'] and completed['next_node'] is None
    reward, = completed['rewards']
    assert reward['node_id'] == pve_expedition.PROTECTION_REWARD_ID
    assert reward['options'][0]['contents'] == {'circuit_credits': 45}
    assert reward['options'][1]['contents'] == {'module_definition_id': 'laser', 'module_shards': 12}
    assert IDENTITY not in unlocked_module_ids(0, moment=START)
    before = profile.circuit_credits
    closed = START + timedelta(days=8)
    receipt = pve_expedition.claim_reward(profile, reward['node_id'], 'credits', now=closed, persist=persist)
    assert pve_expedition.claim_reward(profile, reward['node_id'], 'credits', now=closed, persist=persist) == receipt
    with pytest.raises(pve_expedition.ExpeditionError, match='başka bir seçim'):
        pve_expedition.claim_reward(profile, reward['node_id'], 'laser', now=closed, persist=persist)
    assert profile.circuit_credits == before + 45


def test_darbe_payandasi_is_permanent_and_free_at_2650_peak_trophies(clock):
    control.confirm_followup_closeout(PREVIOUS)
    profiles = PlayerProfileService(now_func=lambda: clock[0])
    collection = MetaProgressionService(now_func=lambda: clock[0])
    profile = profiles.get_or_create('brace-acquisition')
    profile.highest_rating = 2649

    def card():
        return next(item for item in collection.view(profile)['module_collection'] if item['definition_id'] == IDENTITY)

    assert not card()['unlocked']
    profile.highest_rating = 2650
    before = profile.circuit_credits, profile.flux_shards, profile.module_shards.copy()
    acquired = card()
    assert acquired['unlocked'] and acquired['unlock_arena'] == 8 and acquired['stats']['max_hp'] == 310
    assert acquired['acquisition'] == {**FREE_ACQUISITION, 'peak_trophies': 2650}
    assert before == (profile.circuit_credits, profile.flux_shards, profile.module_shards)
    assert card()['unlocked']
    clock[0] = END + SECOND
    assert card()['unlocked']


def test_packaged_team_supply_late_eighth_contribution_pays_each_eligible_member(clock, tmp_path):
    control.confirm_followup_closeout(PREVIOUS)
    opens = START + timedelta(days=18)
    closes = START + timedelta(days=21)
    clock[0] = opens
    service = TeamService(JsonTeamRepository(tmp_path / 'teams.json'))
    owner, members = 'signal-owner', ('signal-ally', 'signal-third')
    team_id = service.create_team(owner, 'Linked Steel', 'create-team')['team_id']
    for member in members:
        service.join_team(member, team_id, 'join-' + member)
        service.review_application(team_id=team_id, owner_id=owner, applicant_id=member,
                                   accept=True, request_id='admit-' + member)
    fighters = (owner, owner, owner, owner, members[0], members[0], members[0], members[1], members[1])
    for index, member in enumerate(fighters):
        state = BattleState(battle_id=str(uuid4()), match_type='arena_ai', season_id=SEASON_ID,
                            account_player_ids=(member,))
        team_shared_goal.admit(service, state, member, opens, dedicated=True)
        assert state.team_supply_period == SEASON_ID
        state.status = BattleStatus.FINISHED
        state.finish_reason = 'core_destroyed'
        assert team_shared_goal.record(service, state, closes) == (index != 3)
        assert not team_shared_goal.record(service, state, closes)
    for member in (owner, *members):
        profile = PlayerProfile(player_id=member, display_name='Team Pilot')
        before = profile.circuit_credits, profile.flux_shards
        receipt = team_shared_goal.claim(service, profile, SEASON_ID, closes, lambda: None)
        assert receipt['rewards'] == {'circuit_credits': 30, 'flux_shards': 2}
        assert team_shared_goal.claim(service, profile, SEASON_ID, closes, lambda: None) == receipt
        assert (profile.circuit_credits, profile.flux_shards) == (before[0] + 30, before[1] + 2)
