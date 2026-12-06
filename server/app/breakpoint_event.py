"""Calendar admission and the once-per-period Breakpoint clearance reward."""

import re
from uuid import UUID

from .arena_canon import reward_shards_for_rarity, unlocked_reward_module_ids
from .catalog_migration import award_module_shards
from .game.breakpoint import MATCH_TYPE
from .game.models import BattleStatus
from .liveops_control import paused
from .module_roster import MODULE_SPECS
from .weekly_event_calendar import current_period


SESSION_PREFIX = 'local-ai-breakpoint-'
STATE_KEY = 'breakpoint_rewards'
COMMON_SHARDS = 10


def open_period(moment):
    period = current_period(MATCH_TYPE, moment)
    return period['id'] if period and not paused(MATCH_TYPE) else None


def admitted_period(battle_id):
    if not battle_id.startswith(SESSION_PREFIX):
        return None
    period, _, token = battle_id[len(SESSION_PREFIX):].rpartition('_')
    if not re.fullmatch(r'gridshard_\d{4}_\d{2}_\d{2}', period):
        return None
    try:
        return period if str(UUID(token)) == token else None
    except ValueError:
        return None


def _rewards(profile):
    return profile.daily_challenge_state.get(STATE_KEY, {})


def reward_for_battle(profile, battle_id):
    receipt = _rewards(profile).get(admitted_period(battle_id))
    return receipt if receipt and receipt['battle_id'] == battle_id else None


def reward_status(profile, period):
    receipts = _rewards(profile)
    return {'rewarded': bool(period and period in receipts), 'reward': _reward(profile) if period else None}


def _reward(profile):
    module_id = unlocked_reward_module_ids(profile.rating, profile.highest_rating, profile.preferred_battle_pool_ids,
                                          profile.legacy_module_unlocks)[0]
    shards = reward_shards_for_rarity(COMMON_SHARDS, MODULE_SPECS[module_id]['rarity'])
    return {'module_definition_id': module_id, 'module_shards': shards}


def settle(profile, state, persist):
    period = admitted_period(state.battle_id)
    if (not period or period != state.season_id or state.match_type != MATCH_TYPE
            or state.status != BattleStatus.FINISHED or state.account_player_ids != (profile.player_id,)
            or state.is_draw or state.finish_reason != 'core_destroyed' or state.winner_player_id != profile.player_id):
        return None

    rewards = _rewards(profile)
    if period in rewards:
        return reward_for_battle(profile, state.battle_id)
    reward = _reward(profile)
    receipt = {'battle_id': state.battle_id, 'contents': reward}
    state_before = profile.daily_challenge_state
    balance_before = profile.module_shards.copy(), profile.universal_module_shards
    try:
        award_module_shards(profile, reward['module_definition_id'], reward['module_shards'])
        profile.daily_challenge_state = {**state_before, STATE_KEY: {**rewards, period: receipt}}
        persist()
    except BaseException:
        profile.daily_challenge_state = state_before
        profile.module_shards, profile.universal_module_shards = balance_before
        raise
    return receipt
