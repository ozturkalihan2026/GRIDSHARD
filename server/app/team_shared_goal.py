"""Server-only team supply goal. Each account contributes to one team per season."""
from datetime import timezone

from . import reward_entitlements as entitlements
from .game.models import BattleStatus
from .reward_definitions import seal
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import active_activity_period

STORE = "_shared_goal_v1"
PERSONAL_REQUIRED = 1
PERSONAL_CAP = 7
DEFINITION = seal(identity="team_goal.supply", revision=2, kind="fixed", minimum_server_version="2.8.0",
                  payload={"circuit_credits": 120, "flux_shards": 9})


def active_period(now):
    period = active_activity_period('team-supply', now)
    return period['id'] if period else None


def target_for(members):
    return min(32, 3 + 2 * members)


def record(service, state, now):
    period = active_period(now)
    if (period is None or state.season_id != period or state.status != BattleStatus.FINISHED
            or state.match_type not in {"arena_ai", "current_storm"} or state.is_draw
            or state.finish_reason != "core_destroyed" or tuple(state.account_player_ids) != (state.winner_player_id,)):
        return False
    owner = state.winner_player_id
    admitted_team = state.player_team_ids.get(owner)
    if not admitted_team:
        return False
    day = now.astimezone(timezone.utc).date().isoformat()
    with service._lock:
        document = service.repository.load()
        team = service._find_team_for_player(document, owner)
        if team is None or team["team_id"] != admitted_team:
            return False
        seasons = document["tournaments"].setdefault(STORE, {})
        season = seasons.setdefault(period, {"teams": {}, "players": {}})
        previous = season["players"].get(owner)
        if previous is not None and (previous["team_id"] != admitted_team or len(previous["days"]) >= PERSONAL_CAP
                                     or day in previous["days"] or state.battle_id in previous["days"].values()):
            return False
        entry = season["teams"].setdefault(admitted_team, {
            "target": target_for(len(team["member_ids"])), "total": 0, "completed_at": None, "reward": DEFINITION,
        })
        if previous is None:
            previous = season["players"][owner] = {"team_id": admitted_team, "days": {}}
        previous["days"][day] = state.battle_id
        entry["total"] += 1
        if entry["completed_at"] is None and entry["total"] >= entry["target"]:
            entry["completed_at"] = now.isoformat()
            entry["reward"] = DEFINITION
        service.repository.save(document)
    return True


def _eligible(profile, season):
    member = season.get("players", {}).get(profile.player_id)
    if member and len(member["days"]) >= PERSONAL_REQUIRED:
        team = season["teams"].get(member["team_id"], {})
        if team.get("completed_at"):
            return team
    return None


def view(service, profile, now):
    document = service.repository.load()
    seasons = document["tournaments"].get(STORE, {})
    period = active_period(now)
    season = seasons.get(period, {})
    team = service._find_team_for_player(document, profile.player_id)
    current = None
    reward = DEFINITION["payload"]
    if period and team:
        member = season.get("players", {}).get(profile.player_id)
        entry = season.get("teams", {}).get(team["team_id"], {})
        if entry.get("completed_at"):
            reward = entry["reward"]["payload"]
        current = {"target": entry.get("target", target_for(len(team["member_ids"]))), "total": entry.get("total", 0),
                   "personal": len(member["days"]) if member else 0,
                   "personal_required": PERSONAL_REQUIRED, "personal_cap": PERSONAL_CAP,
                   "completed": bool(entry.get("completed_at")), "claimed": period in profile.team_shared_goal_receipts,
                   "locked_to_previous_team": bool(member and member["team_id"] != team["team_id"])}
    pending_rewards = {}
    for identity, row in sorted(seasons.items()):
        if identity in profile.team_shared_goal_receipts:
            continue
        eligible_team = _eligible(profile, row)
        if eligible_team:
            pending_rewards[identity] = eligible_team["reward"]["payload"]
    if current is None and pending_rewards:
        reward = next(iter(pending_rewards.values()))
    return {"current": current, "pending": list(pending_rewards), "reward": reward}


def claim(service, profile, period, now, persist):
    previous = profile.team_shared_goal_receipts
    if period in previous:
        return previous[period]
    season = service.repository.load()["tournaments"].get(STORE, {}).get(period, {})
    team = _eligible(profile, season)
    if not team:
        raise ValueError("Takım hedefi ve kişisel katkı koşulu tamamlanmadı.")
    record = entitlements.create(player_id=profile.player_id, source="team_shared_goal", period_id=period,
                                 node_id="supply", definition_snapshot=team["reward"], earned_at=team["completed_at"])
    receipt = entitlements.receipt(record, option_id=None, delivered_at=now)
    balance = profile.circuit_credits, profile.flux_shards
    try:
        apply_fixed_contents(profile, receipt["rewards"])
        profile.team_shared_goal_receipts = {**previous, period: receipt}
        persist()
    except BaseException:
        profile.circuit_credits, profile.flux_shards = balance
        profile.team_shared_goal_receipts = previous
        raise
    return receipt
