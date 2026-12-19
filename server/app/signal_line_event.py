"""Scheduled Signal Line admission and one-time completion and speed prizes."""
from uuid import UUID

from . import window_rewards
from .arena_canon import reward_shards_for_rarity, unlocked_reward_module_ids
from .game.models import BattleStatus
from .game.signal_line import FAST_LIMIT_MS, MATCH_TYPE, TIME_LIMIT_MS, ZONES
from .liveops_control import paused
from .module_roster import MODULE_SPECS
from .weekly_event_calendar import current_period


SESSION_PREFIX = 'local-ai-signal-line-'
STATE_KEY = 'signal_line_rewards'


def open_period(moment):
    period = current_period(MATCH_TYPE, moment)
    return period['id'] if period and period['id'] in ZONES and not paused(MATCH_TYPE) else None


def admitted_period(battle_id):
    if not battle_id.startswith(SESSION_PREFIX):
        return None
    period, _, token = battle_id[len(SESSION_PREFIX):].rpartition('_')
    if period not in ZONES:
        return None
    try:
        return period if str(UUID(token)) == token else None
    except ValueError:
        return None


def reward_options(profile):
    module = unlocked_reward_module_ids(profile.rating, profile.highest_rating, profile.preferred_battle_pool_ids,
                                        profile.legacy_module_unlocks)[0]
    return {
        'complete': {'circuit_credits': 65, 'flux_shards': 5},
        'fast': {'module_definition_id': module,
                 'module_shards': reward_shards_for_rarity(10, MODULE_SPECS[module]['rarity'])},
    }


def reward_status(profile, period):
    records = window_rewards.receipts(profile, STATE_KEY, period)
    return [{'key': key, 'claimed': key in records, 'contents': records.get(key, {}).get('contents', contents)}
            for key, contents in reward_options(profile).items()]


def reward_for_battle(profile, battle_id):
    return window_rewards.for_battle(window_rewards.receipts(profile, STATE_KEY, admitted_period(battle_id)), battle_id)


def settle(profile, state, persist):
    period = admitted_period(state.battle_id)
    elapsed = state.finished_at_ms
    if (not period or state.season_id != period or state.match_type != MATCH_TYPE
            or state.status != BattleStatus.FINISHED or state.account_player_ids != (profile.player_id,)
            or state.is_draw or state.winner_player_id != profile.player_id
            or state.finish_reason != 'signal_line_complete' or elapsed is None or not 0 < elapsed <= TIME_LIMIT_MS
            or state.result_summary.get(profile.player_id, {}).get(MATCH_TYPE, {}).get('completed') != len(ZONES[period])):
        return None
    options = reward_options(profile)
    if elapsed > FAST_LIMIT_MS:
        del options['fast']
    return window_rewards.grant(profile, STATE_KEY, period, state.battle_id, options, persist)
