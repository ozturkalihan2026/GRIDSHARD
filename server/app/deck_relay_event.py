"""Durable stage handoff and independent once-per-window Deck Relay rewards."""
from datetime import datetime, timedelta
from uuid import UUID

from .game.models import BattleStatus
from .game.season12_events import RELAY as MATCH_TYPE, RELAY_DECKS, SEASON_ID
from .liveops_control import paused
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import current_period


SESSION_PREFIX = 'local-ai-deck-relay-'
STATE_KEY = 'deck_relay_v1'
RESUME_WINDOW = timedelta(minutes=10)
REWARDS = {
    'raid': {'circuit_credits': 40, 'flux_shards': 4},
    'double': {'circuit_credits': 45, 'universal_module_shards': 12},
}


def open_period(moment):
    period = current_period(MATCH_TYPE, moment)
    return SEASON_ID if period and period['id'] == SEASON_ID and not paused(MATCH_TYPE) else None


def admitted_period(battle_id):
    prefix = f'{SESSION_PREFIX}{SEASON_ID}_'
    if battle_id.startswith(prefix):
        token = battle_id[len(prefix):]
        try:
            return SEASON_ID if str(UUID(token)) == token else None
        except ValueError:
            pass
    return None


def details(profile):
    return profile.daily_challenge_state.get(STATE_KEY, {})


def continuation(profile, now):
    pending = details(profile).get('pending')
    return pending if pending and now < datetime.fromisoformat(pending['until']) else None


def reward_status(profile):
    claimed = details(profile).get('claimed', {})
    return {key: {'contents': dict(contents), 'claimed': key in claimed} for key, contents in REWARDS.items()}


def reward_for_battle(profile, battle_id):
    receipt = details(profile).get('receipt')
    return receipt if receipt and receipt['battle_id'] == battle_id else None


def settle(profile, state, now, persist):
    row = state.result_summary.get(profile.player_id, {}).get(MATCH_TYPE, {})
    stage, deck = row.get('stage'), row.get('deck_id')
    if (admitted_period(state.battle_id) != SEASON_ID or state.season_id != SEASON_ID
            or state.match_type != MATCH_TYPE or state.status != BattleStatus.FINISHED
            or state.account_player_ids != (profile.player_id,) or deck not in RELAY_DECKS
            or state.finish_reason not in {'core_destroyed', 'deck_relay_time'} or stage not in (1, 2)):
        return None

    history = details(profile)
    pending = history.get('pending')
    won = state.winner_player_id == profile.player_id
    claimed = history.get('claimed', {})
    receipt = None
    if stage == 1:
        if continuation(profile, now) or history.get('last_first') == state.battle_id:
            return None
        history = {**history, 'last_first': state.battle_id, 'pending': {'deck_id': deck, 'won': won, 'battle_id': state.battle_id,
                   'until': (now + RESUME_WINDOW).isoformat()}}
    else:
        if existing := reward_for_battle(profile, state.battle_id):
            return existing
        if (not pending or pending['battle_id'] != row.get('first_battle_id')
                or pending['deck_id'] == deck or pending['won'] is not row.get('first_won')):
            return None
        qualified = ('raid', 'double') if pending['won'] and won else ('raid',) if pending['won'] else ()
        earned = {key: REWARDS[key] for key in qualified if key not in claimed}
        contents = {}
        for reward in earned.values():
            for key, amount in reward.items():
                contents[key] = contents.get(key, 0) + amount
        receipt = {'battle_id': state.battle_id, 'contents': contents, 'earned': list(earned), 'rewards': earned,
                   'first_won': pending['won'], 'second_won': won}
        history = {**history, 'pending': None, 'claimed': {**claimed, **dict.fromkeys(earned, state.battle_id)},
                   'receipt': receipt}

    previous = profile.daily_challenge_state
    balance = profile.circuit_credits, profile.flux_shards, profile.universal_module_shards
    try:
        if receipt:
            apply_fixed_contents(profile, receipt['contents'])
        profile.daily_challenge_state = {**previous, STATE_KEY: history}
        persist()
    except BaseException:
        profile.daily_challenge_state = previous
        profile.circuit_credits, profile.flux_shards, profile.universal_module_shards = balance
        raise
    return receipt
