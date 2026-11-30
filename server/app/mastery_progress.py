"""Permanent Repair mastery, derived from authoritative battle events."""
from . import reward_entitlements as entitlements
from .competition_control import released_season_content
from .game.models import BattleStatus
from .liveops_calendar import load_calendar
from .reward_definitions import seal
from .reward_delivery import apply_fixed_contents

NODE = "repair_foundation"
TRACK = (
    ("field_repair", "Onarım ile bir savaşta toplam 60 CAN yenile.", "Restore 60 HP with Repair in one battle."),
    ("rescue", "CAN’ı 25 veya altına düşen bir dost modülü Onarım ile kurtar ve sona kadar yaşat.",
     "Use Repair on an ally with 25 HP or less and keep it alive to the end."),
    ("layered_defense", "Onarım ile 30 CAN yenile, Kalkan ile 40 hasarı engelle ve savaşı kazan.",
     "Restore 30 HP with Repair, block 40 damage with Shield, and win the battle."),
)
REWARD = seal(identity="mastery.repair_foundation", revision=1, kind="fixed", minimum_server_version="2.8.0",
              payload={"circuit_credits": 120, "flux_shards": 6})


def has_reset_coupon(profile):
    return bool(profile.mastery_state.get("receipt") and not profile.mastery_state.get("reset_coupon_used_by"))


def available(moment):
    return any(row["season_number"] == 5 and released_season_content(row["id"], moment)
               for row in load_calendar().periods.values())


def observe(profile, state, moment):
    owner = profile.player_id
    if (state.match_type not in {"arena_ai", "ranked_pvp"} or state.status != BattleStatus.FINISHED
            or owner not in state.account_player_ids or state.finish_reason != "core_destroyed"
            or state.is_draw or not available(moment)):
        return False
    player = state.players[owner]
    repair_ids = {unit.instance_id for unit in player.modules.values() if unit.definition.id == "repair"}
    if not repair_ids:
        return False
    repairs = [event.data for event in state.events if event.type == "module_repaired"
               and event.data.get("player_id") == owner and event.data.get("source_module_id") in repair_ids]
    healed = sum(event["repair"] for event in repairs)
    still_alive = {unit.instance_id for unit in player.modules.values() if unit.hp > 0 and unit.definition.id != "core"}
    shield_ids = {unit.instance_id for unit in player.modules.values() if unit.definition.id == "shield"}
    blocked = sum(event.data.get("reduced_damage", 0) for event in state.events
                  if event.type == "attack_performed" and event.data.get("target_player_id") == owner
                  and event.data.get("target_module_id") in shield_ids)
    passed = (
        healed >= 60,
        any(event["hp_before"] <= 25 and event["target_module_id"] in still_alive for event in repairs),
        healed >= 30 and blocked >= 40 and state.winner_player_id == owner,
    )
    original = profile.mastery_state
    goals = dict(original.get("goals", {}))
    added = {identity: state.battle_id for (identity, _, _), reached in zip(TRACK, passed, strict=True)
             if reached and identity not in goals}
    if not added:
        return False
    goals.update(added)
    profile.mastery_state = {**original, "goals": goals}
    if len(goals) == len(TRACK):
        profile.mastery_state["reward"] = entitlements.create(
            player_id=owner, source="mastery", period_id="permanent", node_id=NODE,
            definition_snapshot=REWARD, earned_at=moment,
        )
    return True


def view(profile, moment):
    state = profile.mastery_state
    if not state and not available(moment):
        return None
    return {"goals": [{"id": identity, "text_tr": turkish, "text_en": english,
                       "completed": identity in state.get("goals", {})} for identity, turkish, english in TRACK],
            "reward": REWARD["payload"], "can_claim": bool(state.get("reward") and not state.get("receipt")),
            "claimed": bool(state.get("receipt")), "reset_coupon": has_reset_coupon(profile)}


def claim(profile, moment, persist):
    state = profile.mastery_state
    if "reward" not in state:
        raise ValueError("Önce üç ustalık hedefini tamamla.")
    record = entitlements.validate(state["reward"], player_id=profile.player_id)
    if "receipt" in state:
        return entitlements.validate_receipt(record, state["receipt"])
    receipt = entitlements.receipt(record, option_id=None, delivered_at=moment)
    balance = profile.circuit_credits, profile.flux_shards
    try:
        apply_fixed_contents(profile, receipt["rewards"])
        profile.mastery_state = {**state, "receipt": receipt}
        persist()
    except BaseException:
        profile.mastery_state = state
        profile.circuit_credits, profile.flux_shards = balance
        raise
    return receipt
