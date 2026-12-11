"""Scheduled admission and two once-per-window Sekiz Hamle rewards."""

from uuid import UUID

from .arena_canon import reward_shards_for_rarity, unlocked_reward_module_ids
from .game.eight_deployments import DEPLOYMENT_LIMIT, EFFICIENCY_LIMIT, FORMATIONS, MATCH_TYPE, TIME_LIMIT_MS
from .game.models import BattleStatus
from .liveops_control import paused
from .module_roster import MODULE_SPECS
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import current_period


SESSION_PREFIX = 'local-ai-eight-deployments-'
STATE_KEY = 'eight_deployments_rewards'


def open_period(moment):
    period = current_period(MATCH_TYPE, moment)
    if period and period['id'] in FORMATIONS and not paused(MATCH_TYPE):
        return period['id']
    return None


def admitted_period(battle_id):
    if not battle_id.startswith(SESSION_PREFIX):
        return None
    period, _, token = battle_id[len(SESSION_PREFIX):].rpartition('_')
    if period not in FORMATIONS:
        return None
    try:
        return period if str(UUID(token)) == token else None
    except ValueError:
        return None


def reward_options(profile):
    target = unlocked_reward_module_ids(profile.rating, profile.highest_rating, profile.preferred_battle_pool_ids,
                                        profile.legacy_module_unlocks)[0]
    return {
        'win': {'circuit_credits': 55, 'flux_shards': 4},
        'efficient': {'circuit_credits': 30, 'module_definition_id': target,
                      'module_shards': reward_shards_for_rarity(8, MODULE_SPECS[target]['rarity'])},
    }


def period_receipts(profile, period):
    return profile.daily_challenge_state.get(STATE_KEY, {}).get(period, {})


def reward_status(profile, period):
    receipts = period_receipts(profile, period)
    return [{'key': key, 'claimed': key in receipts, 'contents': receipts.get(key, {}).get('contents', contents)}
            for key, contents in reward_options(profile).items()]


def reward_for_battle(profile, battle_id):
    receipts = period_receipts(profile, admitted_period(battle_id))
    contents = {}
    for receipt in receipts.values():
        if receipt['battle_id'] == battle_id:
            for key, value in receipt['contents'].items():
                contents[key] = contents.get(key, 0) + value if isinstance(value, int) else value
    return {'battle_id': battle_id, 'contents': contents} if contents else None


def settle(profile, state, persist):
    period = admitted_period(state.battle_id)
    if (not period or period != state.season_id or state.match_type != MATCH_TYPE
            or state.status != BattleStatus.FINISHED or state.account_player_ids != (profile.player_id,)
            or state.is_draw or state.finish_reason != 'core_destroyed' or state.winner_player_id != profile.player_id
            or state.finished_at_ms is None or state.finished_at_ms > TIME_LIMIT_MS):
        return None
    used = state.result_summary.get(profile.player_id, {}).get(MATCH_TYPE, {}).get('used')
    if type(used) is not int or not 0 <= used <= DEPLOYMENT_LIMIT:
        return None
    receipts = period_receipts(profile, period)
    options = reward_options(profile)
    eligible = ('win', 'efficient') if used <= EFFICIENCY_LIMIT else ('win',)
    new = {key: dict(battle_id=state.battle_id, contents=options[key]) for key in eligible if key not in receipts}
    if not new:
        return reward_for_battle(profile, state.battle_id)
    before = profile.daily_challenge_state
    balance = profile.circuit_credits, profile.flux_shards, profile.module_shards.copy(), profile.universal_module_shards
    try:
        for receipt in new.values():
            apply_fixed_contents(profile, receipt['contents'])
        periods = before.get(STATE_KEY, {})
        profile.daily_challenge_state = {**before, STATE_KEY: {**periods, period: {**receipts, **new}}}
        persist()
    except BaseException:
        profile.daily_challenge_state = before
        profile.circuit_credits, profile.flux_shards, profile.module_shards, profile.universal_module_shards = balance
        raise
    return reward_for_battle(profile, state.battle_id)
