from dataclasses import dataclass
from .competition_control import player_features_eligible, launch_status
from .competition_cycle import weekly_cycle
from datetime import datetime, timezone

from .arena_canon import trophy_delta, unlocked_module_ids
from .game.models import BattleState, BattleStatus
from .meta_progression import (
    MetaProgressionService,
    arena_floor_for_rating,
    rank_stage_for_rating,
)
from .match_accounting import (
    applies_to_profile_progression,
    contributes_to_weekly_tournament,
)
from .player_profile import PlayerProfileService
from .store_catalog import BATTLE_PREMIUM_BONUS_PERCENT
from .team_tournament import period_id_for as team_tournament_period_id


WIN_RATING_DELTA = 20
LOSS_RATING_DELTA = -20
DRAW_RATING_DELTA = 0

WIN_XP = 40
LOSS_XP = 25
DRAW_XP = 30
AI_REWARD_RATIO = 0.5
AD_REWARD_RECEIPT_LIMIT = 50


def battle_premium_amount(value: int) -> int:
    """Savaş Premium: kredi ve deneyim %50 artar (kupa hariç)."""
    return int(round(int(value) * (100 + BATTLE_PREMIUM_BONUS_PERCENT) / 100))


def match_circuit_credit_reward(
    rank: dict,
    *,
    won: bool,
    draw: bool,
    match_type: str,
) -> int:
    """Return the persistent Devre Kredisi granted after a completed battle.

    Arena 4 pays the 50-credit victory shown by the canonical result design.
    Rewards rise gently with progression, while a loss still gives a small
    consolation so a player is never locked out of module upgrades.
    """
    if match_type == "local_test" or not applies_to_profile_progression(match_type):
        return 0
    stage_index = int(rank.get("index", 1))
    if rank.get("kind") != "arena":
        stage_index += 12
    victory_reward = min(100, 35 + max(0, stage_index - 1) * 5)
    reward = (
        victory_reward
        if won
        else max(12, round(victory_reward * (0.5 if draw else 0.3)))
    )
    if match_type == "unranked_ai":
        reward = max(1, round(reward * AI_REWARD_RATIO))
    return int(reward)

MATCH_LABELS_TR = {
    "arena_ai": "Arena Savaşı",
    "team_tournament": "Takım Turnuvası",
    "ranked_pvp": "Dereceli PvP",
    "unranked_ai": "Derecesiz AI",
    "friend_battle": "Arkadaş Savaşı",
    "team_training": "Takım Antrenmanı",
    "tutorial_training": "Eğitim Savaşı",
    "local_test": "Yerel Test",
}


@dataclass(slots=True, frozen=True)
class ProgressionResult:
    player_id: str
    rating_before: int
    rating_after: int
    rating_delta: int
    circuit_credits_awarded: int
    xp_awarded: int
    level_after: int
    experience_after: int
    season_xp_awarded: int
    season_xp_after: int
    match_type: str
    match_label_tr: str
    ranked_eligible: bool
    tier_before: int
    tier_after: int
    tier_advanced: dict | None
    rank_before: dict
    rank_after: dict
    chest_awarded: dict | None
    profile_progression_applied: bool
    team_tournament_points_awarded: int
    team_tournament_points_after: int
    battle_premium_applied: bool = False
    newly_unlocked_module_ids: tuple[str, ...] = ()
    flux_shards_awarded: int = 0
    economy_reward: dict | None = None

    def to_dict(self) -> dict:
        return {
            "player_id": self.player_id,
            "rating_before": self.rating_before,
            "rating_after": self.rating_after,
            "rating_delta": self.rating_delta,
            "circuit_credits_awarded": self.circuit_credits_awarded,
            "flux_shards_awarded": self.flux_shards_awarded,
            "economy_reward": self.economy_reward,
            "xp_awarded": self.xp_awarded,
            "level_after": self.level_after,
            "experience_after": self.experience_after,
            "season_xp_awarded": self.season_xp_awarded,
            "season_xp_after": self.season_xp_after,
            "match_type": self.match_type,
            "match_label_tr": self.match_label_tr,
            "ranked_eligible": self.ranked_eligible,
            "tier_before": self.tier_before,
            "tier_after": self.tier_after,
            "tier_advanced": self.tier_advanced,
            "rank_before": self.rank_before,
            "rank_after": self.rank_after,
            "chest_awarded": self.chest_awarded,
            "profile_progression_applied": self.profile_progression_applied,
            "team_tournament_points_awarded": self.team_tournament_points_awarded,
            "team_tournament_points_after": self.team_tournament_points_after,
            "battle_premium_applied": self.battle_premium_applied,
            "newly_unlocked_module_ids": list(self.newly_unlocked_module_ids),
        }


class PlayerProgressionError(ValueError):
    pass


class PlayerProgressionService:
    def __init__(
        self,
        profile_service: PlayerProfileService,
        meta_progression_service: MetaProgressionService | None = None,
    ):
        self.profile_service = profile_service
        self.weekly_active = lambda moment: launch_status(moment)["active"]
        self.meta_progression_service = (
            meta_progression_service or MetaProgressionService()
        )
        self._processed_battle_ids: set[str] = set()
        self._results_by_battle_id: dict[
            str,
            dict[str, ProgressionResult],
        ] = {}

    def process_finished_battle(
        self,
        state: BattleState,
        *, completed_at: datetime | None = None,
    ) -> bool:
        if state.status != BattleStatus.FINISHED:
            raise PlayerProgressionError(
                "Yalnızca tamamlanmış maç ilerlemeye işlenebilir."
            )

        if state.battle_id in self._processed_battle_ids:
            return False

        battle_results: dict[
            str,
            ProgressionResult,
        ] = {}

        account_player_ids = (
            state.account_player_ids
            if state.account_player_ids
            else tuple(state.players)
        )
        ratings_before = {
            player_id: self.profile_service.get_or_create(player_id).rating
            for player_id in account_player_ids
        }
        for player_id in account_player_ids:
            profile = self.profile_service.get_or_create(
                player_id
            )
            profile_progression_applied = applies_to_profile_progression(
                state.match_type
            )
            rating_before = profile.rating
            rank_before = rank_stage_for_rating(rating_before)
            peak_before = max(int(rating_before), int(profile.highest_rating))
            tier_before = int(profile.engagement_view()["current_tier"])

            opponent_id = next(
                (candidate for candidate in account_player_ids if candidate != player_id),
                None,
            )
            opponent_rating = (
                ratings_before[opponent_id]
                if opponent_id is not None
                else next((rating for candidate, rating in state.player_match_ratings.items() if candidate != player_id), rating_before)
            )

            if state.is_draw:
                rating_delta = trophy_delta(rating_before, opponent_rating, 0.5)
                xp_awarded = DRAW_XP
            elif state.winner_player_id == player_id:
                rating_delta = trophy_delta(rating_before, opponent_rating, 1.0)
                xp_awarded = WIN_XP
            else:
                rating_delta = trophy_delta(rating_before, opponent_rating, 0.0)
                xp_awarded = LOSS_XP

            if not state.ranked_eligible and state.match_type != "arena_ai":
                rating_delta = 0
            if state.match_type == "unranked_ai":
                xp_awarded = max(1, round(xp_awarded * AI_REWARD_RATIO))
            if not profile_progression_applied:
                rating_delta = 0
                xp_awarded = 0
            # Savaş Premium bu sezon açıksa deneyim ve kredi artar; kupa değişmez.
            battle_premium_applied = bool(
                profile_progression_applied and profile.battle_premium_active()
            )
            if battle_premium_applied:
                xp_awarded = battle_premium_amount(xp_awarded)

            if profile_progression_applied:
                rating_after = max(
                    arena_floor_for_rating(
                        max(rating_before, profile.highest_rating)
                    ),
                    rating_before + rating_delta,
                )
                self.profile_service.set_rating(
                    player_id,
                    rating_after,
                )
                updated = self.profile_service.add_experience(
                    player_id,
                    xp_awarded,
                )
            else:
                updated = profile
            summary = state.result_summary.get(player_id, {})
            circuit_actions = sum(
                1
                for event in state.events
                if event.data.get("player_id") == player_id
                and event.type == "module_placed"
            )
            won = state.winner_player_id == player_id
            if profile_progression_applied:
                updated = self.profile_service.record_battle_engagement(
                    player_id,
                    season_xp_awarded=xp_awarded,
                    damage_dealt=int(summary.get("damage_dealt", 0)),
                    circuit_actions=circuit_actions,
                    won=won,
                    modules_destroyed=self._opponent_modules_destroyed(
                        state,
                        player_id,
                    ),
                    core_power_uses=int(summary.get("core_power_uses", 0)),
                    battle_id=state.battle_id,
                    match_type=state.match_type,
                )
            tier_after = int(updated.engagement_view()["current_tier"])
            completed_at = (completed_at or datetime.now(timezone.utc)).astimezone(timezone.utc)
            weekly_period = weekly_cycle(completed_at)['id']
            if (
                updated.weekly_tournament_registered_period == weekly_period
                and contributes_to_weekly_tournament(state.match_type)
                and player_features_eligible(player_id)
                and self.weekly_active(completed_at)
            ):
                if updated.weekly_tournament_period != weekly_period:
                    updated.weekly_tournament_period = weekly_period
                    updated.weekly_tournament_matches = 0
                    updated.weekly_tournament_wins = 0
                    updated.weekly_tournament_trophies_earned = 0
                updated.weekly_tournament_matches += 1
                if won:
                    updated.weekly_tournament_wins += 1
                updated.weekly_tournament_trophies_earned += max(
                    0,
                    int(updated.rating) - int(rating_before),
                )
            team_tournament_points_awarded = 0
            if state.match_type == "team_tournament":
                # Dönem, sezonla aynı dört haftalık döngüdür (Pazartesi başlar).
                team_period = team_tournament_period_id(completed_at)
                if updated.team_tournament_period != team_period:
                    updated.team_tournament_period = team_period
                    updated.team_tournament_matches = 0
                    updated.team_tournament_wins = 0
                    updated.team_tournament_contribution_points = 0
                updated.team_tournament_matches += 1
                if won:
                    updated.team_tournament_wins += 1
                    team_tournament_points_awarded = 1
                    updated.team_tournament_contribution_points += 1
                if updated.team_tournament_week_period != weekly_period:
                    updated.team_tournament_week_period = weekly_period
                    updated.team_tournament_week_matches = 0
                updated.team_tournament_week_matches += 1
            circuit_credits_awarded = match_circuit_credit_reward(
                rank_before,
                won=won,
                draw=state.is_draw,
                match_type=state.match_type,
            )
            from .free_economy_rewards import match_currency
            circuit_credits_awarded,flux_shards_awarded,economy_reward = match_currency(
                updated,state,moment=completed_at,base_credits=circuit_credits_awarded,premium=battle_premium_applied)
            updated.circuit_credits += circuit_credits_awarded
            if profile_progression_applied:
                self._record_lifetime_stats(
                    updated,
                    state,
                    player_id,
                    summary,
                    won,
                )
            if tier_after > tier_before:
                updated.core_skill_points += tier_after - tier_before
            tier_advanced = (
                {
                    "event_id": (
                        f"{state.battle_id}:{player_id}:tier:{tier_after}"
                    ),
                    "season_id": state.season_id,
                    "tier_before": tier_before,
                    "tier_after": tier_after,
                }
                if tier_after > tier_before
                else None
            )
            chest_awarded = (
                self.meta_progression_service.award_battle_chest(
                    updated,
                    state.battle_id,
                    bool(
                        (state.ranked_eligible or state.match_type == "arena_ai")
                        and state.winner_player_id == player_id
                    ),
                )
                if profile_progression_applied
                else None
            )

            battle_results[player_id] = (
                ProgressionResult(
                    player_id=player_id,
                    rating_before=rating_before,
                    rating_after=updated.rating,
                    rating_delta=(
                        updated.rating
                        - rating_before
                    ),
                    circuit_credits_awarded=circuit_credits_awarded,
                    flux_shards_awarded=flux_shards_awarded,
                    economy_reward=economy_reward,
                    xp_awarded=xp_awarded,
                    level_after=updated.level,
                    experience_after=(
                        updated.experience
                    ),
                    season_xp_awarded=xp_awarded,
                    season_xp_after=updated.season_xp,
                    match_type=state.match_type,
                    match_label_tr=MATCH_LABELS_TR.get(
                        state.match_type,
                        state.match_type,
                    ),
                    ranked_eligible=state.ranked_eligible,
                    tier_before=tier_before,
                    tier_after=tier_after,
                    tier_advanced=tier_advanced,
                    rank_before=rank_before,
                    rank_after=rank_stage_for_rating(updated.rating),
                    chest_awarded=chest_awarded,
                    profile_progression_applied=profile_progression_applied,
                    # Bu maçla ilk kez açılan modüller (istemci pencereyle tanıtır).
                    newly_unlocked_module_ids=tuple(
                        module_id
                        for module_id in unlocked_module_ids(
                            max(peak_before, int(updated.rating)),
                            updated.legacy_module_unlocks,
                        )
                        if module_id not in unlocked_module_ids(
                            peak_before, updated.legacy_module_unlocks
                        )
                    ) if profile_progression_applied else (),
                    team_tournament_points_awarded=(
                        team_tournament_points_awarded
                    ),
                    team_tournament_points_after=(
                        updated.team_tournament_contribution_points
                    ),
                    battle_premium_applied=battle_premium_applied,
                )
            )

        self._processed_battle_ids.add(
            state.battle_id
        )
        self._results_by_battle_id[
            state.battle_id
        ] = battle_results
        return True

    @staticmethod
    def _opponent_modules_destroyed(state: BattleState, player_id: str) -> int:
        """Savaşta rakip tahtasında yok edilen modül sayısı (çekirdek hariç)."""
        destroyed = 0
        for event in state.events:
            if event.type != "module_destroyed":
                continue
            owner_id = str(event.data.get("player_id", ""))
            if not owner_id or owner_id == player_id:
                continue
            owner = state.players.get(owner_id)
            module = (
                owner.modules.get(str(event.data.get("module_id", "")))
                if owner is not None
                else None
            )
            if module is not None and module.definition.id == "core":
                continue
            destroyed += 1
        return destroyed

    @staticmethod
    def _record_lifetime_stats(
        updated,
        state: BattleState,
        player_id: str,
        summary: dict,
        won: bool,
    ) -> None:
        player = state.players[player_id]
        stats = updated.lifetime_stats
        stats["matches"] = stats.get("matches", 0) + 1
        if state.is_draw:
            stats["draws"] = stats.get("draws", 0) + 1
        elif won:
            stats["wins"] = stats.get("wins", 0) + 1
        else:
            stats["losses"] = stats.get("losses", 0) + 1
        stats["current_streak"] = (
            stats.get("current_streak", 0) + 1 if won else 0
        )
        stats["longest_streak"] = max(
            stats.get("longest_streak", 0),
            stats["current_streak"],
        )
        stats["peak_damage"] = max(
            stats.get("peak_damage", 0),
            int(summary.get("damage_dealt", 0)),
        )
        core_damage = 0
        for event in state.events:
            data = event.data
            if event.type != "module_damaged":
                continue
            if data.get("source_player_id") != player_id:
                continue
            target_player_id = str(data.get("player_id", ""))
            if not target_player_id or target_player_id == player_id:
                continue
            target_player = state.players.get(target_player_id)
            target_module = (
                target_player.modules.get(str(data.get("module_id", "")))
                if target_player is not None
                else None
            )
            if target_module is not None and target_module.definition.id == "core":
                core_damage += max(0, int(data.get("damage", 0)))
        stats["core_damage_dealt"] = (
            stats.get("core_damage_dealt", 0) + core_damage
        )
        stats["current_spent"] = (
            stats.get("current_spent", 0) + player.total_circuit_credits_spent
        )
        stats["core_power_uses"] = (
            stats.get("core_power_uses", 0) + player.core_power_uses
        )
        stats["deployments"] = stats.get("deployments", 0) + sum(
            1
            for module in player.modules.values()
            if module.definition.id != "core"
            and module.status.value in {"active", "destroyed"}
        )
        deck = (
            "|".join(sorted(player.battle_pool.module_definition_ids))
            if player.battle_pool
            else ""
        )
        if deck:
            usage = stats.setdefault("decks", {})
            usage[deck] = usage.get(deck, 0) + 1
        cores = stats.setdefault("cores", {})
        cores[player.core_type] = cores.get(player.core_type, 0) + 1

    def grant_ad_bonus(self, battle_id: str, player_id: str, *, now_iso: str, durable_result: dict | None = None) -> dict:
        """Reklam izlenince bu savaşın kredi ve deneyim ödülünü bir kez daha verir.

        Kupa ve takım puanı değişmez. Savaş başına bir kez; aynı istek yeniden
        gelirse ilk makbuz döner. Üretimde sonuç kalıcı katılımcı defterinden okunur.
        """
        profile = self.profile_service.get_or_create(player_id)
        existing = profile.ad_reward_receipts.get(battle_id)
        if existing is not None:
            return {**existing, "replayed": True}
        result = durable_result if durable_result is not None else self.player_result(battle_id, player_id)
        if result is None:
            raise PlayerProgressionError("Bu savaşın sonucu bulunamadı; reklam ödülü verilemez.")
        credits = max(0, int(result["circuit_credits_awarded"]))
        xp = max(0, int(result["xp_awarded"]))
        if not result["profile_progression_applied"] or (credits <= 0 and xp <= 0):
            raise PlayerProgressionError("Bu savaş türünde reklam ödülü yok.")
        tier_before = int(profile.engagement_view()["current_tier"])
        profile.circuit_credits += credits
        if xp:
            self.profile_service.add_experience(player_id, xp)
            profile.season_xp += xp
        tier_after = int(profile.engagement_view()["current_tier"])
        if tier_after > tier_before:
            profile.core_skill_points += tier_after - tier_before
        receipt = {
            "battle_id": battle_id,
            "circuit_credits": credits,
            "xp": xp,
            "tier_after": tier_after,
            "claimed_at": now_iso,
            "replayed": False,
        }
        profile.ad_reward_receipts[battle_id] = dict(receipt)
        while len(profile.ad_reward_receipts) > AD_REWARD_RECEIPT_LIMIT:
            profile.ad_reward_receipts.pop(next(iter(profile.ad_reward_receipts)))
        return receipt

    def battle_results(
        self,
        battle_id: str,
    ) -> dict[str, dict]:
        results = self._results_by_battle_id.get(
            battle_id,
            {},
        )
        return {
            player_id: result.to_dict()
            for player_id, result
            in results.items()
        }

    def player_result(
        self,
        battle_id: str,
        player_id: str,
    ) -> dict | None:
        result = self._results_by_battle_id.get(
            battle_id,
            {},
        ).get(player_id)

        return (
            result.to_dict()
            if result is not None
            else None
        )
