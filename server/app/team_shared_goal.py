"""Server-only team supply goal. Each account contributes to one team per season."""
from datetime import timezone

from . import reward_entitlements as entitlements
from .game.models import BattleStatus
from .reward_definitions import seal
from .reward_delivery import apply_fixed_contents
from .weekly_event_calendar import SEASON_WINDOWS, TEAM_SUPPLY, active_activity_period

STORE = "_shared_goal_v1"
PERSONAL_REQUIRED = 1
PERSONAL_CAP = 7
DEFINITION = seal(identity="team_goal.supply", revision=2, kind="fixed", minimum_server_version="2.8.0",
                  payload={"circuit_credits": 120, "flux_shards": 9})
WEEKEND_TARGET = 8
WEEKEND_REQUIRED = 2
WEEKEND_CAP = 3
WEEKEND_REWARD = seal(identity='team_goal.supply_weekend', revision=1, kind='fixed', minimum_server_version='2.10.0',
                      payload={'circuit_credits': 30, 'flux_shards': 2})


def active_period(now):
    period = active_activity_period(TEAM_SUPPLY, now)
    return period['id'] if period else None


def weekend_period(now):
    period = active_activity_period(TEAM_SUPPLY, now)
    if period and SEASON_WINDOWS.get((period['season_number'], TEAM_SUPPLY)) != 'ready':
        return period['id']
    return None


def admit(service, state, player_id, now, *, dedicated=False):
    period = active_period(now)
    weekend = weekend_period(now)
    if not period or state.season_id != period or (weekend and not dedicated):
        return
    team = service.team_for_player(player_id)
    if team:
        state.player_team_ids[player_id] = team['team_id']
        if weekend:
            state.team_supply_period = weekend


def target_for(members):
    return min(32, 3 + 2 * members)


def record(service, state, now):
    if getattr(state, 'team_supply_period', ''):
        return _record_weekend(service, state, now)
    period = active_period(now)
    if (period is None or weekend_period(now) or state.season_id != period or state.status != BattleStatus.FINISHED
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


def _record_weekend(service, state, now):
    period = state.team_supply_period
    if (state.season_id != period or state.status != BattleStatus.FINISHED or state.match_type != 'arena_ai'
            or len(state.account_player_ids) != 1
            or state.finish_reason not in {'core_destroyed', 'simultaneous_core_destroyed'}):
        return False
    owner, = state.account_player_ids
    admitted_team = state.player_team_ids.get(owner)
    if not admitted_team:
        return False
    with service._lock:
        document = service.repository.load()
        team = service._find_team_for_player(document, owner)
        if team is None or team['team_id'] != admitted_team:
            return False
        seasons = document['tournaments'].setdefault(STORE, {})
        season = seasons.setdefault(period, {'teams': {}, 'players': {}, 'weekend': True})
        previous = season['players'].get(owner)
        if previous and (previous['team_id'] != admitted_team or state.battle_id in previous['battles']
                         or len(previous['battles']) >= WEEKEND_CAP):
            return False
        entry = season['teams'].setdefault(admitted_team, {
            'target': WEEKEND_TARGET, 'total': 0, 'completed_at': None, 'reward': WEEKEND_REWARD,
        })
        if entry['completed_at']:
            return False
        if previous is None:
            previous = season['players'][owner] = {'team_id': admitted_team, 'battles': []}
        previous['battles'].append(state.battle_id)
        entry['total'] += 1
        if entry['total'] == entry['target']:
            entry['completed_at'] = now.isoformat()
            entry['eligible_player_ids'] = sorted(
                member for member in team['member_ids']
                if (contribution := season['players'].get(member)) and contribution['team_id'] == admitted_team
                and len(contribution['battles']) >= WEEKEND_REQUIRED
            )
        service.repository.save(document)
    return True


def _eligible(profile, season):
    member = season.get("players", {}).get(profile.player_id)
    if member and season.get('weekend'):
        team = season['teams'].get(member['team_id'], {})
        return team if profile.player_id in team.get('eligible_player_ids', []) else None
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
    weekend = bool(period and (season.get('weekend') or weekend_period(now)))
    team = service._find_team_for_player(document, profile.player_id)
    current = None
    reward = (WEEKEND_REWARD if weekend else DEFINITION)['payload']
    if period and team:
        member = season.get("players", {}).get(profile.player_id)
        entry = season.get("teams", {}).get(team["team_id"], {})
        if entry.get("completed_at"):
            reward = entry["reward"]["payload"]
        current = {"target": entry.get("target", WEEKEND_TARGET if weekend else target_for(len(team["member_ids"]))),
                   "total": entry.get("total", 0),
                   "personal": len(member['battles' if weekend else 'days']) if member else 0,
                   "personal_required": WEEKEND_REQUIRED if weekend else PERSONAL_REQUIRED,
                   "personal_cap": WEEKEND_CAP if weekend else PERSONAL_CAP,
                   "completed": bool(entry.get("completed_at")), "claimed": period in profile.team_shared_goal_receipts,
                   "locked_to_previous_team": bool(member and member["team_id"] != team["team_id"])}
        if weekend:
            current['weekend'] = True
    pending_rewards = {}
    for identity, row in sorted(seasons.items()):
        if identity in profile.team_shared_goal_receipts:
            continue
        eligible_team = _eligible(profile, row)
        if eligible_team:
            pending_rewards[identity] = eligible_team["reward"]["payload"]
    if current is None and pending_rewards:
        reward = next(iter(pending_rewards.values()))
    return {"current": current, "pending": list(pending_rewards), "reward": reward, 'pending_rewards': pending_rewards}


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
