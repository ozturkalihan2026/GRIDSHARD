from datetime import timedelta
from uuid import uuid4

import pytest

from app import lock_trial_event as event, weekly_event_calendar as calendar
from app.arena_canon import unlocked_module_ids
from app.game import lock_cannon
from app.game.lock_trial import MATCH_TYPE, PLAYER_DECK, SEASON_ID, LockTrialBattle
from app.game.models import BattleCommand, BattleStatus
from app.liveops_calendar import utc
from app.player_profile import PlayerProfile
from app.postgres_battle_results import restore_terminal, terminal_projection


OWNER = 'lock-trial-player'


def run(use_lock=True):
    battle = LockTrialBattle(battle_id=f'{event.SESSION_PREFIX}{SEASON_ID}_{uuid4()}',
                             player_id=OWNER, season_id=SEASON_ID)
    keys = (('lock_cannon', 'shield', 'laser', 'laser', 'pulse_cannon', 'laser') if use_lock
            else ('laser', 'shield', 'laser', 'laser', 'pulse_cannon', 'laser'))
    deployments = iter(keys)
    pending = next(deployments, None)
    while battle.state.status == BattleStatus.RUNNING and battle.state.elapsed_ms < 100_000:
        if pending and battle.state.elapsed_ms % 500 == 0:
            cost = battle._module_definition(pending).current_cost
            if battle.circuit_credits(OWNER) >= cost:
                battle.enqueue_command(BattleCommand(OWNER, 'deploy_module', {'definition_id': pending}))
                pending = next(deployments, None)
        battle.step()
    assert battle.state.winner_player_id == OWNER
    return battle.state


def test_admission_at_each_boundary_and_pause(monkeypatch):
    period = dict(id=SEASON_ID, season_number=9, status='published',
                  starts_at='2027-09-13T00:00:00Z', ends_at='2027-10-11T00:00:00Z')
    opens, closes = map(utc, ('2027-09-20T00:00:00Z', '2027-09-27T00:00:00Z'))
    second = timedelta(seconds=1)
    monkeypatch.setattr(calendar, 'activity_periods', lambda: [period])
    monkeypatch.setattr(calendar, '_period_content_released', lambda *_: True)
    assert not event.open_period(opens - second)
    assert event.open_period(opens) == SEASON_ID
    assert event.open_period(closes - second) == SEASON_ID
    assert not event.open_period(closes)
    monkeypatch.setattr(event, 'paused', lambda _: True)
    assert not event.open_period(opens)


def test_ready_deck_is_a_loan_and_winning_requires_actual_lock_hp_damage_for_reward():
    assert PLAYER_DECK[0] == lock_cannon.IDENTITY
    assert lock_cannon.IDENTITY not in unlocked_module_ids(0, moment=utc('2027-09-20T00:00:00Z'))
    ordinary_win = run(use_lock=False)
    profile = PlayerProfile(player_id=OWNER, display_name='Pilot')
    assert not ordinary_win.result_summary[OWNER][MATCH_TYPE]['lock_hit']
    assert not event.settle(profile, ordinary_win, lambda: pytest.fail('Unexpected payout'))


def test_reward_survives_terminal_replay_and_pays_at_most_once(monkeypatch):
    result = restore_terminal(terminal_projection(run()))
    assert result.result_summary[OWNER][MATCH_TYPE]['lock_hit']
    profile = PlayerProfile(player_id=OWNER, display_name='Pilot')
    before = profile.circuit_credits, profile.flux_shards
    writes = []
    # Active runs are allowed to settle after the week closes.
    monkeypatch.setattr(event, 'open_period', lambda _: None)
    receipt = event.settle(profile, result, lambda: writes.append('save'))
    assert receipt['contents'] == {'circuit_credits':40, 'flux_shards':4}
    assert event.settle(profile, result, lambda: pytest.fail('Duplicate payout')) == receipt
    assert event.settle(profile, run(), lambda: pytest.fail('Week already paid')) is None
    assert (profile.circuit_credits, profile.flux_shards) == (before[0] + 40, before[1] + 4)
    assert event.reward_status(profile)['claimed']
    assert writes == ['save']


def test_failed_reward_persistence_restores_the_receipt_and_wallet():
    result = run()
    profile = PlayerProfile(player_id=OWNER, display_name='Pilot')
    before = profile.circuit_credits, profile.flux_shards, profile.daily_challenge_state

    def unavailable():
        raise OSError('store unavailable')

    with pytest.raises(OSError, match='store unavailable'):
        event.settle(profile, result, unavailable)
    assert (profile.circuit_credits, profile.flux_shards, profile.daily_challenge_state) == before
    assert event.settle(profile, result, lambda: None)['contents'] == event.REWARD
