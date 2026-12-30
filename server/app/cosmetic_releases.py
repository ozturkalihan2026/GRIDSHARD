"""Reviewed, period-bound cosmetics. No modulo rotation or duplicate fallback.

Draft reservations are previewable and stay locked until a reviewed release.
Publishing is an offline source operation, never an unauthenticated HTTP API.
"""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone


CATALOG_PATH = Path(__file__).resolve().parents[1] / "data/cosmetic_releases_v1.json"
PLAYER_FIELDS = {"avatar_frame_id", "profile_background_id"}
TEAM_FIELDS = {"team_emblem_id", "team_frame_id", "team_name_color_id"}
COSMETIC_FIELDS = PLAYER_FIELDS | TEAM_FIELDS | {"avatar_id", "emoji_id"}
RESOURCE_FIELDS = {'circuit_credits', 'flux_shards', 'module_definition_id', 'module_shards'}
SOURCES = {"season_road", "season_leaderboard", "weekly_tournament", "team_tournament"}
INVENTORY_POOLS = {"competition", "shop", "daily_trial"}
AUTHORED_SHOP_PATTERNS = {
    'dockyard_latch': 'avatar_frame_id', 'workshop_shelf': 'avatar_frame_id',
    'dockyard_deck': 'profile_background_id', 'workshop_bay': 'profile_background_id',
}
S3_ART_THEMES = ('reactor_shutter', 'prism_cradle', 'turbine_gear')
S4_ART_THEMES = ('ceramic_bastion', 'cable_arch', 'crystal_clamp')
S5_ART_THEMES = ('relay_crown', 'coil_spine', 'storm_latch')
S6_ART_THEMES = ('mirror_hinge', 'quartz_iris', 'signal_bridge')
S7_ART_THEMES = ('copper_rivet', 'open_gate', 'supply_seal')
S8_ART_THEMES = ('broken_prism', 'night_fortress', 'twin_route_stamp')
S9_ART_THEMES = ('aim_ring', 'crimson_lens', 'single_strike')
S10_ART_THEMES = ('steel_bond', 'brace_crown', 'bulwark_line')
S11_ART_THEMES = ('resonance_ring', 'vibration_crown', 'final_strike')
S12_ART_THEMES = ('reverse_current', 'counter_impact', 'winter_workshop')
AUTHORED_SEASON_PATTERNS = {
    f'{theme}_{kind}': field
    for theme in ('magnetic_bridge', 'copper_weave', 'broken_ring', *S3_ART_THEMES, *S4_ART_THEMES, *S5_ART_THEMES,
                  *S6_ART_THEMES, *S7_ART_THEMES, *S8_ART_THEMES, *S9_ART_THEMES, *S10_ART_THEMES, *S11_ART_THEMES,
                  *S12_ART_THEMES)
    for kind, field in (('frame', 'avatar_frame_id'), ('background', 'profile_background_id'))
}
AUTHORED_PATTERNS = {**AUTHORED_SHOP_PATTERNS, **AUTHORED_SEASON_PATTERNS}


def checked_shop_art(item):
    """Versioned authored art. Shop and season stock are deliberately separate."""
    look = item['look']
    pattern = look['pattern']
    shop = pattern in AUTHORED_SHOP_PATTERNS
    pool, directory = ('shop', 'cosmetics-shop-v1') if shop else ('competition', 'cosmetics-season-v1')
    if (item['field'] != AUTHORED_PATTERNS[pattern]
            or item.get('inventory_pool') != pool
            or set(look) != {'color', 'accent', 'pattern', 'asset'}):
        raise CosmeticReleaseError('Authored shop art has an invalid field or stock pool')
    asset = look['asset']
    if (not isinstance(asset, dict) or set(asset) != {'path', 'sha256'}
            or asset['path'] != f'assets/ui/{directory}/{pattern}.svg'
            or not re.fullmatch(r'[0-9a-f]{64}', str(asset['sha256']))):
        raise CosmeticReleaseError('Invalid authored cosmetic asset')
    root = Path(os.environ.get('GRIDSHARD_CLIENT_DIR') or Path(__file__).resolve().parents[2] / 'client').resolve()
    target = (root / asset['path']).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise CosmeticReleaseError('Authored cosmetic asset is missing')
    data = target.read_bytes()
    if len(data) > 32768 or sha256(data).hexdigest() != asset['sha256']:
        raise CosmeticReleaseError('Authored cosmetic asset hash changed')
    try:
        if b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
            raise ValueError()
        svg = ET.fromstring(data)
        expected_box = '0 0 128 128' if item['field'] == 'avatar_frame_id' else '0 0 640 240'
        if svg.attrib.get('viewBox') != expected_box:
            raise ValueError()
        if item['field'] == 'profile_background_id' and svg.attrib.get('preserveAspectRatio') != 'none':
            raise ValueError()
        allowed = {'svg', 'defs', 'linearGradient', 'stop', 'path', 'rect', 'circle'}
        for node in svg.iter():
            if node.tag.removeprefix('{http://www.w3.org/2000/svg}') not in allowed:
                raise ValueError()
            for name, value in node.attrib.items():
                if (name.lower().startswith('on') or name in {'style', 'href'} or name.startswith('{')
                        or ('url(' in value and not re.fullmatch(r'url\(#[a-zA-Z0-9_-]+\)', value))):
                    raise ValueError()
    except (ET.ParseError, ValueError) as exc:
        raise CosmeticReleaseError('Unsafe authored cosmetic SVG') from exc
    geometry_keys = {'d','x','y','width','height','rx','ry','r','cx','cy','viewBox','transform'}
    geometry = [(node.tag, {k:v for k,v in node.attrib.items() if k in geometry_keys})
                for node in svg.iter() if node.tag.rsplit('}',1)[-1] in {'svg','path','rect','circle'}]
    return fingerprint(geometry)


class CosmeticReleaseError(ValueError):
    pass


def fingerprint(value) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def validate_period(source, value):
    try:
        if source in {"season_road", "season_leaderboard"}:
            if not re.fullmatch(r"gridshard_\d{4}_\d{2}_\d{2}", value):
                raise ValueError()
            date.fromisoformat(value.removeprefix("gridshard_").replace("_", "-"))
        elif source == "weekly_tournament":
            if not re.fullmatch(r"\d{4}-W\d{2}", value):
                raise ValueError()
            date.fromisocalendar(int(value[:4]), int(value[6:]), 1)
        elif source == "team_tournament":
            date.fromisoformat(value)
        else:
            raise ValueError()
    except (ValueError, TypeError) as exc:
        raise CosmeticReleaseError("Invalid period ID for reward source") from exc


class CosmeticReleaseRegistry:
    def __init__(self, document):
        self.document = deepcopy(document)
        if document.get("schema_version") != 1:
            raise CosmeticReleaseError("Unsupported cosmetic registry schema")
        themes = document.get("themes", [])
        theme_ids = {t.get("id") for t in themes}
        if (not themes or len(theme_ids) != len(themes)
            or any(not re.fullmatch(r"[a-z][a-z0-9_]{1,31}",str(t.get("id", "")))
                   or not t.get("name_tr") or not t.get("name_en") for t in themes)):
            raise CosmeticReleaseError("Invalid cosmetic theme metadata")
        self.items = {}
        designs = set()
        visuals = set()
        structures = set()
        for item in document.get("items", []):
            identity = item["id"]
            if item.get("inventory_pool", "competition") not in INVENTORY_POOLS:
                raise CosmeticReleaseError("Unknown cosmetic inventory pool")
            if item.get("theme") not in theme_ids:
                raise CosmeticReleaseError("Unknown cosmetic theme")
            if identity in self.items or item["field"] not in PLAYER_FIELDS | TEAM_FIELDS:
                raise CosmeticReleaseError("Duplicate or unsupported cosmetic")
            if "planned_period" in item:
                planned = item["planned_period"]
                if not isinstance(planned, list) or len(planned) != 2 or item.get("inventory_pool", "competition") != "competition":
                    raise CosmeticReleaseError("Invalid cosmetic planned period")
                validate_period(*planned)
                if (item["field"] in TEAM_FIELDS) != (planned[0] == "team_tournament"):
                    raise CosmeticReleaseError("Cosmetic planned period must match its reward field")
            # A renamed/recolored copy of the same authored motif is not new art.
            design = (item["field"], item["design_id"])
            if design in designs or not item.get("name_tr") or not item.get("name_en"):
                raise CosmeticReleaseError("Duplicate design or missing localization")
            designs.add(design)
            look = item.get("look", {})
            if (not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", identity)
                or (look.get("pattern") not in {"arcs", "rays", "tides", *AUTHORED_PATTERNS}
                    and not (look.get("pattern") in {"interlock", "supply", "twin_trace", "supply_union", "route_union", "lock_alliance", "linked_shields", "polar_circuit"} and item["field"] in TEAM_FIELDS))
                or any(not re.fullmatch(r"#[0-9a-fA-F]{6}", str(look.get(k, ""))) for k in ("color", "accent"))):
                raise CosmeticReleaseError("Unsupported cosmetic rendering contract")
            authored_structure = checked_shop_art(item) if look['pattern'] in AUTHORED_PATTERNS else None
            if item["field"] == "team_emblem_id" and not re.fullmatch(r"[0-9., \-MmLlHhVvCcSsQqTtAaZz]+", look.get("path", "")):
                raise CosmeticReleaseError("Unsafe emblem path")
            visual = fingerprint({"field": item["field"], "look": look})
            if visual in visuals:
                raise CosmeticReleaseError("Duplicate visual under a different name")
            visuals.add(visual)
            if item["field"] != "team_name_color_id":
                structure = authored_structure or fingerprint({"field": item["field"], "pattern": look["pattern"], "path": look.get("path")})
                if structure in structures:
                    raise CosmeticReleaseError("Recolor of an existing design; create a new authored motif")
                structures.add(structure)
            self.items[identity] = deepcopy(item)
        self.releases = {}
        used = {}
        release_ids = set()
        for release in document.get("releases", []):
            key = (release["source"], release["period_id"])
            validate_period(*key)
            if release["source"] not in SOURCES or key in self.releases or release["id"] in release_ids:
                raise CosmeticReleaseError("Duplicate release/period or invalid source")
            if release["status"] not in {"draft", "published", "retired"} or not release.get("placements"):
                raise CosmeticReleaseError("Invalid or empty cosmetic release")
            release_ids.add(release["id"])
            kind = release.get('reward_kind', 'cosmetic_set')
            if kind not in {'cosmetic_set', 'resource_only'} or (kind == 'resource_only' and release['source'] != 'weekly_tournament'):
                raise CosmeticReleaseError('Unsupported period reward kind')
            slots = set()
            for placement in release["placements"]:
                bonus = placement.get('currency_bonus', {})
                shard_bonus = placement.get('module_shard_bonus_ope', 0)
                if 'currency_bonus' in placement and (
                    release['source'] != 'season_road' or not isinstance(bonus, dict) or not bonus
                    or set(bonus) - {'circuit_credits', 'flux_shards'}
                    or any(type(amount) is not int or amount <= 0 for amount in bonus.values())
                ):
                    raise CosmeticReleaseError('Currency bonus requires a reviewed Season Road placement')
                if 'module_shard_bonus_ope' in placement and (
                    release['source'] != 'season_road' or type(shard_bonus) is not int or shard_bonus <= 0
                ):
                    raise CosmeticReleaseError('Module shard bonus requires a reviewed Season Road placement')
                if not placement.get("cosmetics") and not bonus and not shard_bonus and kind != 'resource_only':
                    raise CosmeticReleaseError("Empty cosmetic placement")
                if kind == 'resource_only':
                    from .module_roster import MODULE_SPECS
                    resources = placement.get('resources', {})
                    if (placement.get('cosmetics') != {} or set(resources) != RESOURCE_FIELDS
                            or resources.get('module_definition_id') not in MODULE_SPECS
                            or any(type(resources.get(k)) is not int or resources[k] <= 0
                                   for k in ('circuit_credits', 'flux_shards', 'module_shards'))):
                        raise CosmeticReleaseError('Resource-only period requires explicit positive resources and no cosmetics')
                elif placement.get('resources'):
                    raise CosmeticReleaseError('Cosmetic allocation cannot silently add unbudgeted resources')
                slot = placement["slot"]
                if type(slot) is not int or not 1 <= slot <= (40 if release["source"] == "season_road" else 100) or slot in slots:
                    raise CosmeticReleaseError("Invalid or duplicate reward slot")
                slots.add(slot)
                for field, identity in placement["cosmetics"].items():
                    item = self.items.get(identity)
                    if not item or item["field"] != field:
                        raise CosmeticReleaseError("Unknown cosmetic or reward field mismatch")
                    if item.get("inventory_pool", "competition") != "competition":
                        raise CosmeticReleaseError("Cosmetic reserved for another channel pool")
                    if "planned_period" in item and tuple(item["planned_period"]) != key:
                        raise CosmeticReleaseError("Cosmetic reserved for a different planned period")
                    if field in TEAM_FIELDS and release["source"] != "team_tournament":
                        raise CosmeticReleaseError("Team cosmetic assigned to a player-only source")
                    if identity in used and used[identity] != release["id"]:
                        raise CosmeticReleaseError("Cosmetic already reserved by another period; create new art")
                    if item.get("status") != "approved":
                        raise CosmeticReleaseError("Unreviewed art cannot be reserved")
                    used[identity] = release["id"]
            if release["status"] in {"published", "retired"} and release.get("content_hash") != self.release_hash(release):
                raise CosmeticReleaseError("Published reward/art changed; preserve the historical release")
            self.releases[key] = deepcopy(release)
        self.used = used
        for source, boundary in document.get("require_fresh_from", {}).items():
            validate_period(source, boundary)

    def release_hash(self, release):
        identities = {identity for p in release["placements"] for identity in p["cosmetics"].values()}
        return fingerprint({"id": release["id"], "source": release["source"], "period_id": release["period_id"],
                            "placements": release["placements"], "items": {i: self.items[i] for i in sorted(identities)},
                            **({'reward_kind':release['reward_kind']} if 'reward_kind' in release else {})})

    def reward(self, source, period_id, slot, base):
        result = deepcopy(base)
        if period_id == "gridshard_waiting":
            return result
        release = self.releases.get((source, period_id))
        if not release or release["status"] == "draft":
            boundary = self.document.get("require_fresh_from", {}).get(source)
            if boundary and period_id >= boundary:
                raise CosmeticReleaseError("Fresh rewards missing: publish a new reviewed set before opening this period")
            return result
        # Strip the old recurring cosmetics from the whole published period.
        for field in COSMETIC_FIELDS:
            result.pop(field, None)
        if 'cosmetics' in result:
            result['cosmetics'] = []
        for placement in release["placements"]:
            if placement["slot"] == slot:
                result.update(placement["cosmetics"])
                result.update(placement.get('resources', {}))
                if 'currency_bonus' in placement:
                    result['season_road_currency_bonus'] = dict(placement['currency_bonus'])
                if 'module_shard_bonus_ope' in placement:
                    result['module_shards'] = result.get('module_shards', 0) + placement['module_shard_bonus_ope']
                if 'cosmetics' in result:
                    result['cosmetics'] = [self.items[identity]['name_tr'] for identity in placement['cosmetics'].values()]
        if source == "season_road":
            fresh = any(result.get(field) for field in PLAYER_FIELDS)
            result["reward_label_tr"] = ("Sandık ve Dönem Kozmetiği" if fresh else "Anında Sandık Ödülü") if result.get("chest_tier") else ("Modül Parçası ve Akı" if result.get("module_shards") else "Devre Kredisi ve Akı")
        result.update(cosmetic_release_id=release["id"], cosmetic_release_hash=release["content_hash"])
        if 'reward_kind' in release:
            result['reward_kind'] = release['reward_kind']
        return result

    def reserve_resources(self, period_id, release_id, placements):
        source = 'weekly_tournament'
        validate_period(source, period_id)
        if not re.fullmatch(r'[a-z][a-z0-9_-]{1,95}', release_id) or (source, period_id) in self.releases:
            raise CosmeticReleaseError('Invalid or already reserved resource period')
        candidate = deepcopy(self.document)
        candidate.setdefault('releases', []).append(dict(id=release_id, source=source, period_id=period_id,
            status='draft', reward_kind='resource_only', placements=deepcopy(placements)))
        return CosmeticReleaseRegistry(candidate)

    def reserve(self, source, period_id, release_id):
        validate_period(source, period_id)
        if not re.fullmatch(r"[a-z][a-z0-9_-]{1,95}", release_id):
            raise CosmeticReleaseError("Invalid release ID")
        if source not in SOURCES or (source, period_id) in self.releases:
            raise CosmeticReleaseError("Unknown source or already reserved period")
        fields = sorted(TEAM_FIELDS if source == "team_tournament" else PLAYER_FIELDS)
        fresh = {}
        for field in fields:
            candidates = [item for item in self.items.values() if item["field"] == field
                          and item.get("inventory_pool", "competition") == "competition"
                          and item.get("status") == "approved" and item["id"] not in self.used
                          and ("planned_period" not in item or item["planned_period"] == [source, period_id])]
            if not candidates:
                raise CosmeticReleaseError(f"Fresh content exhausted for {field}; create/review new art, never recycle")
            fresh[field] = next((item["id"] for item in candidates if "planned_period" in item), candidates[0]["id"])
        slot = 40 if source == "season_road" else 1
        release = {"id": release_id, "source": source, "period_id": period_id, "status": "draft",
                   "placements": [{"slot": slot, "cosmetics": fresh}]}
        candidate = deepcopy(self.document)
        candidate.setdefault("releases", []).append(release)
        return CosmeticReleaseRegistry(candidate)

    def publish(self, release_id, *, now=None):
        candidate = deepcopy(self.document)
        release = next((r for r in candidate.get("releases", []) if r["id"] == release_id), None)
        if not release or release["status"] != "draft":
            raise CosmeticReleaseError("Only an existing draft can be published")
        period = release["period_id"]
        if release["source"] == "weekly_tournament":
            starts = date.fromisocalendar(int(period[:4]), int(period[6:]), 1)
        else:
            starts = date.fromisoformat(period.removeprefix("gridshard_").replace("_", "-"))
        current = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date()
        if starts <= current:
            raise CosmeticReleaseError("Cannot replace rewards of an already started period")
        release["status"] = "published"
        release["content_hash"] = self.release_hash(release)
        policy = candidate.setdefault("require_fresh_from", {})
        policy[release["source"]] = min(policy.get(release["source"], release["period_id"]), release["period_id"])
        return CosmeticReleaseRegistry(candidate)


REGISTRY = CosmeticReleaseRegistry(json.loads(CATALOG_PATH.read_text(encoding="utf-8")))


def period_reward(source, period_id, slot, base):
    return REGISTRY.reward(source, str(period_id), int(slot), base)


def cosmetic_options(field):
    return tuple(item["id"] for item in REGISTRY.items.values() if item["field"] == field)
