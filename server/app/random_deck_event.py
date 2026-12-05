"""Season 3 pilot using the normal battle engine and a single daily win reward."""
from datetime import date, datetime, timedelta, timezone
from random import SystemRandom

from .arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, unlocked_module_ids
from .game.catalog import get_module_definition
from .game.models import BattleStatus
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import open_now

MATCH_TYPE = 'random_deck_event'
SESSION_PREFIX = 'local-ai-random-'
REWARD = {'circuit_credits': 30, 'flux_shards': 3}
PILOT_START = date(2027, 1, 25)
PILOT_END = PILOT_START + timedelta(days=7)


def available(moment, *, scheduled=False):
    local = None if scheduled else (
        datetime.combine(PILOT_START, datetime.min.time(), tzinfo=timezone.utc),
        datetime.combine(PILOT_END, datetime.min.time(), tzinfo=timezone.utc),
    )
    return open_now(MATCH_TYPE, moment, local_window=local)


def draw_deck(moment, rng=None):
    rng = rng or SystemRandom()
    pool = unlocked_module_ids(max(ARENA_MINIMUM_RATING_BY_INDEX.values()), moment=moment)
    return tuple(card for role in ('saldırı', 'savunma', 'taktik') for card in rng.sample(
        [identity for identity in pool if get_module_definition(identity).combat_class == role], 2))


def status(profile, moment):
    day = moment.astimezone(timezone.utc).date().isoformat()
    receipt = _receipts(profile).get(day)
    return {'reward': dict(receipt['contents'] if receipt else REWARD), 'rewarded': bool(receipt)}


def _receipts(profile):
    return profile.daily_challenge_state.get('random_deck_rewards', {})


def receipt_for(profile, battle_id):
    return next((item for item in _receipts(profile).values() if item['battle_id'] == battle_id), None)


def settle(profile, state, persist):
    if (state.match_type != MATCH_TYPE or state.status != BattleStatus.FINISHED
            or tuple(state.account_player_ids) != (profile.player_id,) or state.winner_player_id != profile.player_id
            or state.is_draw or state.finish_reason != 'core_destroyed'
            or not state.battle_id.startswith(SESSION_PREFIX)):
        return None
    day = state.battle_id[len(SESSION_PREFIX):].split('_', 1)[0]
    # Only the server creates these battle IDs, after checking the open window.
    # Preserve the date admitted at start even if the week closes during play.
    try:
        valid_day = date.fromisoformat(day).isoformat() == day
    except ValueError:
        valid_day = False
    if not valid_day:
        return None
    receipts = _receipts(profile)
    if day in receipts:
        existing = receipts[day]
        return existing if existing['battle_id'] == state.battle_id else None
    receipt = {'battle_id': state.battle_id, 'day': day, 'contents': dict(REWARD)}
    previous = profile.daily_challenge_state
    balance = profile.circuit_credits, profile.flux_shards
    try:
        profile.daily_challenge_state = {**previous, 'random_deck_rewards': {**receipts, day: receipt}}
        apply_fixed_contents(profile, REWARD)
        persist()
    except BaseException:
        profile.daily_challenge_state = previous
        profile.circuit_credits, profile.flux_shards = balance
        raise
    return receipt
