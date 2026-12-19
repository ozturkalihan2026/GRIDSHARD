from datetime import timedelta
from uuid import uuid4

import pytest

from app import brace_trial_event as event
from app import weekly_event_calendar as calendar
from app.arena_canon import unlocked_module_ids
from app.game.brace_trial import DEFENSE, MATCH_TYPE, PLAYER_DECK, SEASON_ID, BraceTrialBattle
from app.game.models import BattleCommand, BattleStatus
from app.liveops_calendar import utc
from app.player_profile import PlayerProfile
from app.postgres_battle_results import restore_terminal, terminal_projection


OWNER = 'brace-trial-player'
PERIOD = dict(id=SEASON_ID, season_number=10, status='published',
              starts_at='2027-10-18T00:00:00Z', ends_at='2027-11-15T00:00:00Z')
OPENS = utc('2027-10-25T00:00:00Z')
CLOSES = utc('2027-11-01T00:00:00Z')


def run(*, use_brace=True, win=True):
    battle = BraceTrialBattle(battle_id=f'{event.SESSION_PREFIX}{SEASON_ID}_{uuid4()}',
                              player_id=OWNER, season_id=SEASON_ID)
    if use_brace:
        battle.enqueue_command(BattleCommand(OWNER, 'deploy_module', {'definition_id': 'impact_brace'}))
        while battle.state.elapsed_ms < 13_000:
            battle.step()
        assert battle.redirected_hp > 0

    if win:
        while battle.state.status == BattleStatus.RUNNING and battle.state.elapsed_ms < 95_000:
            if battle.state.elapsed_ms % 1000 == 0 and battle.circuit_credits(OWNER) >= 3:
                battle.enqueue_command(BattleCommand(OWNER, 'deploy_module', {'definition_id': 'laser'}))
            battle.step()
        assert battle.state.winner_player_id == OWNER
    else:
        while battle.state.status == BattleStatus.RUNNING and battle.state.elapsed_ms < 115_000:
            battle.step()
        assert battle.state.winner_player_id == DEFENSE

    assert battle.state.finish_reason == 'core_destroyed'
    return battle.state


def test_second_week_admission_checks_exact_utc_boundaries_and_release(monkeypatch):
    monkeypatch.setattr(calendar, 'activity_periods', lambda: [PERIOD])
    monkeypatch.setattr(calendar, '_period_content_released', lambda *_: True)
    before = timedelta(microseconds=1)
    assert event.open_period(OPENS - before) is None
    assert event.open_period(OPENS) == SEASON_ID
    assert event.open_period(CLOSES - before) == SEASON_ID
    assert event.open_period(CLOSES) is None
    monkeypatch.setattr(event, 'paused', lambda _: True)
    assert event.open_period(OPENS) is None
    monkeypatch.setattr(event, 'paused', lambda _: False)
    monkeypatch.setattr(calendar, '_period_content_released', lambda *_: False)
    assert event.open_period(OPENS) is None


@pytest.mark.parametrize('win', [True, False])
def test_real_transfer_in_a_completed_win_or_loss_pays_once_and_survives_replay(monkeypatch, win):
    profile = PlayerProfile(player_id=OWNER, display_name='Pilot')
    initial = profile.circuit_credits, profile.flux_shards
    assert PLAYER_DECK[0] == 'impact_brace'
    assert 'impact_brace' not in unlocked_module_ids(0, moment=OPENS)
    state = restore_terminal(terminal_projection(run(win=win)))
    assert state.result_summary[OWNER][MATCH_TYPE]['redirected_hp'] > 0
    saved = []
    monkeypatch.setattr(event, 'open_period', lambda _: None)
    receipt = event.settle(profile, state, lambda: saved.append('committed'))
    assert receipt['contents'] == {'circuit_credits':45, 'flux_shards':4}
    assert event.settle(profile, state, lambda: pytest.fail('duplicate write')) == receipt
    replay = run(win=win)
    assert event.settle(profile, replay, lambda: pytest.fail('duplicate reward')) is None
    assert (profile.circuit_credits, profile.flux_shards) == (initial[0] + 45, initial[1] + 4)
    assert event.reward_status(profile)['claimed'] and saved == ['committed']


def test_victory_without_transfer_abandonment_and_foreign_results_do_not_pay():
    profile = PlayerProfile(player_id=OWNER, display_name='Pilot')
    state = run(use_brace=False)
    assert state.result_summary[OWNER][MATCH_TYPE]['redirected_hp'] == 0
    assert event.settle(profile, state, lambda: pytest.fail('Unexpected payout')) is None
    state = run()
    state.finish_reason = 'player_forfeit'
    assert event.settle(profile, state, lambda: pytest.fail('Unexpected payout')) is None
    state.finish_reason = 'core_destroyed'
    stranger = PlayerProfile(player_id='extra-player', display_name='Other')
    assert event.settle(stranger, state, lambda: pytest.fail('Unexpected payout')) is None


def test_persistence_failure_restores_receipt_and_wallet():
    profile = PlayerProfile(player_id=OWNER, display_name='Pilot')
    state = run()
    initial = profile.circuit_credits, profile.flux_shards, profile.daily_challenge_state

    def fail():
        raise OSError('unavailable')

    with pytest.raises(OSError, match='unavailable'):
        event.settle(profile, state, fail)
    assert (profile.circuit_credits, profile.flux_shards, profile.daily_challenge_state) == initial
    assert event.settle(profile, state, lambda: None)['contents'] == event.REWARD
