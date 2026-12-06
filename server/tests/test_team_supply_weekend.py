from datetime import timedelta

import pytest

from app import team_shared_goal as goals, weekly_event_calendar as calendar
from app.game.models import BattleState, BattleStatus, PlayerBattleState
from app.liveops_calendar import utc
from app.player_profile import PlayerProfile
from app.postgres_battle_results import restore_terminal, terminal_projection
from app.team_service import InMemoryTeamRepository, TeamService


PERIOD = 'gridshard_2027_07_05'
OPEN = utc('2027-07-23T00:00:00Z')
CLOSE = utc('2027-07-26T00:00:00Z')


@pytest.fixture
def weekend(monkeypatch):
    season = {'id': PERIOD, 'season_number': 7, 'status': 'published',
              'starts_at': '2027-07-05T00:00:00Z', 'ends_at': '2027-08-02T00:00:00Z'}
    monkeypatch.setattr(calendar, 'activity_periods', lambda: [season])
    monkeypatch.setattr(calendar, '_period_content_released', lambda period, now: True)
    return season


def test_weekend_has_a_planned_card_and_exact_admission_boundaries(weekend, monkeypatch):
    window = calendar.activity_window('team-supply', OPEN - timedelta(seconds=1), [weekend], active=False)
    assert window['planned'] and utc(window['starts_at']) == OPEN and utc(window['ends_at']) == CLOSE
    assert goals.active_period(OPEN) is None
    monkeypatch.setitem(calendar.SLOTS, (7, 3), ('team-supply', 'ready'))
    assert goals.active_period(OPEN - timedelta(seconds=1)) is None
    assert goals.weekend_period(OPEN) == PERIOD
    assert goals.weekend_period(CLOSE - timedelta(seconds=1)) == PERIOD
    assert goals.active_period(CLOSE) is None


def _join(service, team, owner, player):
    service.join_team(player, team, f'apply-{team}-{player}')
    service.review_application(team_id=team, owner_id=owner, applicant_id=player, accept=True,
                               request_id=f'approve-{team}-{player}')


def _match(service, player, identity, *, now=OPEN, dedicated=True, reason='core_destroyed'):
    state = BattleState(battle_id=identity, match_type='arena_ai', season_id=PERIOD,
                        account_player_ids=(player,), players={player: PlayerBattleState(player), 'bot': PlayerBattleState('bot')})
    goals.admit(service, state, player, now, dedicated=dedicated)
    state.status = BattleStatus.FINISHED
    state.finish_reason = reason
    state.winner_player_id = 'bot'
    state.loser_player_id = player
    return state


def test_three_members_finish_an_admitted_loss_after_close_and_each_claim_once(weekend, monkeypatch):
    monkeypatch.setitem(calendar.SLOTS, (7, 3), ('team-supply', 'ready'))
    service = TeamService(InMemoryTeamRepository())
    team = service.create_team('owner', 'Hafta Sonu İkmali', 'weekend-team')['team_id']
    for player in ('second', 'third'):
        _join(service, team, 'owner', player)
    profiles = {name: PlayerProfile(name, name) for name in ('owner', 'second', 'third')}
    assert not goals.record(service, _match(service, 'owner', 'ordinary', dedicated=False), OPEN)
    assert not goals.record(service, _match(service, 'owner', 'too-late', now=CLOSE), CLOSE)
    assert not goals.record(service, _match(service, 'owner', 'quit', reason='forfeit'), OPEN)
    for player, count in (('owner', 3), ('second', 3), ('third', 1)):
        for index in range(count):
            state = _match(service, player, f'{player}-{index}')
            assert goals.record(service, state, OPEN)
            assert not goals.record(service, state, OPEN)
    assert not goals.record(service, _match(service, 'owner', 'fourth'), OPEN)
    current = goals.view(service, profiles['third'], OPEN)['current']
    assert (current['total'], current['target'], current['personal'], current['personal_required'], current['personal_cap']) == (7, 8, 1, 2, 3)
    last = _match(service, 'third', 'third-last', now=CLOSE - timedelta(seconds=1))
    recovered = restore_terminal(terminal_projection(last))
    assert goals.record(service, recovered, CLOSE + timedelta(seconds=1))
    assert not goals.record(service, recovered, CLOSE + timedelta(seconds=2))

    claim_at = CLOSE + timedelta(seconds=2)
    for profile in profiles.values():
        after_close = goals.view(service, profile, claim_at)
        assert after_close['current'] is None
        assert after_close['pending'] == [PERIOD]
        assert after_close['pending_rewards'][PERIOD] == {'circuit_credits': 30, 'flux_shards': 2}
        before = profile.circuit_credits, profile.flux_shards
        receipt = goals.claim(service, profile, PERIOD, claim_at, lambda: None)
        assert goals.claim(service, profile, PERIOD, claim_at, lambda: pytest.fail('duplicate payout')) == receipt
        assert (profile.circuit_credits, profile.flux_shards) == (before[0] + 30, before[1] + 2)


def test_team_change_preserves_the_original_contribution_and_frozen_eligibility(weekend, monkeypatch):
    monkeypatch.setitem(calendar.SLOTS, (7, 3), ('team-supply', 'ready'))
    service = TeamService(InMemoryTeamRepository())
    first = service.create_team('owner', 'İlk Devre', 'first-team')['team_id']
    other = service.create_team('other', 'İkinci Devre', 'other-team')['team_id']
    for player in ('helper', 'eligible', 'leaving'):
        _join(service, first, 'owner', player)
    for player, count in (('owner', 2), ('helper', 2), ('eligible', 2), ('leaving', 1)):
        for index in range(count):
            assert goals.record(service, _match(service, player, f'{player}-{index}'), OPEN)

    started_before_leaving = _match(service, 'leaving', 'former-team-match')
    service.leave_team(team_id=first, player_id='leaving', request_id='leave-before-target')
    _join(service, other, 'other', 'leaving')
    assert not goals.record(service, started_before_leaving, OPEN)
    assert not goals.record(service, _match(service, 'leaving', 'new-team-match'), OPEN)
    assert goals.record(service, _match(service, 'owner', 'last-match'), OPEN)
    service.leave_team(team_id=first, player_id='eligible', request_id='leave-after-target')
    assert goals.view(service, PlayerProfile('eligible', 'Eligible'), CLOSE)['pending'] == [PERIOD]
    with pytest.raises(ValueError):
        goals.claim(service, PlayerProfile('leaving', 'Leaving'), PERIOD, CLOSE, lambda: None)
