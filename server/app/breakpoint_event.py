"""Calendar admission and time-based Breakpoint rewards."""

import re
from uuid import UUID

from .arena_canon import REWARD_SHARD_PERCENT_BY_RARITY, reward_shards_for_rarity, unlocked_reward_module_ids
from .catalog_migration import award_module_shards
from .game.breakpoint import MATCH_TYPE
from .game.models import BattleStatus
from .liveops_control import paused
from .module_roster import MODULE_SPECS
from .weekly_event_calendar import current_period


SESSION_PREFIX = 'local-ai-breakpoint-'
STATE_KEY = 'breakpoint_rewards'
REWARD_TIERS = (
    ('clear', None, 10),
    ('quick', 75_000, 18),
    ('expert', 55_000, 25),
)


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
    record = _rewards(profile).get(admitted_period(battle_id), {})
    for receipt in (record, *record.get('upgrades', ())):
        if receipt.get('battle_id') == battle_id:
            return {key: receipt[key] for key in ('battle_id', 'contents', 'tier', 'elapsed_ms') if key in receipt}
    return None


def reward_status(profile, period):
    if not period:
        return {'rewarded': False, 'reward': None, 'reward_tiers': []}
    record = _rewards(profile).get(period, {})
    tiers, _ = _reward_tiers(profile, record)
    return {'rewarded': bool(record), 'reward': tiers[0]['contents'], 'reward_tiers': tiers}


def _reward_tiers(profile, record):
    if record:
        module_id = record['contents']['module_definition_id']
        rarity = record.get('rarity')
        if rarity is None:
            # The original reward uniquely identifies the tier's rarity even after a catalog change.
            rarity = next(key for key in REWARD_SHARD_PERCENT_BY_RARITY
                          if reward_shards_for_rarity(REWARD_TIERS[0][2], key) == record['contents']['module_shards'])
        best_key = (record.get('upgrades') or [record])[-1].get('tier', 'clear')
    else:
        module_id = unlocked_reward_module_ids(profile.rating, profile.highest_rating, profile.preferred_battle_pool_ids,
                                               profile.legacy_module_unlocks)[0]
        rarity = MODULE_SPECS[module_id]['rarity']
        best_key = None
    keys = [key for key, _, _ in REWARD_TIERS]
    best = keys.index(best_key) if best_key is not None else -1
    return [
        {'key': key, 'max_time_ms': limit, 'claimed': index <= best,
         'contents': {'module_definition_id': module_id, 'module_shards': reward_shards_for_rarity(amount, rarity)}}
        for index, (key, limit, amount) in enumerate(REWARD_TIERS)
    ], rarity


def settle(profile, state, persist):
    period = admitted_period(state.battle_id)
    if (not period or period != state.season_id or state.match_type != MATCH_TYPE
            or state.status != BattleStatus.FINISHED or state.account_player_ids != (profile.player_id,)
            or state.is_draw or state.finish_reason != 'core_destroyed' or state.winner_player_id != profile.player_id
            or state.finished_at_ms is None or state.finished_at_ms < 0):
        return None

    rewards = _rewards(profile)
    existing = reward_for_battle(profile, state.battle_id)
    if existing:
        return existing
    record = rewards.get(period, {})
    tiers, rarity = _reward_tiers(profile, record)
    tier = next(tier for tier in reversed(tiers)
                if tier['max_time_ms'] is None or state.finished_at_ms <= tier['max_time_ms'])
    if tier['claimed']:
        return None
    paid = sum(receipt['contents']['module_shards'] for receipt in (record, *record.get('upgrades', ())) if receipt)
    reward = {**tier['contents'], 'module_shards': tier['contents']['module_shards'] - paid}
    receipt = {'battle_id': state.battle_id, 'contents': reward, 'tier': tier['key'], 'elapsed_ms': state.finished_at_ms}
    updated = ({**record, 'rarity': rarity, 'upgrades': [*record.get('upgrades', ()), receipt]}
               if record else {**receipt, 'rarity': rarity})
    state_before = profile.daily_challenge_state
    balance_before = profile.module_shards.copy(), profile.universal_module_shards
    try:
        award_module_shards(profile, reward['module_definition_id'], reward['module_shards'])
        profile.daily_challenge_state = {**state_before, STATE_KEY: {**rewards, period: updated}}
        persist()
    except BaseException:
        profile.daily_challenge_state = state_before
        profile.module_shards, profile.universal_module_shards = balance_before
        raise
    return receipt
