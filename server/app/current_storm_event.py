"""First daily Storm win earns a frozen choice, even if the pilot closes mid-match."""
from datetime import date, timezone
from uuid import UUID

from . import reward_entitlements as entitlements
from .game.current_storm import MATCH_TYPE, PULSE_MS, WARNING_MS, WAVE_COUNT
from .game.models import BattleStatus
from .reward_definitions import seal
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import open_now

SESSION_PREFIX = "local-ai-storm-"
STATE_KEY = "current_storm_rewards"
NODE = "first_win"
REWARD = seal(identity="current_storm.first_win", revision=2, kind="choice", minimum_server_version="2.8.0",
              payload={"options": [
                  {"option_id": "credits", "contents": {"circuit_credits": 45}},
                  {"option_id": "flux", "contents": {"flux_shards": 5}},
              ]})


def available(moment):
    return open_now(MATCH_TYPE, moment)


def _items(profile):
    return profile.daily_challenge_state.get(STATE_KEY, {})


def admitted_day(battle_id):
    if not battle_id.startswith(SESSION_PREFIX):
        return None
    day, _, token = battle_id[len(SESSION_PREFIX):].partition("_")
    try:
        if date.fromisoformat(day).isoformat() == day and str(UUID(token)) == token:
            return day
    except ValueError:
        pass
    return None


def _view(profile, day, item):
    record = entitlements.validate(item["right"], player_id=profile.player_id)
    if (record["source"], record["period_id"], record["node_id"]) != (MATCH_TYPE, day, NODE):
        raise entitlements.RewardEntitlementError("Ödül dönemi uyuşmuyor.")
    receipt = item.get("receipt")
    return {"day": day, "options": record["definition_snapshot"]["payload"]["options"],
            "receipt": entitlements.validate_receipt(record, receipt) if receipt else None}

def reward_for_battle(profile, battle_id):
    day = admitted_day(battle_id)
    item = _items(profile).get(day)
    return _view(profile, day, item) if item and item["battle_id"] == battle_id else None


def status(profile, now, *, preview=False):
    items = _items(profile)
    today = now.astimezone(timezone.utc).date().isoformat()
    enabled = available(now)
    if not enabled and not preview and not any(not item.get("receipt") for item in items.values()):
        return None
    return {"can_start": enabled or preview, "preview": preview and not enabled,
            "pulse_ms": PULSE_MS, "warning_ms": WARNING_MS, "wave_count": WAVE_COUNT,
            "options": REWARD["payload"]["options"],
            "today_earned": today in items,
            "pending": [_view(profile, day, item) for day, item in sorted(items.items()) if not item.get("receipt")]}


def settle(profile, state, now, persist):
    if (state.match_type != MATCH_TYPE or state.status != BattleStatus.FINISHED
            or tuple(state.account_player_ids) != (profile.player_id,) or state.winner_player_id != profile.player_id
            or state.is_draw or state.finish_reason != "core_destroyed"):
        return None
    day = admitted_day(state.battle_id)
    if day is None:
        return None
    items = _items(profile)
    previous = items.get(day)
    if previous:
        return _view(profile, day, previous) if previous["battle_id"] == state.battle_id else None
    record = entitlements.create(player_id=profile.player_id, source=MATCH_TYPE, period_id=day, node_id=NODE,
                                 definition_snapshot=REWARD, earned_at=now)
    item = {"battle_id": state.battle_id, "right": record}
    _save(profile, {**items, day: item}, persist)
    return _view(profile, day, item)


def _save(profile, items, persist):
    original = profile.daily_challenge_state
    profile.daily_challenge_state = {**original, STATE_KEY: items}
    try:
        persist()
    except BaseException:
        profile.daily_challenge_state = original
        raise


def claim(profile, day, option, now, persist):
    items = _items(profile)
    item = items.get(day)
    if not item:
        raise ValueError("Bu fırtına ödülü henüz kazanılmadı.")
    previous = _view(profile, day, item)["receipt"]
    if previous:
        if previous["option_id"] != option:
            raise ValueError("Ödül başka bir seçimle teslim edilmiş.")
        return previous
    receipt = entitlements.receipt(item["right"], option_id=option, delivered_at=now)
    balance = profile.circuit_credits, profile.flux_shards
    try:
        apply_fixed_contents(profile, receipt["rewards"])
        _save(profile, {**items, day: {**item, "receipt": receipt}}, persist)
    except BaseException:
        profile.circuit_credits, profile.flux_shards = balance
        raise
    return receipt
