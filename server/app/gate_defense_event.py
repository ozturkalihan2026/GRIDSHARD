"""Scheduled Gate Defense admissions and durable per-window rewards."""
from datetime import date
from uuid import UUID

from .game.gate_defense import MATCH_TYPE
from .game.models import BattleStatus
from .liveops_control import paused
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import current_period


SESSION_PREFIX = 'gate-defense-'
STATE_KEY = 'gate_defense_results'
REQUIRED_KILLS = 10
REWARD = {'circuit_credits': 60, 'flux_shards': 6}
KILL_MILESTONE = 'kills_10'
MILESTONES = (
    (KILL_MILESTONE, 'kills', REQUIRED_KILLS, REWARD),
    ('survival_60', 'seconds', 60, {'circuit_credits': 45, 'flux_shards': 4}),
    ('survival_90', 'seconds', 90, {'circuit_credits': 75, 'flux_shards': 6}),
)


def open_period(moment):
    period = current_period(MATCH_TYPE, moment)
    return period['id'] if period and not paused(MATCH_TYPE) else None


def admission(battle_id):
    if not battle_id.startswith(SESSION_PREFIX):
        return None
    scope, _, token = battle_id[len(SESSION_PREFIX):].rpartition('_')
    period, separator, day = scope.partition(':daily:')
    try:
        if period and str(UUID(token)) == token and (not separator or date.fromisoformat(day).isoformat() == day):
            return period, day if separator else None
    except ValueError:
        pass
    return None


def admitted_period(battle_id):
    scope = admission(battle_id)
    return scope[0] if scope else None


def _receipts(item):
    receipts = dict(item.get('rewards', {}))
    if item.get('receipt'):
        receipts.setdefault(KILL_MILESTONE, item['receipt'])
    return receipts


def _reward_for_battle(receipts, battle_id):
    milestones = []
    contents = {}
    for identity, receipt in receipts.items():
        if receipt['battle_id'] != battle_id:
            continue
        milestones.append(identity)
        for resource, amount in receipt['contents'].items():
            contents[resource] = contents.get(resource, 0) + amount
    return {'battle_id': battle_id, 'contents': contents, 'milestones': milestones} if milestones else None


def reward_for_battle(profile, battle_id):
    item = profile.daily_challenge_state.get(STATE_KEY, {}).get(admitted_period(battle_id), {})
    return _reward_for_battle(_receipts(item), battle_id)


def _longest(item):
    return item.get('longest_ms', (item.get('best') or {}).get('elapsed_ms', 0))


def _rank(result):
    return result['kills'], -result['breaches'], -result['elapsed_ms']


def view(profile, period):
    results = profile.daily_challenge_state.get(STATE_KEY, {})
    latest = (results.get(period) if period else results.get(max(results, default=None))) or {}
    receipts = _receipts(latest)
    return {
        'best': latest.get('best'),
        'longest_ms': _longest(latest),
        'reward': dict(REWARD),
        'required_kills': REQUIRED_KILLS,
        'rewarded': KILL_MILESTONE in receipts,
        'milestones': [
            {'id': identity, 'metric': metric, 'target': target, 'reward': dict(reward),
             'rewarded': identity in receipts}
            for identity, metric, target, reward in MILESTONES
        ],
    }


def settle(profile, state, persist):
    period = admitted_period(state.battle_id)
    if (not period or period != state.season_id or state.match_type != MATCH_TYPE
            or state.status != BattleStatus.FINISHED or state.account_player_ids != (profile.player_id,)
            or state.finish_reason not in {'core_destroyed', 'gate_breach_limit'}):
        return None
    score = state.result_summary.get(profile.player_id, {}).get('gate_defense')
    if not score:
        return None
    original = profile.daily_challenge_state
    items = original.get(STATE_KEY, {})
    item = items.get(period, {})
    best = item.get('best')
    improves_best = best is None or _rank(score) > _rank(best)
    longest = _longest(item)
    metrics = {'kills': score['kills'], 'seconds': score['elapsed_ms'] // 1_000}
    receipts = _receipts(item)
    new_rewards = {
        identity: {'battle_id': state.battle_id, 'contents': dict(reward)}
        for identity, metric, target, reward in MILESTONES
        if identity not in receipts and metrics[metric] >= target
    }
    if not new_rewards and not improves_best and score['elapsed_ms'] <= longest:
        return _reward_for_battle(receipts, state.battle_id)

    awarded = _reward_for_battle(new_rewards, state.battle_id)
    receipts.update(new_rewards)
    balance = profile.circuit_credits, profile.flux_shards
    try:
        if awarded:
            apply_fixed_contents(profile, awarded['contents'])
        profile.daily_challenge_state = {
            **original,
            STATE_KEY: {**items, period: {
                'best': score if improves_best else best,
                'longest_ms': max(longest, score['elapsed_ms']),
                'rewards': receipts,
            }},
        }
        persist()
    except BaseException:
        profile.daily_challenge_state = original
        profile.circuit_credits, profile.flux_shards = balance
        raise
    return _reward_for_battle(receipts, state.battle_id)
