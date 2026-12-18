from __future__ import annotations

import calendar
from datetime import datetime, timedelta, timezone
import hashlib
from typing import Callable
from uuid import uuid4

from .catalog_migration import award_module_shards
from .game.catalog import BASIC_MODULE_DEFINITIONS
from .game.battle_pool import BattlePoolValidationError, validate_battle_pool
from .game.catalog_view import build_module_catalog_view
from .game.core_balance import core_signature
from .game.core_stats import core_max_hp
from .mastery_progress import has_reset_coupon
from .player_profile import CURRENT_SEASON_ID, OPERATOR_TITLE_STAGES, operator_title_view
from .premium_reward_recovery import wallet_snapshot
from .reward_definitions import freeze_chest, chest_contents, RewardDefinitionError
from .reward_delivery import (
    apply_fixed_contents, chest_available, public_chest, queue_chest, collect_chest,
    record_opened_premium_chest,
)


class MetaProgressionError(ValueError):
    pass


def current_most_used_decks(profile) -> list[dict]:
    """Show real matches with current decks; leave historical counters intact."""
    decks = []
    for key, count in sorted(profile.lifetime_stats.get("decks", {}).items(), key=lambda p: -p[1]):
        ids = key.split("|")
        try:
            validate_battle_pool(ids)
        except BattlePoolValidationError:
            continue
        if count > 0:
            decks.append({"module_ids": ids, "matches": count})
        if len(decks) == 3:
            break
    return decks


from .arena_canon import (
    ARENAS, ARENA_FLOOR_RATINGS, ARENA_MINIMUM_RATING_BY_INDEX, LEAGUE_FLOOR_RATING,
    MODULES, RANK_STAGES, arena_index_for_rating, rank_stage_for_rating,
    trophy_delta as trophy_delta,
    module_stats, unlocked_module_ids, unlocked_reward_module_ids,
    module_talent_options, unlock_stage_for_module,
    REWARD_SHARD_PERCENT_BY_RARITY,
)
from threading import RLock


MODULE_RARITY = {key: item["rarity"] for key, item in MODULES.items()}
from .season_module_releases import module_available

MODULE_CATALOG_VIEW = {item["id"]: item for item in build_module_catalog_view(include_scheduled=True)["modules"]}
MODULE_EFFECT_LINES = {
    module_id: tuple(item.get("effect_lines", ()))
    for module_id, item in MODULE_CATALOG_VIEW.items()
}
RARITY_UNLOCK_ARENA = {"common": 1, "rare": 1, "epic": 5, "legendary": 9}

# Modül/çekirdek ortak tablosu: kullanıcının Seviye.docx dosyası,25 Ekim2026.
# Enderlikler artık sabit çarpanla türetilemez; her satır açıkça tanımlıdır.
MODULE_UPGRADE_CREDIT_CURVES = {
    "common": (100, 200, 400, 600, 1000, 1500, 3000, 6000, 12000, 20000, 25000, 30000, 35000, 40000),
    "rare": (300, 500, 800, 1200, 1500, 3000, 5000, 10000, 20000, 30000, 40000, 45000, 50000, 55000),
    "epic": (600, 900, 1200, 2000, 3000, 6000, 8000, 16000, 25000, 40000, 50000, 60000, 65000, 70000),
    "legendary": (1200, 1800, 2400, 4000, 6000, 12000, 16000, 20000, 30000, 40000, 50000, 60000, 70000, 80000),
}
MODULE_UPGRADE_SHARD_CURVES = {
    "common": (2, 4, 10, 20, 40, 80, 160, 320, 480, 600, 720, 840, 960, 1200),
    "rare": (2, 4, 10, 20, 30, 60, 100, 150, 250, 400, 500, 600, 700, 800),
    "epic": (2, 2, 4, 8, 12, 20, 30, 40, 50, 75, 100, 125, 150, 200),
    "legendary": (1, 2, 4, 6, 10, 15, 20, 30, 40, 50, 60, 70, 80, 90),
}
MODULE_UPGRADE_FLUX_CURVES = {
    "legendary": (0, 0, 0, 0, 0, 0, 500, 1000, 1500, 2000, 2500, 4000, 6000, 10000),
}
MODULE_TALENT_RESET_COST_PER_SELECTION = 25


CORE_TYPES: tuple[dict, ...] = (
    {
        "id": "core_resonance",
        "name_tr": "Rezonans Çekirdeği",
        "role_tr": "Hasarlı çekirdeği 45 CAN onarır.",
        "rarity": "common",
        "unlock_arena": 1,
        "skills": (),
    },
    {
        "id": "core_guardian",
        "name_tr": "Muhafız Çekirdeği",
        "role_tr": "Savunma odaklı çekirdek prototipi.",
        "rarity": "rare",
        "unlock_arena": 3,
        "skills": (),
    },
    {
        "id": "core_overdrive",
        "name_tr": "Aşırı Yük Çekirdeği",
        "role_tr": "Saldırı temposu odaklı çekirdek prototipi.",
        "rarity": "rare",
        "unlock_arena": 5,
        "skills": (),
    },
    {
        "id": "core_disruptor",
        "name_tr": "Kesinti Çekirdeği",
        "role_tr": "Sabotaj odaklı çekirdek prototipi.",
        "rarity": "epic",
        "unlock_arena": 7,
        "skills": (),
    },
    {
        "id": "core_capacitor",
        "name_tr": "Kapasitör Çekirdeği",
        "role_tr": "Enerji ekonomisi odaklı çekirdek prototipi.",
        "rarity": "epic",
        "unlock_arena": 9,
        "skills": (),
    },
    {
        "id": "core_phoenix",
        "name_tr": "Anka Çekirdeği",
        "role_tr": "Kurtarma ve yeniden toparlanma prototipi.",
        "rarity": "legendary",
        "unlock_arena": 11,
        "skills": (),
    },
    {
        "id": "core_quantum",
        "name_tr": "Kuantum Çekirdeği",
        "role_tr": "Üst düzey taktik esneklik prototipi.",
        "rarity": "legendary",
        "unlock_arena": 12,
        "skills": (),
    },
)


from .game.core_balance import CORE_POWER_ROLES
from .game.core_talents_v5 import tree as core_skill_tree_v5,effective_settings as core_settings_v5,description as core_description_v5
CORE_TYPES = tuple({**core,"role_tr":CORE_POWER_ROLES[core['id']][1],"skills":core_skill_tree_v5(core['id'],core['rarity']),
    'name_tr':'Takviye Çekirdeği' if core['id']=='core_capacitor' else core['name_tr']}
    for core in CORE_TYPES)

CHEST_DEFINITIONS: dict[str, dict] = {
    "field_3h": {
        "id": "field_3h",
        "name_tr": "Bronz Sandık",
        "visual_tier": "bronze",
        "unlock_hours": 0,
        # Tek hediye sandığıdır: 8 saatte bir ücretsiz (Beta.72 tur 9).
        "claim_cooldown_hours": 8,
        "open_seconds": 1,
        "coins": (45, 75),
        "flux": (2, 4),
        # Credits and Flux are guaranteed. Module and Core pieces use separate
        # absolute rolls so the public probabilities match the actual receipt.
        # Çekirdek parçası şansı (13 Ekim 2026, kullanıcı kararı): Bronz %1,
        # Gümüş %3, Altın %5, Elmas %10. Şans çıkınca verilen parça sayısı
        # kademeyle artar (1, 2, 3, 5): şans değil, ödüldeki sayı büyütüldü.
        "shards": (1, 2),
        "shards_by_rarity": {"common": (1, 2)},
        "module_drop_chance": 0.35,
        "module_rarity_drop_odds": {"common": 0.35},
        "core_drop_chance": 0.01,
        "core_drop_shards": 1,
        "reward_odds": {"circuit_credits": 1.0, "flux_shards": 1.0, "module_shards": 0.35, "core_shards": 0.01},
        "allowed_rarities": ("common",),
        "rarity_odds": {
            "common": 1.0,
        },
    },
    "circuit_8h": {
        "id": "circuit_8h",
        "name_tr": "Gümüş Sandık",
        "visual_tier": "silver",
        "unlock_hours": 0,
        "claim_cooldown_hours": 8,
        "open_seconds": 1,
        "coins": (90, 145),
        "flux": (3, 6),
        "shards": (1, 3),
        "shards_by_rarity": {"common": (2, 3), "rare": (1, 2)},
        "module_drop_chance": 0.35,
        "module_rarity_drop_odds": {"common": 0.25, "rare": 0.10},
        "core_drop_chance": 0.03,
        "core_drop_shards": 2,
        "reward_odds": {"circuit_credits": 1.0, "flux_shards": 1.0, "module_shards": 0.35, "core_shards": 0.03},
        "allowed_rarities": ("common", "rare"),
        "rarity_odds": {
            # Absolute table: 25% common + 10% rare = 35% module drop.
            "common": 0.714285,
            "rare": 0.285715,
        },
    },
    "core_24h": {
        "id": "core_24h",
        "name_tr": "Altın Sandık",
        "visual_tier": "gold",
        "unlock_hours": 0,
        "claim_cooldown_hours": 16,
        "open_seconds": 1,
        "coins": (175, 280),
        "flux": (5, 9),
        "shards": (1, 4),
        "shards_by_rarity": {"common": (3, 4), "rare": (2, 3), "epic": (1, 2)},
        "module_drop_chance": 0.50,
        "module_rarity_drop_odds": {"common": 0.30, "rare": 0.15, "epic": 0.05},
        "core_drop_chance": 0.05,
        "core_drop_shards": 3,
        "reward_odds": {"circuit_credits": 1.0, "flux_shards": 1.0, "module_shards": 0.50, "core_shards": 0.05},
        "allowed_rarities": ("common", "rare", "epic"),
        "rarity_odds": {
            "common": 0.60,
            "rare": 0.30,
            "epic": 0.10,
        },
    },
    "diamond_24h": {
        "id": "diamond_24h",
        "name_tr": "Elmas Sandık",
        "visual_tier": "diamond",
        "unlock_hours": 0,
        "claim_cooldown_hours": 24,
        "open_seconds": 1,
        "coins": (320, 480),
        "flux": (10, 15),
        "shards": (1, 5),
        "shards_by_rarity": {
            "common": (4, 5),
            "rare": (3, 4),
            "epic": (2, 3),
            "legendary": (1, 1),
        },
        "module_drop_chance": 0.53,
        "module_rarity_drop_odds": {
            "common": 0.25,
            "rare": 0.15,
            "epic": 0.10,
            "legendary": 0.03,
        },
        "core_drop_chance": 0.10,
        "core_drop_shards": 5,
        "reward_odds": {"circuit_credits": 1.0, "flux_shards": 1.0, "module_shards": 0.53, "core_shards": 0.10},
        "allowed_rarities": ("common", "rare", "epic", "legendary"),
        "rarity_odds": {
            # Absolute table: 25/15/10/3 points inside a 53% module roll.
            "common": 0.471698,
            "rare": 0.283019,
            "epic": 0.188679,
            "legendary": 0.056604,
        },
    },
}

# Battle victories award lower-tier chests most often while keeping the higher
# tiers visible in ordinary play. Values are cumulative upper bounds.
BATTLE_CHEST_DROP_THRESHOLDS: tuple[tuple[float, str], ...] = (
    (0.03, "diamond_24h"),
    (0.12, "core_24h"),
    (0.35, "circuit_8h"),
    (1.00, "field_3h"),
)

# Beta.72 tur 9 (kullanıcı kararı): ücretsiz hediye olarak yalnız Bronz Sandık
# kalır. Diğer sandıklar savaşta kazanılır veya sandık mağazasından alınır.
GIFT_CHEST_ID = "field_3h"

# Sandık mağazası: her alım gerçek bir sandık açar. Her ay sunucunun belirlediği
# rastgele bir UTC gününde bütün sandıklar %40 indirimli. Fiyatlar 7 Ekim 2026'da
# kullanıcı kararıyla yükseltildi (önceki: 300 / 1000 Devre Kredisi, 250 / 1000 Akı).
STORE_CHEST_PRICES: dict[str, tuple[str, int]] = {
    "field_3h": ("circuit_credits", 1000),
    "circuit_8h": ("circuit_credits", 2000),
    "core_24h": ("flux_shards", 500),
    "diamond_24h": ("flux_shards", 1000),
}
# Günlük alım sınırı (7 Ekim 2026, kullanıcı kararı): her sandık türü bir UTC
# gününde en çok bu kadar satın alınır. 8 saatte bir verilen hediye Bronz Sandık
# ve savaşta kazanılan sandıklar sınıra girmez. Sayım mağaza makbuzlarından
# yapılır; ayrı sayaç tutulmadığı için kayıt biçimi değişmez.
STORE_CHEST_DAILY_LIMITS: dict[str, int] = {
    "field_3h": 5,
    "circuit_8h": 3,
    "core_24h": 2,
    "diamond_24h": 1,
}
STORE_SALE_DISCOUNT_PERCENT = 40
STORE_RECEIPT_LIMIT = 200


def chest_sale_day(year: int, month: int) -> int:
    """Ayın indirim günü: ay kimliğinden türetilir, bütün sunucularda aynıdır."""
    days = calendar.monthrange(year, month)[1]
    digest = hashlib.sha256(
        f"gridshard-chest-sale:{year:04d}-{month:02d}".encode("utf-8")
    ).hexdigest()
    return 1 + int(digest[:8], 16) % days


def chest_sale_active(now: datetime) -> bool:
    current = now.astimezone(timezone.utc)
    return current.day == chest_sale_day(current.year, current.month)


def store_chest_price(definition_id: str, now: datetime) -> tuple[str, int, int]:
    """(para birimi, bugünkü fiyat, liste fiyatı)."""
    currency, base = STORE_CHEST_PRICES[definition_id]
    if chest_sale_active(now):
        return currency, int(round(base * (100 - STORE_SALE_DISCOUNT_PERCENT) / 100)), base
    return currency, base, base


def store_chest_purchases_today(profile, definition_id: str, now: datetime) -> int:
    """Oyuncunun bu UTC gününde mağazadan aldığı sandık sayısı (makbuzlardan)."""
    day = now.astimezone(timezone.utc).date().isoformat()
    return sum(
        1
        for receipt in profile.shop_receipts.values()
        if receipt.get("store_chest_id") == definition_id
        and str(receipt.get("purchased_at", ""))[:10] == day
    )


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def arena_floor_for_rating(rating: int) -> int:
    """Kupanın düşemeyeceği taban: bulunulan arenanın başı; liglerde lig tabanı."""
    rating = max(0, int(rating))
    if rating >= LEAGUE_FLOOR_RATING:
        return LEAGUE_FLOOR_RATING
    return ARENA_FLOOR_RATINGS[arena_index_for_rating(rating) - 1]


def core_unlock_rating(core_type: dict) -> int:
    """Çekirdeğin açıldığı arenanın giriş kupası."""
    return ARENA_MINIMUM_RATING_BY_INDEX[int(core_type["unlock_arena"])]


def rarity_upgrade_cost(rarity: str, upgrade_counter: int) -> dict:
    """One authoritative level price; shards belong to the upgraded item."""
    index = min(13, max(0, int(upgrade_counter)))
    return {
        "circuit_credits": MODULE_UPGRADE_CREDIT_CURVES[rarity][index],
        "shards": MODULE_UPGRADE_SHARD_CURVES[rarity][index],
        "flux_shards": MODULE_UPGRADE_FLUX_CURVES.get(rarity, (0,) * 14)[index],
    }


def module_upgrade_cost(module_definition_id: str, current_level: int) -> dict:
    return {
        "next_level": max(0, int(current_level)) + 1,
        **rarity_upgrade_cost(MODULE_RARITY.get(module_definition_id, "common"), current_level),
    }


def _hash_unit(seed: str) -> float:
    value = int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:13], 16)
    return value / float(0xFFFFFFFFFFFFF)


def _hash_range(seed: str, low: int, high: int) -> int:
    if high <= low:
        return low
    return low + int(_hash_unit(seed) * ((high - low) + 1)) % ((high - low) + 1)


def _module_shard_range(definition: dict, rarity: str) -> tuple[int, int]:
    """Return a tier-aware piece range, with fewer pieces for rarer modules."""
    ranges = definition.get("shards_by_rarity", {})
    selected = ranges.get(rarity, definition.get("shards", (0, 0)))
    return int(selected[0]), int(selected[1])


def _rarity_from_roll(odds: dict[str, float], roll: float) -> str:
    cursor = 0.0
    for rarity in ("legendary", "epic", "rare", "common"):
        cursor += float(odds.get(rarity, 0.0))
        if roll <= cursor:
            return rarity
    return "common"


def _module_ids_for_rarity(rarity: str, eligible_ids) -> list[str]:
    return [
        module_id
        for module_id in eligible_ids
        if MODULE_RARITY.get(module_id, "common") == rarity
    ]


def _select_reward_module(
    profile,
    seed: str,
    *,
    rarity: str | None = None,
    preferred_ids=(),
) -> tuple[str, str]:
    """Select one reward module without ever leaving the peak unlock pool."""
    eligible = unlocked_reward_module_ids(
        profile.rating,
        profile.highest_rating,
        preferred_ids,
        getattr(profile, "legacy_module_unlocks", ()),
    )
    candidates = _module_ids_for_rarity(rarity, eligible) if rarity else list(eligible)
    if not candidates:
        candidates = list(eligible)
    if rarity:
        module_id = candidates[_hash_range(seed, 0, len(candidates) - 1)]
        return module_id, MODULE_RARITY.get(module_id, "common")
    # Hedefsiz ödül: açık her modül enderlik ağırlığıyla çekilir, ender kart
    # daha seyrek gelir (ölçüt deste değil, enderlik ve açık olmak).
    weights = [
        REWARD_SHARD_PERCENT_BY_RARITY.get(MODULE_RARITY.get(module_id, "common"), 100)
        for module_id in candidates
    ]
    ticket = _hash_range(seed, 0, sum(weights) - 1)
    for module_id, weight in zip(candidates, weights):
        if ticket < weight:
            break
        ticket -= weight
    return module_id, MODULE_RARITY.get(module_id, "common")


def _aggregate_chest_rewards(receipts: list[dict]) -> dict:
    """Combine a bulk opening into one server-authored reward summary."""
    circuit_credits = 0
    flux_shards = 0
    universal_module_shards = 0
    module_rewards: dict[str, dict] = {}
    core_rewards: dict[str, dict] = {}
    for receipt in receipts:
        rewards = dict(receipt.get("rewards") or {})
        circuit_credits += max(0, int(rewards.get("circuit_credits", 0)))
        flux_shards += max(0, int(rewards.get("flux_shards", 0)))
        universal_module_shards += max(0, int(rewards.get("universal_module_shards", 0)))

        module_amount = max(0, int(rewards.get("module_shards", 0)))
        module_id = str(rewards.get("module_definition_id") or "")
        if module_amount and module_id:
            entry = module_rewards.setdefault(module_id, {
                "module_definition_id": module_id,
                "module_rarity": str(rewards.get("module_rarity") or "common"),
                "module_shards": 0,
            })
            entry["module_shards"] += module_amount

        core_amount = max(0, int(rewards.get("core_shards", 0)))
        core_type_id = str(rewards.get("core_type_id") or "")
        if core_amount and core_type_id:
            entry = core_rewards.setdefault(core_type_id, {
                "core_type_id": core_type_id,
                "core_shards": 0,
            })
            entry["core_shards"] += core_amount

    return {
        "circuit_credits": circuit_credits,
        "flux_shards": flux_shards,
        "universal_module_shards": universal_module_shards,
        "module_shards": sum(item["module_shards"] for item in module_rewards.values()),
        "core_shards": sum(item["core_shards"] for item in core_rewards.values()),
        "module_rewards": list(module_rewards.values()),
        "core_rewards": list(core_rewards.values()),
    }


def unlocked_core_type_ids(profile) -> tuple[str, ...]:
    peak = max(int(profile.highest_rating), int(profile.rating))
    return tuple(
        core["id"]
        for core in CORE_TYPES
        if peak >= core_unlock_rating(core)
    )


def core_reward_type_id(profile, seed: str) -> str:
    unlocked = unlocked_core_type_ids(profile)
    return unlocked[_hash_range(f"{seed}:core-type", 0, len(unlocked) - 1)]


class MetaProgressionService:
    def __init__(self, now_func: Callable[[], datetime] = utc_now):
        self._now_func = now_func
        self._lock = RLock()

    def arena_path(self, profile) -> list[dict]:
        peak = max(profile.rating, profile.highest_rating)
        core_unlocks = {int(core["unlock_arena"]): core for core in CORE_TYPES}
        return [
            {**arena, "unlocked": peak >= arena["minimum_rating"],
             "core_unlock": {key: value for key, value in core_unlocks[arena["index"]].items() if key != "skills"} if arena["index"] in core_unlocks else None,
             "nodes": [{**node, "rewards": self._arena_reward_preview(profile, node),
                        "claimed": node["id"] in profile.arena_reward_claims,
                        "claimable": peak >= node["trophies"] and node["id"] not in profile.arena_reward_claims}
                       for node in arena["nodes"]]}
            for arena in ARENAS
        ]

    def _arena_reward_preview(self, profile, node: dict) -> dict:
        rewards = dict(node.get("rewards", {}))
        shard_count = int(rewards.get("module_shards", 0))
        if shard_count:
            module_id = rewards.get("module_shard_target")
            if not module_id:
                module_id, _ = _select_reward_module(
                    profile,
                    f"{profile.player_id}:{node['id']}:module",
                )
            rewards["module_definition_id"] = module_id
        if "core_shards" in rewards:
            rewards["core_type_id"] = core_reward_type_id(profile, node["id"])
        return rewards

    def claim_arena_reward(self, profile, node_id: str) -> dict:
        with self._lock:
            node = next(
                (
                    node
                    for stage in (*ARENAS, *RANK_STAGES)
                    for node in stage.get("nodes", ())
                    if node["id"] == node_id
                ),
                None,
            )
            if node is None:
                raise MetaProgressionError("Arena ödülü bulunamadı.")
            if node_id in profile.arena_reward_claims:
                return {"node_id": node_id, "replayed": True}
            if max(profile.rating, profile.highest_rating) < node["trophies"]:
                raise MetaProgressionError("Bu ödülün kupa eşiğine henüz ulaşmadın.")
            rewards = dict(node["rewards"])
            profile.circuit_credits += rewards.get("circuit_credits", 0)
            profile.flux_shards += rewards.get("flux_shards", 0)
            # Lig sandıkları ve GRIDSHARD Sandığı evrensel parça verir.
            profile.universal_module_shards += max(0, int(rewards.get("universal_module_shards", 0)))
            core_count = int(rewards.get("core_shards", 0))
            # Arena finish rewards and league chests carry core fragments;
            # every receipt keeps a stable identity for older clients.
            core_type_id = core_reward_type_id(profile, node_id)
            self.award_core_pieces(profile, core_count, node_id)
            shard_rewards = {}
            shard_target = rewards.get("module_shard_target") or rewards.get("module_id")
            if shard_target:
                shard_rewards[shard_target] = (
                    int(rewards.get("module_shards", 0))
                    if rewards.get("module_shard_target")
                    else 2
                )
            generic_shard_count = 0 if rewards.get("module_shard_target") else int(rewards.get("module_shards", 0))
            if generic_shard_count:
                module_id, _ = _select_reward_module(
                    profile,
                    f"{profile.player_id}:{node_id}:module",
                )
                shard_rewards[module_id] = generic_shard_count
            for module_id, amount in shard_rewards.items():
                award_module_shards(profile, module_id, amount)
            module_definition_id = next(iter(shard_rewards), None)
            if module_definition_id:
                rewards["module_definition_id"] = module_definition_id
            if core_type_id:
                rewards["core_type_id"] = core_type_id
            # GRIDSHARD Sandığı: kozmetikleri yalnız bu durak açar.
            for field_name, attribute in (
                ("avatar_id", "unlocked_avatar_ids"),
                ("avatar_frame_id", "unlocked_avatar_frame_ids"),
                ("profile_background_id", "unlocked_profile_background_ids"),
                ("emoji_id", "unlocked_battle_emoji_ids"),
            ):
                cosmetic_id = rewards.get(field_name)
                if cosmetic_id:
                    setattr(profile, attribute, tuple(
                        dict.fromkeys((*getattr(profile, attribute), cosmetic_id))
                    ))
            if rewards.get("chest_id"):
                definition = CHEST_DEFINITIONS[rewards["chest_id"]]
                now = self._now_func()
                queue_chest(profile, {"chest_id": f"arena-{uuid4().hex}", "definition_id": definition["id"],
                    "name_tr": definition["name_tr"], "source": node_id, "source_battle_id": None,
                    "awarded_at": iso_utc(now), "unlocks_at": iso_utc(now)},
                    message_id=f"arena-chest:{node_id}", title="Lig yolu sandığı")
            profile.arena_reward_claims = (*profile.arena_reward_claims, node_id)
            return {
                "node_id": node_id,
                "rewards": rewards,
                "module_shards": shard_rewards,
                "module_definition_id": module_definition_id,
                "core_type_id": core_type_id,
            }

    def claim_operator_title_reward(self, profile, title_id: str) -> dict:
        """Award an attained title once; the caller persists the profile atomically."""
        with self._lock:
            stage = next((item for item in OPERATOR_TITLE_STAGES if item["id"] == title_id), None)
            reward = int(stage["reward_circuit_credits"]) if stage else 0
            if reward <= 0:
                raise MetaProgressionError("Unvan ödülü bulunamadı.")
            if title_id in profile.operator_title_claims:
                return {"title_id": title_id, "replayed": True}
            titles = operator_title_view(max(profile.rating, profile.highest_rating), int(profile.lifetime_stats.get("wins", 0)), profile.operator_title_claims)
            if not any(item["id"] == title_id and item["reached"] for item in titles["stages"]):
                raise MetaProgressionError("Bu unvana henüz ulaşmadın.")
            profile.circuit_credits += reward
            profile.operator_title_claims = (*profile.operator_title_claims, title_id)
            return {"title_id": title_id, "title_tr": stage["title_tr"], "rewards": {"circuit_credits": reward}}

    def view(self, profile) -> dict:
        from .catalog_migration import migrate_profile_roster
        migrate_profile_roster(profile)
        current_rank = rank_stage_for_rating(profile.rating)
        profile.highest_rating = max(profile.highest_rating, profile.rating)
        now = self._now_func()
        return {
            "statistics": {
                **profile.lifetime_stats,
                "current_trophies": profile.rating,
                "highest_trophies": max(profile.rating, profile.highest_rating),
                "rank": current_rank["name_tr"],
                "unlocked_modules": len(unlocked_module_ids(profile.highest_rating, profile.legacy_module_unlocks)),
                "upgraded_modules": sum(v > 0 for v in profile.module_upgrade_levels.values()),
                "highest_module_level": 1 + max(profile.module_upgrade_levels.values(), default=0),
                "unlocked_cores": sum(profile.highest_rating >= core_unlock_rating(c) for c in CORE_TYPES),
                "opened_chests": len(profile.chest_receipts) + len(profile.shop_receipts),
                "most_used_decks": current_most_used_decks(profile),
            },
            "season_id": profile.active_meta_season_id,
            "rank": current_rank,
            "rank_stages": [
                {
                    **stage,
                    "nodes": [
                        {
                            **node,
                            "rewards": self._arena_reward_preview(profile, node),
                            "claimed": node["id"] in profile.arena_reward_claims,
                            "claimable": (
                                max(profile.rating, profile.highest_rating) >= node["trophies"]
                                and node["id"] not in profile.arena_reward_claims
                            ),
                        }
                        for node in stage.get("nodes", ())
                    ],
                }
                for stage in RANK_STAGES
            ],
            "arena_floor": arena_floor_for_rating(profile.rating),
            "coins": profile.circuit_credits,  # compatibility only
            "arena_path": self.arena_path(profile),
            "highest_rating": profile.highest_rating,
            "flux_shards": profile.flux_shards,
            "circuit_credits": profile.circuit_credits,
            "core_shards": profile.core_shards,
            "universal_module_shards": profile.universal_module_shards,
            "module_collection": [
                self._module_view(profile, module_id, current_rank)
                for module_id in MODULES if module_available(module_id, now)
            ],
            "chests": {
                "slots": [public_chest(item) for item in profile.chest_slots if chest_available(profile, item)],
                "inventory": self._owned_chest_inventory_view(profile, now),
                "definitions": [
                    self._gift_chest_definition_view(profile, definition, now)
                    for definition in CHEST_DEFINITIONS.values()
                ],
                "server_time": iso_utc(now),
            },
            "shop": {
                "chest_store": self._chest_store_view(profile, now),
            },
            "cores": {
                "selected_core_type": profile.selected_core_type,
                "skill_points": profile.core_skill_points,
                "ranked_normalized": False,
                "competitive_power_enabled": True,
                "types": [self._core_view(profile, item, current_rank) for item in CORE_TYPES],
            },
            "season_archives": [dict(item) for item in profile.season_archives],
            "economy_separation": {
                "module_upgrades": "circuit_credits_and_module_shards",
                "module_talents_and_cores": "circuit_credits_and_flux_shards",
                "ranked_normalized": False,
            },
        }

    def _chest_store_view(self, profile, now: datetime) -> dict:
        sale = chest_sale_active(now)
        tomorrow = (now.astimezone(timezone.utc) + timedelta(days=1)).replace(
            hour=0, minute=0, second=0, microsecond=0,
        )
        items = []
        for definition_id in STORE_CHEST_PRICES:
            definition = CHEST_DEFINITIONS[definition_id]
            currency, cost, base_cost = store_chest_price(definition_id, now)
            daily_limit = STORE_CHEST_DAILY_LIMITS[definition_id]
            purchased_today = store_chest_purchases_today(profile, definition_id, now)
            items.append({
                "definition_id": definition_id,
                "name_tr": definition["name_tr"],
                "tier": definition["visual_tier"],
                "currency": currency,
                "cost": cost,
                "base_cost": base_cost,
                "affordable": int(getattr(profile, currency)) >= cost,
                "daily_limit": daily_limit,
                "purchased_today": purchased_today,
                "remaining_today": max(0, daily_limit - purchased_today),
                "reward_preview": {
                    "circuit_credits": list(definition["coins"]),
                    "flux_shards": list(definition["flux"]),
                    "module_shards": list(definition["shards"]),
                },
                "module_drop_chance": definition["module_drop_chance"],
                "core_drop_chance": definition.get("core_drop_chance", 0.0),
                "core_drop_shards": int(definition.get("core_drop_shards", 1)),
                "rarity_odds": dict(definition["rarity_odds"]),
                # Mağazada satın almadan önce gösterilen olasılık tablosu
                # (Google Play ödeme politikası): enderliğe göre mutlak
                # olasılık ve o enderlikte çıkan parça aralığı.
                "module_rarity_drop_odds": dict(definition["module_rarity_drop_odds"]),
                "shards_by_rarity": {
                    rarity: list(amounts)
                    for rarity, amounts in definition["shards_by_rarity"].items()
                },
            })
        return {
            # İndirimin hangi gün olduğu önceden yayınlanmaz; yalnız bugün görünür.
            "sale_active": sale,
            "discount_percent": STORE_SALE_DISCOUNT_PERCENT,
            "sale_ends_at": iso_utc(tomorrow) if sale else None,
            # Günlük alım hakları UTC gün dönümünde yenilenir.
            "limit_resets_at": iso_utc(tomorrow),
            "items": items,
        }

    def _owned_chest_inventory_view(self, profile, now: datetime) -> list[dict]:
        inventory: list[dict] = []
        for definition in CHEST_DEFINITIONS.values():
            owned = [
                chest
                for chest in profile.chest_slots
                if str(chest.get("definition_id")) == str(definition["id"])
                and chest_available(profile, chest)
            ]
            openable = []
            locked_until: list[datetime] = []
            for chest in owned:
                try:
                    unlocks_at = parse_utc(str(chest.get("unlocks_at", "")))
                except (TypeError, ValueError):
                    # Old entries without a valid timer remain usable.
                    unlocks_at = now
                if unlocks_at <= now:
                    openable.append(chest)
                else:
                    locked_until.append(unlocks_at)
            inventory.append({
                "definition_id": definition["id"],
                "name_tr": definition["name_tr"],
                "visual_tier": definition["visual_tier"],
                "count": len(owned),
                "openable_count": len(openable),
                "locked_count": len(owned) - len(openable),
                "next_unlock_at": (
                    iso_utc(min(locked_until)) if locked_until else None
                ),
            })
        return inventory

    def _gift_chest_definition_view(self, profile, definition: dict, now: datetime) -> dict:
        """Expose a deterministic server countdown for each free chest.

        Gift chests are opened immediately, so the only gate is the per-tier
        claim cooldown.  Keeping the timestamp in the API lets the client
        render a countdown without relying on a local clock or a stale daily
        reset flag.
        """
        if definition["id"] != GIFT_CHEST_ID:
            return {
                **definition,
                "rarity_odds": dict(definition["rarity_odds"]),
                "gift": False,
                "claim_available": False,
                "next_claim_at": None,
                "claim_remaining_seconds": 0,
            }
        latest = max(
            (
                receipt
                for receipt in profile.gift_chest_claim_receipts.values()
                if str(receipt.get("definition_id")) == str(definition["id"])
                and receipt.get("claimed_at")
            ),
            key=lambda receipt: receipt.get("claimed_at", ""),
            default=None,
        )
        cooldown = timedelta(hours=float(definition.get("claim_cooldown_hours", 0)))
        next_claim_at = None
        remaining = 0
        if latest is not None:
            try:
                next_moment = parse_utc(str(latest["claimed_at"])) + cooldown
                if next_moment > now:
                    next_claim_at = iso_utc(next_moment)
                    remaining = max(1, int((next_moment - now).total_seconds()))
            except (KeyError, TypeError, ValueError):
                # A legacy receipt without a parseable timestamp is treated as
                # available instead of wedging the shop forever.
                pass
        return {
            **definition,
            "rarity_odds": dict(definition["rarity_odds"]),
            "gift": True,
            "claim_available": remaining <= 0,
            "next_claim_at": next_claim_at,
            "claim_remaining_seconds": remaining,
        }

    def _module_view(self, profile, module_id: str, current_rank: dict) -> dict:
        reselection=profile.retired_rules_archive.get('module_v7_reselection',{}).get(module_id,{})
        definition = BASIC_MODULE_DEFINITIONS[module_id]
        rarity = MODULE_RARITY.get(module_id, "common")
        unlock_arena = MODULES[module_id]["unlock_arena"]
        unlock_stage = unlock_stage_for_module(module_id)
        level = int(profile.module_upgrade_levels.get(module_id, 0))
        selected_talent_count = len(profile.module_talents.get(module_id, {}))
        return {
            "definition_id": module_id,
            **({'acquisition': dict(MODULES[module_id]['acquisition'])}
               if 'acquisition' in MODULES[module_id] else {}),
            "name_tr": definition.name_tr,
            "category": MODULES[module_id]["category"],
            "rarity": rarity,
            "unlock_arena": unlock_arena,
            "unlock_trophies": MODULES[module_id]["unlock_trophies"],
            # unlock_arena 12'den büyükse modül bir lige girişte açılır.
            "unlock_stage_id": unlock_stage["id"],
            "unlock_stage_kind": "arena" if unlock_stage["kind"] == "arena" else "league",
            "unlock_stage_name_tr": unlock_stage.get("league_name_tr") or unlock_stage["name_tr"],
            "unlock_stage_name_en": unlock_stage.get("league_name_en") or "",
            "unlocked": (
                max(profile.highest_rating, profile.rating) >= MODULES[module_id]["unlock_trophies"]
                or (module_id in profile.legacy_module_unlocks and 'source_release' not in MODULES[module_id])
            ),
            "level": level,
            "shards": int(profile.module_shards.get(module_id, 0)),
            "next_upgrade_cost": module_upgrade_cost(module_id, level) if level < 14 else None,
            "max_level": 15,
            "current_cost": MODULES[module_id]["current_cost"],
            "description_tr": definition.description_tr,
            "rarity_signature": definition.signature_mechanic,
            "strategic_role": definition.strategic_role,
            "effect_lines": list(MODULE_EFFECT_LINES.get(module_id, ())),
            # İngilizce arayüz bu alanları kullanır; yoksa istemci sözlükten çevirir.
            "description_en": MODULE_CATALOG_VIEW.get(module_id, {}).get("description_en", ""),
            "strategic_role_en": MODULE_CATALOG_VIEW.get(module_id, {}).get("strategic_role_en", ""),
            "effect_lines_en": list(MODULE_CATALOG_VIEW.get(module_id, {}).get("effect_lines_en", ())),
            "strong_against": list(definition.strong_against),
            "weak_against": list(definition.weak_against),
            "synergy_with": list(definition.synergy_with),
            "signature_mechanic": definition.signature_mechanic,
            "telegraph_tr": definition.telegraph_tr,
            "counterplay_tr": definition.counterplay_tr,
            "stats": module_stats(definition, level, profile.module_talents.get(module_id)),
            "next_stats": module_stats(definition, level + 1, profile.module_talents.get(module_id)) if level < 14 else None,
            "talents": [{**node, **({'circuit_credits_cost':0,'flux_cost':0,'transition_free':True} if node['tier'] in reselection.get('free_tiers',[]) else {}), "selected": profile.module_talents.get(module_id, {}).get(node["tier"])} for node in module_talent_options(module_id)],
            "talent_levels": {"common": [5, 8, 11, 14], "rare": [6, 9, 12, 15], "epic": [7, 10, 13, 15], "legendary": [8, 11, 14, 15]}[rarity],
            "selected_talent_count": selected_talent_count,
            "talent_reset_cost_flux": 0 if reselection.get('available') or has_reset_coupon(profile)
                else selected_talent_count * MODULE_TALENT_RESET_COST_PER_SELECTION,
            "talent_reset_coupon": has_reset_coupon(profile),
            "talent_transition_reselection":bool(reselection.get('available')),
            "ranked_normalized": False,
        }

    def _core_view(self, profile, core_type, current_rank):
        unlocked=max(profile.highest_rating,profile.rating)>=core_unlock_rating(core_type)
        level=max(0,min(14,profile.core_upgrade_levels.get(core_type['id'],0)))
        signature=core_signature(core_type['id'])
        selected=set(profile.core_skills.get(core_type['id'],()))
        cfg=core_settings_v5(core_type['id'],selected);hp_multiplier=cfg['hp_multiplier']
        power_values=dict(cfg)
        if 'damage' in power_values:power_values['damage']=round(power_values['damage']*1.04**level,2)
        return {**{k:v for k,v in core_type.items() if k!='skills'},'unlocked':unlocked,
            'selected':profile.selected_core_type==core_type['id'],'level':level+1,
            'shards':profile.core_shards_by_type.get(core_type['id'],0),'legacy_shards':profile.core_shards,
            'max_hp':round(core_max_hp(level+1)*hp_multiplier),'next_stats':{'max_hp':round(core_max_hp(level+2)*hp_multiplier)} if level<14 else None,
            'signature_id':signature['signature_id'],'signature_name_tr':signature['name_tr'],
            'role_tr':core_description_v5(core_type['id'],selected,level+1),
            'role_en':core_description_v5(core_type['id'],selected,level+1,True),
            'signature_mechanic':core_description_v5(core_type['id'],selected,level+1),
            'signature_mechanic_en':core_description_v5(core_type['id'],selected,level+1,True),
            'telegraph_tr':signature['telegraph_tr'],
            'counterplay_tr':f"Güç kullanımından sonraki {35*cfg['charge_multiplier']:g} saniyelik dolum penceresinde karşılık ver.",
            'targeting':'automatic','first_charge_seconds':round(20*cfg['charge_multiplier'],2),
            'recharge_seconds':round(35*cfg['charge_multiplier'],2),'power_values':power_values,
            'next_upgrade_cost':rarity_upgrade_cost(core_type['rarity'],level) if level<14 else None,
            'skills':[{**skill,'learned':skill['id'] in selected,
                'tier_selected':any(choice.startswith(skill['tier']+'_') for choice in selected)} for skill in core_type['skills']],
            'ranked_normalized':False}

    def upgrade_core(self, profile, core_id: str, request_id: str) -> dict:
        with self._lock:
            previous = profile.core_receipts.get(request_id)
            if previous:
                if previous.get("core_type_id") != core_id or previous.get("operation") != "upgrade":
                    raise MetaProgressionError("Talep kimliği farklı bir işleme ait.")
                return dict(previous)
            if not request_id.strip():
                raise MetaProgressionError("Talep kimliği zorunludur.")
            core = next((c for c in self.view(profile)["cores"]["types"] if c["id"] == core_id), None)
            if not core or not core["unlocked"]:
                raise MetaProgressionError("Çekirdek henüz açılmadı.")
            cost = core["next_upgrade_cost"]
            if not cost:
                raise MetaProgressionError("Çekirdek azami seviyede.")
            owned = profile.core_shards_by_type.get(core_id, 0)
            if owned < 0:
                raise MetaProgressionError("Bu çekirdek parçasının iade açığını oynayarak kapatmalısın.")
            if (profile.circuit_credits < cost["circuit_credits"]
                    or profile.flux_shards < cost["flux_shards"]
                    or owned + max(0, profile.core_shards) < cost["shards"]):
                raise MetaProgressionError(
                    f"Gerekli: {cost['circuit_credits']} Devre Kredisi, "
                    f"{cost['shards']} çekirdek parçası ve {cost['flux_shards']} Akı."
                )
            profile.circuit_credits -= cost["circuit_credits"]
            profile.flux_shards -= cost["flux_shards"]
            used = min(owned, cost["shards"])
            profile.core_shards_by_type[core_id] = owned - used
            profile.core_shards -= cost["shards"] - used  # Preserve spendability of legacy generic pieces.
            profile.core_upgrade_levels[core_id] = core["level"]
            receipt = {
                "request_id": request_id, "operation": "upgrade", "core_type_id": core_id,
                "level": core["level"] + 1,
                "circuit_credits_spent": cost["circuit_credits"],
                "flux_shards_spent": cost["flux_shards"], "shards_spent": cost["shards"],
                "core_shards_spent": used, "legacy_core_shards_spent": cost["shards"] - used,
            }
            profile.core_receipts[request_id] = receipt
            return dict(receipt)

    def choose_module_talent(self, profile, module_id: str, tier: str, choice: str, request_id: str) -> dict:
        with self._lock:
            from .catalog_migration import migrate_profile_roster
            migrate_profile_roster(profile)
            if not request_id.strip() or module_id not in MODULES:
                raise MetaProgressionError("Geçersiz yetenek isteği.")
            previous = profile.module_upgrade_receipts.get(request_id)
            if previous:
                if (previous.get("module_definition_id"), previous.get("tier"), previous.get("choice")) != (module_id, tier, choice):
                    raise MetaProgressionError("Talep kimliği farklı bir işleme ait.")
                return dict(previous)
            node = next((n for n in module_talent_options(module_id) if n["tier"] == tier), None)
            if not node or choice not in {c["id"] for c in node["choices"]}:
                raise MetaProgressionError("Yetenek bulunamadı.")
            reselection=profile.retired_rules_archive.get('module_v7_reselection',{}).get(module_id,{})
            transition_free=tier in reselection.get('free_tiers',[])
            if transition_free:node={**node,'circuit_credits_cost':0,'flux_cost':0}
            if module_id not in unlocked_module_ids(max(profile.highest_rating, profile.rating), profile.legacy_module_unlocks) or profile.module_upgrade_levels.get(module_id, 0) + 1 < node["level"]:
                raise MetaProgressionError("Gerekli modül seviyesine ulaşılmadı.")
            choices = profile.module_talents.get(module_id, {})
            if tier in choices:
                raise MetaProgressionError("Bu eşikte zaten bir uzmanlık seçildi.")
            if profile.circuit_credits < node["circuit_credits_cost"]:
                raise MetaProgressionError("Yetenek için Devre Kredisi yetersiz.")
            if profile.flux_shards < node["flux_cost"]:
                raise MetaProgressionError("Yetenek için Akı yetersiz.")
            profile.circuit_credits -= node["circuit_credits_cost"]
            profile.flux_shards -= node["flux_cost"]
            choices = profile.module_talents.setdefault(module_id, {})
            choices[tier] = choice
            if transition_free:reselection['free_tiers'].remove(tier)
            receipt = {"request_id": request_id, "module_definition_id": module_id, "tier": tier, "choice": choice,
                       "circuit_credits_spent":node['circuit_credits_cost'],"flux_shards_spent":node['flux_cost'],
                       "talent_ruleset":"modules_v7","transition_free":transition_free}
            profile.module_upgrade_receipts[request_id] = receipt
            return dict(receipt)

    def reset_module_talents(self, profile, module_id: str, request_id: str) -> dict:
        with self._lock:
            from .catalog_migration import migrate_profile_roster
            migrate_profile_roster(profile)
            clean_request_id = request_id.strip()
            if not clean_request_id or module_id not in MODULES or not module_available(module_id, self._now_func()):
                raise MetaProgressionError("Geçersiz yetenek sıfırlama isteği.")
            previous = profile.module_upgrade_receipts.get(clean_request_id)
            if previous:
                if (
                    previous.get("operation") != "talent_reset"
                    or previous.get("module_definition_id") != module_id
                ):
                    raise MetaProgressionError("Talep kimliği farklı bir işleme ait.")
                return dict(previous)

            selected = dict(profile.module_talents.get(module_id, {}))
            if not selected:
                raise MetaProgressionError("Bu modülde sıfırlanacak yetenek yok.")
            reselection=profile.retired_rules_archive.get('module_v7_reselection',{}).get(module_id,{})
            free=bool(reselection.get('available'))
            coupon = not free and has_reset_coupon(profile)
            reset_cost = 0 if free or coupon else len(selected) * MODULE_TALENT_RESET_COST_PER_SELECTION
            if profile.flux_shards < reset_cost:
                raise MetaProgressionError(
                    f"Yetenekleri sıfırlamak için {reset_cost} Akı gerekli."
                )

            profile.flux_shards -= reset_cost
            profile.module_talents.pop(module_id, None)
            if free:
                reselection['available']=False;reselection['free_tiers']=list(reselection['paid_tiers'])
            if coupon:
                profile.mastery_state["reset_coupon_used_by"] = clean_request_id
            receipt = {
                "request_id": clean_request_id,
                "operation": "talent_reset",
                "module_definition_id": module_id,
                "reset_selection_count": len(selected),
                "flux_shards_spent": reset_cost,
                "transition_free":free,
            }
            if coupon:
                receipt["reset_coupon_used"] = True
            profile.module_upgrade_receipts[clean_request_id] = dict(receipt)
            return receipt

    def upgrade_module(self, profile, module_id: str, request_id: str) -> dict:
        with self._lock:
            return self._upgrade_module(profile, module_id, request_id)

    def _upgrade_module(self, profile, module_id: str, request_id: str) -> dict:
        request_id = request_id.strip()
        if not request_id:
            raise MetaProgressionError("Yükseltme talep kimliği zorunludur.")
        if request_id in profile.module_upgrade_receipts:
            receipt = profile.module_upgrade_receipts[request_id]
            if receipt.get("module_definition_id") != module_id or "level_after" not in receipt:
                raise MetaProgressionError("Talep kimliği farklı bir işleme ait.")
            return dict(receipt)
        if module_id not in MODULES or not module_available(module_id, self._now_func()):
            raise MetaProgressionError("Yükseltilebilir modül bulunamadı.")
        module_view = next(
            item for item in self.view(profile)["module_collection"]
            if item["definition_id"] == module_id
        )
        if not module_view["unlocked"]:
            raise MetaProgressionError("Bu modül henüz bulunduğun arenada açılmadı.")
        level = int(profile.module_upgrade_levels.get(module_id, 0))
        if level >= 14:
            raise MetaProgressionError("Modül azami seviyede.")
        cost = module_upgrade_cost(module_id, level)
        shards = int(profile.module_shards.get(module_id, 0))
        if shards < 0:
            raise MetaProgressionError("Bu modül parçasının iade açığını oynayarak kapatmalısın.")
        universal_shards = max(0, int(profile.universal_module_shards))
        flux_cost = int(cost.get("flux_shards", 0))
        if (
            profile.circuit_credits < cost["circuit_credits"]
            or shards + universal_shards < cost["shards"]
            or profile.flux_shards < flux_cost
        ):
            flux_copy = f", {cost['shards']} modül parçası ve {flux_cost} Akı." if flux_cost else f" ve {cost['shards']} modül parçası."
            raise MetaProgressionError(f"Gerekli: {cost['circuit_credits']} Devre Kredisi{flux_copy}")
        profile.circuit_credits -= int(cost["circuit_credits"])
        profile.flux_shards -= flux_cost
        card_shards_spent = min(shards, int(cost["shards"]))
        universal_spent = int(cost["shards"]) - card_shards_spent
        profile.module_shards[module_id] = shards - card_shards_spent
        profile.universal_module_shards -= universal_spent  # Preserve deficits when spending only specific pieces.
        profile.module_upgrade_levels[module_id] = int(cost["next_level"])
        receipt = {
            "request_id": request_id,
            "module_definition_id": module_id,
            "level_before": level,
            "level_after": int(cost["next_level"]),
            "circuit_credits_spent": int(cost["circuit_credits"]),
            "flux_shards_spent": flux_cost,
            "shards_spent": int(cost["shards"]),
            "module_shards_spent": card_shards_spent,
            "universal_module_shards_spent": universal_spent,
            "ranked_normalized": False,
        }
        profile.module_upgrade_receipts[request_id] = dict(receipt)
        return receipt

    def claim_gift_chest(self, profile, definition_id: str, request_id: str) -> dict:
        with self._lock:
            return self._claim_gift_chest(profile, definition_id, request_id)

    def claim_and_open_gift_chest(
        self,
        profile,
        definition_id: str,
        request_id: str,
    ) -> dict:
        """Claim a timed shop gift and apply its rewards in one operation.

        Gift chests are not inventory chests: the player opens them from the
        shop and sees the reward immediately. Deterministic request ids make a
        retry return the same reward instead of rolling or crediting it twice.
        """
        with self._lock:
            claim_receipt = self._claim_gift_chest(
                profile,
                definition_id,
                request_id,
            )
            chest = dict(claim_receipt.get("chest") or {})
            receipt = self._open_chest(
                profile,
                str(chest["chest_id"]),
                f"{request_id}:instant-open",
            )
            receipt["chest"] = chest
            receipt["claim_day"] = claim_receipt.get("claim_day")
            receipt["claimed_at"] = claim_receipt.get("claimed_at")
            return receipt

    def _claim_gift_chest(
        self,
        profile,
        definition_id: str,
        request_id: str,
    ) -> dict:
        request_id = request_id.strip()
        if not request_id:
            raise MetaProgressionError("Sandık talep kimliği zorunludur.")
        if request_id in profile.gift_chest_claim_receipts:
            receipt = profile.gift_chest_claim_receipts[request_id]
            if receipt.get("definition_id") != definition_id:
                raise MetaProgressionError("Talep kimliği farklı bir sandığa ait.")
            return dict(receipt)
        definition = CHEST_DEFINITIONS.get(definition_id)
        if definition is None:
            raise MetaProgressionError("Hediye sandık türü bulunamadı.")
        if definition_id != GIFT_CHEST_ID:
            raise MetaProgressionError("Hediye olarak yalnız Bronz Sandık verilir; 8 saatte bir yenilenir.")
        now = self._now_func()
        claim_day = now.date().isoformat()
        previous = max(
            (
                receipt
                for receipt in profile.gift_chest_claim_receipts.values()
                if str(receipt.get("definition_id")) == definition_id
                and receipt.get("claimed_at")
            ),
            key=lambda receipt: receipt.get("claimed_at", ""),
            default=None,
        )
        if previous is not None:
            try:
                next_claim_at = parse_utc(str(previous["claimed_at"])) + timedelta(
                    hours=float(definition.get("claim_cooldown_hours", 0))
                )
            except (KeyError, TypeError, ValueError):
                next_claim_at = now
            if next_claim_at > now:
                remaining = max(1, int((next_claim_at - now).total_seconds()))
                raise MetaProgressionError(
                    f"Bu sandık {remaining} saniye sonra yeniden açılabilir."
                )
        chest = {
            "chest_id": f"gift-{uuid4().hex}",
            "definition_id": definition_id,
            "name_tr": definition["name_tr"],
            "source_battle_id": None,
            "source": "daily_gift",
            "awarded_at": iso_utc(now),
            "unlocks_at": iso_utc(now + timedelta(hours=definition["unlock_hours"])),
        }
        freeze_chest(chest)
        profile.chest_slots.append(chest)
        receipt = {
            "request_id": request_id,
            "definition_id": definition_id,
            "claim_day": claim_day,
            "claimed_at": iso_utc(now),
            "chest": public_chest(chest),
        }
        profile.gift_chest_claim_receipts[request_id] = dict(receipt)
        return receipt

    def award_battle_chest(self, profile, battle_id: str, won: bool) -> dict | None:
        with self._lock:
            return self._award_battle_chest(profile, battle_id, won)

    def deliver_reward_chest(self, profile, definition_id: str, source_id: str, request_id: str, *, origin=None) -> dict:
        with self._lock:
            definition = CHEST_DEFINITIONS.get(definition_id)
            if not definition:
                raise MetaProgressionError("Ödül sandığı türü bulunamadı.")
            now = self._now_func()
            chest = {"chest_id": f"reward-{uuid4().hex}", "definition_id": definition_id,
                     "name_tr": definition["name_tr"], "source": source_id, "source_battle_id": None,
                     "awarded_at": iso_utc(now), "unlocks_at": iso_utc(now)}
            if origin:
                chest["premium_origin"] = dict(origin)
            return queue_chest(profile, chest, message_id=request_id, title="Sezon ödülü sandığı")

    def stock_reward_chest(self, profile, definition_id: str, source_id: str, request_id: str, *, origin=None) -> dict:
        """Deliver unopened stock with the existing durable collection witness.

        The transient mailbox item is collected inside the same transaction,
        so it is never a visible new message. Premium origin stays on the crate.
        """
        with self._lock:
            previous = profile.reward_inbox_receipts.get(request_id)
            if previous:
                if previous.get("chest", {}).get("definition_id") != definition_id:
                    raise MetaProgressionError("İşlem kimliği farklı bir sandığa ait.")
                return dict(previous)
            self.deliver_reward_chest(profile, definition_id, source_id, request_id, origin=origin)
            message = next(item for item in profile.reward_inbox if item.get("message_id") == request_id)
            receipt = collect_chest(profile, message, request_id, iso_utc(self._now_func()))
            receipt["delivery"] = "inventory"
            receipt["definition_id"] = receipt["chest"]["definition_id"]
            receipt["delivered"] = True
            profile.reward_inbox_receipts[request_id] = dict(receipt)
            return receipt

    def award_instant_chest(
        self,
        profile,
        definition_id: str,
        source_id: str,
        request_id: str,
    ) -> dict:
        """Create and open a non-slot reward chest in one persisted operation."""
        with self._lock:
            request_id = request_id.strip()
            if not request_id:
                raise MetaProgressionError("Sandık talep kimliği zorunludur.")
            previous = profile.chest_receipts.get(request_id)
            if previous is not None:
                if previous.get("source_id") != source_id:
                    raise MetaProgressionError("Talep kimliği farklı bir sandığa ait.")
                return dict(previous)
            definition = CHEST_DEFINITIONS.get(definition_id)
            if definition is None:
                raise MetaProgressionError("Ödül sandığı türü bulunamadı.")
            awarded_at = self._now_func()
            chest = {
                "chest_id": f"instant-{uuid4().hex}",
                "definition_id": definition_id,
                "name_tr": definition["name_tr"],
                "source_battle_id": None,
                "source": source_id,
                "awarded_at": iso_utc(awarded_at),
                "unlocks_at": iso_utc(awarded_at),
            }
            freeze_chest(chest)
            profile.chest_slots.append(chest)
            receipt = self._open_chest(profile, chest["chest_id"], request_id)
            receipt["source_id"] = source_id
            profile.chest_receipts[request_id] = dict(receipt)
            return receipt

    def _award_battle_chest(self, profile, battle_id: str, won: bool) -> dict | None:
        if any(r.get("source_battle_id") == battle_id for r in profile.chest_receipts.values()):
            return None
        if not won:
            return None
        if any(item.get("source_battle_id") == battle_id for item in profile.chest_slots):
            return public_chest(next(item for item in profile.chest_slots if item.get("source_battle_id") == battle_id))
        existing = next((item for item in profile.reward_inbox if item.get("message_id") == f"battle-chest:{battle_id}"), None)
        if existing:
            return public_chest(existing["inventory_chest"])
        roll = _hash_unit(f"{battle_id}:{profile.player_id}:chest")
        definition_id = next(
            chest_id
            for upper_bound, chest_id in BATTLE_CHEST_DROP_THRESHOLDS
            if roll < upper_bound
        )
        definition = CHEST_DEFINITIONS[definition_id]
        awarded_at = self._now_func()
        chest = {
            "chest_id": f"chest-{uuid4().hex}",
            "definition_id": definition_id,
            "name_tr": definition["name_tr"],
            "source_battle_id": battle_id,
            "source": "battle",
            "awarded_at": iso_utc(awarded_at),
            "unlocks_at": iso_utc(awarded_at),
        }
        queue_chest(profile, chest, message_id=f"battle-chest:{battle_id}", title="Savaş zaferi sandığı", category="battle")
        chest["delivery"] = "inbox"
        return public_chest(chest)

    def open_chest(self, profile, chest_id: str, request_id: str) -> dict:
        with self._lock:
            return self._open_chest(profile, chest_id, request_id)

    def open_all_available_chests(
        self,
        profile,
        definition_id: str,
        request_id: str,
    ) -> dict:
        with self._lock:
            clean_request_id = request_id.strip()
            if not clean_request_id:
                raise MetaProgressionError("Toplu sandık talep kimliği zorunludur.")
            if definition_id not in CHEST_DEFINITIONS:
                raise MetaProgressionError("Sandık türü bulunamadı.")
            previous = profile.chest_batch_receipts.get(clean_request_id)
            if previous is not None:
                if previous.get("definition_id") != definition_id:
                    raise MetaProgressionError("Talep kimliği farklı bir sandık türüne ait.")
                return dict(previous)

            child_prefix = f"{clean_request_id}:"
            receipts = [
                dict(receipt)
                for child_request_id, receipt in profile.chest_receipts.items()
                if child_request_id.startswith(child_prefix)
                and receipt.get("definition_id") == definition_id
            ]
            now = self._now_func()
            candidates = []
            for chest in profile.chest_slots:
                if str(chest.get("definition_id")) != definition_id:
                    continue
                if not chest_available(profile, chest):
                    continue
                try:
                    unlocks_at = parse_utc(str(chest.get("unlocks_at", "")))
                except (TypeError, ValueError):
                    unlocks_at = now
                if unlocks_at <= now:
                    candidates.append(chest)
            candidates.sort(
                key=lambda chest: (
                    str(chest.get("awarded_at", "")),
                    str(chest.get("chest_id", "")),
                )
            )

            errors = []
            for chest in candidates:
                chest_id = str(chest.get("chest_id", ""))
                child_request_id = f"{clean_request_id}:{chest_id}"
                try:
                    receipt = self._open_chest(
                        profile,
                        chest_id,
                        child_request_id,
                    )
                except (MetaProgressionError, KeyError, TypeError, ValueError) as exc:
                    errors.append({"chest_id": chest_id, "detail": str(exc)})
                    continue
                receipts.append(dict(receipt))

            remaining_count = sum(
                1
                for chest in profile.chest_slots
                if str(chest.get("definition_id")) == definition_id
                and chest_available(profile, chest)
            )
            batch_receipt = {
                "request_id": clean_request_id,
                "definition_id": definition_id,
                "opened_at": iso_utc(now),
                "opened_count": len(receipts),
                "remaining_count": remaining_count,
                "receipts": receipts,
                "reward_totals": _aggregate_chest_rewards(receipts),
                "errors": errors,
                "partial": bool(errors),
            }
            profile.chest_batch_receipts[clean_request_id] = dict(batch_receipt)
            return batch_receipt

    def _open_chest(self, profile, chest_id: str, request_id: str) -> dict:
        request_id = request_id.strip()
        if not request_id:
            raise MetaProgressionError("Sandık talep kimliği zorunludur.")
        if request_id in profile.chest_receipts:
            receipt = profile.chest_receipts[request_id]
            if receipt.get("chest_id") != chest_id:
                raise MetaProgressionError("Talep kimliği farklı bir sandığa ait.")
            return dict(receipt)
        chest = next((item for item in profile.chest_slots if item.get("chest_id") == chest_id), None)
        if chest is None:
            raise MetaProgressionError("Sandık bulunamadı veya daha önce açıldı.")
        if not chest_available(profile, chest):
            raise MetaProgressionError("İade edilmiş premium sandık açılamaz.")
        now = self._now_func()
        premium_before = wallet_snapshot(profile)
        if chest.get("fixed_reward") is not None:
            from .reward_delivery import current_reward_contents
            from .season_entitlements import fingerprint
            if chest.get('fixed_reward_hash') and chest['fixed_reward_hash'] != fingerprint(chest['fixed_reward']):
                raise MetaProgressionError('Sezon ödül kaydı doğrulanamadı; kazanılmış hakkın korunuyor.')
            rewards = current_reward_contents(chest["fixed_reward"])
            try:
                apply_fixed_contents(profile, rewards)
            except ValueError as exc:
                raise MetaProgressionError(str(exc)) from exc
            record_opened_premium_chest(profile, chest, premium_before)
            profile.chest_slots = [item for item in profile.chest_slots if item.get("chest_id") != chest_id]
            receipt = {"request_id": request_id, "chest_id": chest_id, "definition_id": chest["definition_id"],
                       "opened_at": iso_utc(now), "rewards": rewards, "team_reward": chest.get("team_reward"),
                       **({"reward_revision": chest['reward_revision'], "reward_content_hash": chest['reward_content_hash']}
                          if chest.get('reward_content_hash') else {})}
            profile.chest_receipts[request_id] = dict(receipt)
            return receipt
        try:
            definition, reward_definition = chest_contents(chest)
        except RewardDefinitionError as exc:
            raise MetaProgressionError(str(exc)) from exc
        seed = f"{profile.player_id}:{chest_id}"
        coins = _hash_range(f"{seed}:coins", *definition["coins"])
        rarity = _rarity_from_roll(definition["rarity_odds"], _hash_unit(f"{seed}:rarity"))
        module_id, rarity = _select_reward_module(
            profile,
            f"{seed}:module",
            rarity=rarity,
        )
        module_drop = _hash_unit(f"{seed}:module-drop") < float(definition.get("module_drop_chance", 1.0))
        shard_range = _module_shard_range(definition, rarity)
        shards = (
            _hash_range(f"{seed}:shards", *shard_range)
            if module_drop
            else 0
        )
        profile.circuit_credits += coins
        flux = _hash_range(f"{seed}:flux", *definition["flux"])
        # Every chest tier rolls its own published core-fragment chance.
        core_drop = (
            _hash_unit(f"{seed}:core-drop")
            < float(definition.get("core_drop_chance", 0.0))
        )
        core_pieces = int(definition.get("core_drop_shards", 1)) if core_drop else 0
        core_type = core_reward_type_id(profile, seed)
        self.award_core_pieces(profile, core_pieces, seed)
        profile.flux_shards += flux
        # Keep the selected module identity in the receipt even on a miss so
        # clients can explain the deterministic roll; only a successful roll
        # changes the player's shard balance.
        profile.module_shards.setdefault(module_id, int(profile.module_shards.get(module_id, 0)))
        if shards:
            award_module_shards(profile, module_id, shards)
        record_opened_premium_chest(profile, chest, premium_before)
        profile.chest_slots = [item for item in profile.chest_slots if item.get("chest_id") != chest_id]
        receipt = {
            "request_id": request_id,
            "chest_id": chest_id,
            "source_battle_id": chest.get("source_battle_id"),
            "definition_id": definition["id"],
            "reward_definition_id": reward_definition['id'],
            "reward_definition_revision": reward_definition['revision'],
            "reward_definition_hash": reward_definition['content_hash'],
            "opened_at": iso_utc(now),
            "rewards": {
                "circuit_credits": coins,
                "flux_shards": flux,
                "core_shards": core_pieces,
                "core_type_id": core_type,
                "core_drop": core_drop,
                "module_definition_id": module_id,
                "module_rarity": rarity,
                "module_shards": shards,
                "module_drop": module_drop,
            },
        }
        profile.chest_receipts[request_id] = dict(receipt)
        return receipt

    def purchase_store_chest(self, profile, definition_id: str, request_id: str) -> dict:
        with self._lock:
            return self._purchase_store_chest(profile, definition_id, request_id)

    def _purchase_store_chest(self, profile, definition_id: str, request_id: str) -> dict:
        request_id = request_id.strip()
        if not request_id:
            raise MetaProgressionError("Mağaza talep kimliği zorunludur.")
        if request_id in profile.shop_receipts:
            receipt = profile.shop_receipts[request_id]
            if receipt.get("store_chest_id") != definition_id:
                raise MetaProgressionError("Talep kimliği farklı bir sandığa ait.")
            return dict(receipt)
        if definition_id not in STORE_CHEST_PRICES:
            raise MetaProgressionError("Mağazada böyle bir sandık yok.")
        now = self._now_func()
        daily_limit = STORE_CHEST_DAILY_LIMITS[definition_id]
        if store_chest_purchases_today(profile, definition_id, now) >= daily_limit:
            name = CHEST_DEFINITIONS[definition_id]["name_tr"]
            raise MetaProgressionError(
                f"Bugünkü alım sınırına ulaştın: {name} günde en çok {daily_limit} kez alınır."
            )
        currency, cost, base_cost = store_chest_price(definition_id, now)
        balance = int(getattr(profile, currency))
        if balance < cost:
            label = "Akı" if currency == "flux_shards" else "Devre Kredisi"
            raise MetaProgressionError(f"Bu sandık için {cost} {label} gerekir.")
        definition = CHEST_DEFINITIONS[definition_id]
        chest = {
            "chest_id": f"store-{uuid4().hex}",
            "definition_id": definition_id,
            "name_tr": definition["name_tr"],
            "source_battle_id": None,
            "source": "store",
            "awarded_at": iso_utc(now),
            "unlocks_at": iso_utc(now),
        }
        freeze_chest(chest)
        setattr(profile, currency, balance - cost)
        profile.chest_slots.append(chest)
        # Standart sandık açılışı: ödül tablosu ve tohum sandık kimliğinden gelir,
        # böylece aynı hafta içindeki alımlar aynı ödülü vermez.
        opened = self._open_chest(profile, chest["chest_id"], f"{request_id}:store-open")
        receipt = {
            **opened,
            "request_id": request_id,
            "store_chest_id": definition_id,
            "chest": public_chest(chest),
            "currency": currency,
            "cost": cost,
            "base_cost": base_cost,
            "sale": cost < base_cost,
            "purchased_at": iso_utc(now),
        }
        profile.shop_receipts[request_id] = dict(receipt)
        while len(profile.shop_receipts) > STORE_RECEIPT_LIMIT:
            profile.shop_receipts.pop(next(iter(profile.shop_receipts)))
        return receipt

    def select_core(self, profile, core_type_id: str) -> None:
        core_view = next(
            (item for item in self.view(profile)["cores"]["types"] if item["id"] == core_type_id),
            None,
        )
        if core_view is None or not core_view["unlocked"]:
            raise MetaProgressionError("Bu çekirdek türü henüz açılmadı.")
        profile.unlocked_core_types = tuple(dict.fromkeys((*profile.unlocked_core_types, core_type_id)))
        profile.selected_core_type = core_type_id

    def award_core_pieces(self, profile, count: int, seed: str) -> str | None:
        count = max(0, int(count))
        if count == 0:
            return None
        core_id = core_reward_type_id(profile, seed)
        profile.core_shards_by_type[core_id] = profile.core_shards_by_type.get(core_id, 0) + count
        return core_id

    def unlock_core_skill(self, profile, core_type_id: str, skill_id: str, request_id: str) -> dict:
        with self._lock:
            previous = profile.core_receipts.get(request_id)
            if previous:
                if (previous.get("core_type_id"), previous.get("skill_id")) != (core_type_id, skill_id):
                    raise MetaProgressionError("Talep kimliği farklı bir işleme ait.")
                return dict(previous)
            core = next((c for c in self.view(profile)["cores"]["types"] if c["id"] == core_type_id), None)
            skill = next((s for s in core["skills"] if s["id"] == skill_id), None) if core else None
            if not request_id.strip() or not core or not core["unlocked"] or not skill:
                raise MetaProgressionError("Çekirdek yeteneği bulunamadı veya henüz açılmadı.")
            if skill["tier_selected"] or core["level"] < skill["level"]:
                raise MetaProgressionError("Eşik seçilmiş veya çekirdek seviyesi yetersiz.")
            if profile.circuit_credits < skill["circuit_credits_cost"]:
                raise MetaProgressionError("Çekirdek yeteneği için Devre Kredisi yetersiz.")
            if profile.flux_shards < skill["flux_cost"]:
                raise MetaProgressionError("Çekirdek yeteneği için Akı yetersiz.")
            profile.circuit_credits -= skill["circuit_credits_cost"]
            profile.flux_shards -= skill["flux_cost"]
            profile.core_skills[core_type_id] = (*profile.core_skills.get(core_type_id, ()), skill_id)
            receipt = {"request_id": request_id, "core_type_id": core_type_id, "skill_id": skill_id,
                       "circuit_credits_spent":skill['circuit_credits_cost'],"flux_shards_spent":skill['flux_cost'],
                       "talent_ruleset":"core_roles_v5"}
            profile.core_receipts[request_id] = receipt
            return dict(receipt)


def archive_and_soft_reset_season(profile, next_season_id: str, archived_at: str | None = None) -> dict | None:
    next_season_id = next_season_id.strip()
    if not next_season_id:
        raise MetaProgressionError("Yeni sezon kimliği zorunludur.")
    if profile.active_meta_season_id == next_season_id:
        return None
    from copy import deepcopy
    from dataclasses import fields
    from .period_reward_closeout import prepare_period_closeout
    original = profile
    closed_at = archived_at or iso_utc(utc_now())
    profile, queued = prepare_period_closeout(original, closed_at=closed_at)
    archive = None
    if profile.active_meta_season_id != 'gridshard_waiting':
        archive = {
            "season_id": profile.active_meta_season_id,
            "final_rating": int(profile.rating),
            "final_rank": rank_stage_for_rating(profile.rating),
            "season_xp": int(profile.season_xp),
            "claimed_tiers": list(profile.claimed_season_tiers),
            "claimed_premium_tiers": list(profile.claimed_premium_season_tiers),
            "queued_earned_rewards": queued,
            "reward_state": deepcopy(profile.season_reward_state),
            "mission_state": deepcopy(profile.season_mission_state),
            "archived_at": closed_at,
        }
        profile.season_archives.append(archive)
    # Arena progress is permanent. League players return to League 1.
    if profile.rating >= LEAGUE_FLOOR_RATING:
        profile.rating = LEAGUE_FLOOR_RATING
    profile.season_xp = 0
    profile.claimed_season_tiers = ()
    profile.claimed_premium_season_tiers = ()
    profile.season_mission_state = {}
    profile.season_reward_state = {}
    profile.active_meta_season_id = next_season_id
    for item in fields(original):
        setattr(original, item.name, getattr(profile, item.name))
    return archive


DEFAULT_META_SEASON_ID = CURRENT_SEASON_ID
