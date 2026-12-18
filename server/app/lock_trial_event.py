"""Scheduled entry and a single Lock Trial reward for the whole window."""
from uuid import UUID

from .game.lock_trial import MATCH_TYPE, SEASON_ID
from .game.models import BattleStatus
from .liveops_control import paused
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import current_period


SESSION_PREFIX = 'local-ai-lock-trial-'
STATE_KEY = 'lock_trial_rewards'
REWARD = {'circuit_credits': 40, 'flux_shards': 4}


def open_period(moment):
    period = current_period(MATCH_TYPE, moment)
    return SEASON_ID if period and period['id'] == SEASON_ID and not paused(MATCH_TYPE) else None


def admitted_period(battle_id):
    prefix = f'{SESSION_PREFIX}{SEASON_ID}_'
    if not battle_id.startswith(prefix):
        return None
    token = battle_id[len(prefix):]
    try:
        return SEASON_ID if str(UUID(token)) == token else None
    except ValueError:
        return None


def _receipts(profile):
    return profile.daily_challenge_state.get(STATE_KEY, {})


def reward_for_battle(profile, battle_id):
    receipt = _receipts(profile).get(admitted_period(battle_id))
    return receipt if receipt and receipt['battle_id'] == battle_id else None


def reward_status(profile):
    receipt = _receipts(profile).get(SEASON_ID)
    return {'claimed': receipt is not None, 'contents': dict(REWARD)}


def settle(profile, state, persist):
    period = admitted_period(state.battle_id)
    if (period is None or state.season_id != period or state.match_type != MATCH_TYPE
            or state.status != BattleStatus.FINISHED or state.account_player_ids != (profile.player_id,)
            or state.is_draw or state.winner_player_id != profile.player_id or state.finish_reason != 'core_destroyed'
            or state.result_summary.get(profile.player_id, {}).get(MATCH_TYPE, {}).get('lock_hit') is not True):
        return None
    receipts = _receipts(profile)
    if period in receipts:
        return reward_for_battle(profile, state.battle_id)
    receipt = {'battle_id': state.battle_id, 'contents': dict(REWARD)}
    before = profile.daily_challenge_state
    balance = profile.circuit_credits, profile.flux_shards
    try:
        apply_fixed_contents(profile, receipt['contents'])
        profile.daily_challenge_state = {**before, STATE_KEY: {**receipts, period: receipt}}
        persist()
    except BaseException:
        profile.daily_challenge_state = before
        profile.circuit_credits, profile.flux_shards = balance
        raise
    return receipt
