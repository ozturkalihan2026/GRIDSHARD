"""Assemble a local 2.8.0 candidate from the reviewed S1–S4 calendar source."""
import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import shutil
import subprocess
import sys

from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, reward_shards_for_rarity
from app.cosmetic_releases import CosmeticReleaseRegistry, REGISTRY, S5_ART_THEMES
from app.game.recovery_beacon import definition
from app.liveops_calendar import BUDGET_SOURCES, expected_sources, propose, seal
from app.module_roster import MODULE_SPECS
from app.release_announcements import validate
from app.season_module_releases import FREE_ACQUISITION
from package_release import ROOT, release_files
from prepare_liveops_calendar import write_document
from prepare_s2_release import patch_identity, read_json
from prepare_s4_candidate import CONTINUITY_FILES, iso, season_id


VERSION = "2.8.0"
START = datetime(2027, 4, 19, tzinfo=timezone.utc)
END = START + timedelta(days=28)
SEASON = season_id(START)
THRESHOLD = ARENA_MINIMUM_RATING_BY_INDEX[9]


def stage_module(destination):
    data = destination / "server/data"
    manifest_path = data / "season_module_releases_v2.json"
    manifest = read_json(manifest_path)
    season, = (item for item in manifest["roadmap"] if item["season_offset"] == 4)
    candidate, = season["modules"]
    card = definition()
    if candidate["id"] != card.id or candidate["arena_unlock"] != 9:
        raise ValueError("Unexpected Season 5 module")
    season.update(status="published", season_id=SEASON, season_number=5, free_economy_revision=1)
    candidate.update(acquisition=FREE_ACQUISITION, release_checks=dict.fromkeys(manifest["policy"]["release_requires"], True))
    write_document(manifest_path, manifest)
    roster_path = data / "module_roster_v2.json"
    roster = read_json(roster_path)
    spec = dict(id=card.id, name_tr=card.name_tr, category=card.combat_class, rarity=card.rarity,
                current_cost=card.current_cost, max_hp=card.max_hp, base_damage=card.base_damage,
                cooldown_ms=card.cooldown_ms, legacy_target_category=card.category, one_job=card.description_tr,
                candidate_effect="44 CAN · 4 sn ortak dolum · 48 CAN tavanı", rarity_signature=card.signature_mechanic,
                visible_feedback=card.telegraph_tr, counterplay=card.counterplay_tr, parameters=card.runtime_parameters,
                runtime_status="main_game", art_status="runtime_registered")
    roster["modules"].append(spec)
    write_document(roster_path, roster)
    with (destination / "client/src/canon-data.js").open("a", encoding="utf-8") as stream:
        public = dict(spec, name_en="Recovery Beacon", unlock_arena=9, unlock_trophies=THRESHOLD, source_release=SEASON)
        stream.write("\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,"
                     + json.dumps(public, ensure_ascii=False) + "]);\n")


def stage_rewards(destination, previous_catalog):
    document = deepcopy(REGISTRY.document)
    document["releases"] = deepcopy(previous_catalog["releases"])
    document["require_fresh_from"] = deepcopy(previous_catalog["require_fresh_from"])
    sources = expected_sources(START)
    drafts = []
    for theme, (source, period) in zip(S5_ART_THEMES, (sources[0], sources[1], sources[-1]), strict=True):
        cosmetics = {"avatar_frame_id": f"{theme}_frame", "profile_background_id": f"{theme}_background"}
        drafts.append(dict(id=f"s5-{theme}", source=source, period_id=period, status="draft",
                           placements=[dict(slot=40 if source == "season_road" else 1, cosmetics=cosmetics)]))
    source, period = sources[2]
    team = {"team_emblem_id": "supply_ward_sigil", "team_frame_id": "supply_ward_team_frame",
            "team_name_color_id": "supply_ward_team_name"}
    drafts.append(dict(id="s5-supply-ward", source=source, period_id=period, status="draft",
                       placements=[dict(slot=1, cosmetics=team)]))
    for index, ((source, period), module) in enumerate(zip(sources[3:6], ("repair", "buffer_shield", "cleanser"), strict=True), 1):
        rarity = MODULE_SPECS[module]["rarity"]
        placements = [dict(slot=slot, cosmetics={}, resources=dict(circuit_credits=credit, flux_shards=flux,
                           module_definition_id=module, module_shards=reward_shards_for_rarity(shards, rarity)))
                      for slot, credit, flux, shards in ((1, 1140, 84, 36), (2, 710, 51, 24), (3, 410, 27, 18))]
        drafts.append(dict(id=f"s5-resources-{index}", source=source, period_id=period, status="draft",
                           reward_kind="resource_only", placements=placements))
    document["releases"].extend(drafts)
    registry = CosmeticReleaseRegistry(document)
    for row in drafts:
        registry = registry.publish(row["id"], now=START - timedelta(days=1))
    write_document(destination / "server/data/cosmetic_releases_v1.json", registry.document)
    return registry.document


def stage_calendar(destination, catalog):
    data = destination / "server/data"
    economy_path = data / "free_economy_rewards_v1.json"
    economy = read_json(economy_path)
    economy["approved_seasons"].append(SEASON)
    write_document(economy_path, economy)
    budget = {name: sha256((destination / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in BUDGET_SOURCES}
    path = data / "liveops_calendar_v1.json"
    calendar = read_json(path)
    if [row["season_number"] for row in calendar["periods"]] != [2, 3, 4]:
        raise ValueError("Expected the approved S2–S4 archive")
    if calendar["periods"][-1]["ends_at"] != iso(START - timedelta(days=7)):
        raise ValueError("Season 5 must follow the approved S4 break")
    calendar["periods"] = [seal({**row, "budget_sources": budget}) for row in calendar["periods"]]
    row = propose(dict(season_id=SEASON, season_number=5, planned_module_id="recovery_beacon",
                       starts_at_proposed=iso(START), ends_at_proposed=iso(END), cosmetic_catalog=catalog))
    calendar["periods"].append(seal(dict(row, status="published", minimum_server_version=VERSION, budget_sources=budget)))
    write_document(path, calendar)


def stage_notices(destination):
    data = destination / "server/data"
    path = data / "release_announcements_v1.json"
    previews = read_json(path)
    notice_id = "preview-2-8-0-update"
    previews["announcements"] = [row for row in previews["announcements"] if row["notice_id"] != notice_id]
    previews["announcements"].append(dict(notice_id=notice_id, target_version=VERSION, min_server_version="2.7.0",
        status="published", delivery="popup_and_system", publish_at="2027-03-12T00:00:00Z", expires_at=iso(START),
        target_release_on="2027-03-15", season_starts_on=START.date().isoformat(),
        title_tr="2.8.0 güncellemesi yaklaşıyor", title_en="Update 2.8.0 is coming",
        body_tr="2.8.0 güncellemesi 15 Mart için planlandı. Güncelleme notunu Sistem kutusunda görebilirsin.",
        body_en="Update 2.8.0 is planned for March 15. The update notes will be available in your System inbox.",
        released_title_tr="2.8.0 güncellemesi hazır", released_title_en="Update 2.8.0 is ready",
        released_body_tr="2.8.0 güncelleme notu Sistem kutusunda.",
        released_body_en="The 2.8.0 update notes are in your System inbox."))
    write_document(path, validate(previews))
    path = data / "game_updates.json"
    notes = [row for row in read_json(path) if row["version"] != VERSION]
    notes.append(dict(version=VERSION, release_date="2027-03-15", publish_at="2027-03-15T00:00:00Z",
        body_tr="Akım Fırtınası, Takım İkmali, Onarım Ustalığı ve yeni modül hazırlandı. Sezon içerikleri sunucu takvimine göre açılır.",
        body_en="Added Current Storm, Team Supply, Repair Mastery and a new module. Season content opens on the server schedule."))
    write_document(path, notes)
    path = data / "season_transition_notices_v1.json"
    notices = read_json(path)
    notices["notices"] = [row for row in notices["notices"] if row["notice_id"] != "season-transition-4-5"]
    notices["notices"].append(dict(notice_id="season-transition-4-5", status="published",
        publish_at=iso(START - timedelta(days=7)), finished_season_id=season_id(START - timedelta(days=35)),
        next_season_id=SEASON,
        rewards_tr="Sezon Yolu’nda Röle Tacı, lider panosunda Bobin Omurgası ve son haftada Fırtına Kilidi var. Takım turnuvasının galibi İkmal Kalkanı seti kazanır. İlk hafta Akım Fırtınası’nın ilk günlük galibiyetinde 30 Devre Kredisi veya 3 Akı seçilebilir. Toparlanma Feneri Devre Yolu’nda ücretsiz açılır.",
        rewards_en="Season Road offers Relay Crown, the leaderboard Coil Spine, and the final week Storm Latch. The team tournament winner earns Supply Ward. Choose 30 Circuit Credits or 3 Flux for your first daily Current Storm win during week one. Recovery Beacon unlocks free on Circuit Road."))
    write_document(path, notices)


VERIFY = """
from datetime import timedelta
from app import competition_control as control, mastery_progress, team_shared_goal
from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, unlocked_module_ids, module_talent_options
from app.cosmetic_releases import REGISTRY
from app.liveops_calendar import content_ready, load_calendar, utc
from app.weekly_event_calendar import open_now
from app.season_transition_notices import active_season_transition_notices

periods = sorted(load_calendar().periods.values(), key=lambda row: row['season_number'])
assert len(periods) == 4
for row in periods:
    assert content_ready(utc(row['starts_at']), utc(row['starts_at'])), row['id']
control.confirm_s1_closeout()
for row in periods[:2]:
    control.confirm_followup_closeout(row['id'])
s4, s5 = periods[-2:]
start = utc(s5['starts_at'])
closed = utc(s4['ends_at'])
tick = timedelta(seconds=1)
assert not control.launch_status(start)['active']
assert not open_now('current_storm', start)
assert not active_season_transition_notices(closed, dict)
control.confirm_followup_closeout(s4['id'])
assert not control.launch_status(start - tick)['active']
assert control.launch_status(start)['active'] and control.launch_status(start, team=True)['active']
assert open_now('current_storm', start) and not open_now('current_storm', start + timedelta(days=7))
assert not open_now('random_deck_event', start) and open_now('random_deck_event', start + timedelta(days=14))
assert team_shared_goal.active_period(start) == s5['id']
assert mastery_progress.available(start)
limit = ARENA_MINIMUM_RATING_BY_INDEX[9]
assert 'recovery_beacon' not in unlocked_module_ids(limit, moment=start-tick)
assert 'recovery_beacon' not in unlocked_module_ids(limit-1, moment=start)
assert 'recovery_beacon' in unlocked_module_ids(limit, moment=start)
assert 'recovery_beacon' in unlocked_module_ids(limit, moment=utc(s5['ends_at']))
assert len(module_talent_options('recovery_beacon')) == 4
assert REGISTRY.reward('season_road', s5['id'], 40, {})['avatar_frame_id'] == 'relay_crown_frame'
assert REGISTRY.reward('team_tournament', '2027-04-19', 1, {})['team_emblem_id'] == 'supply_ward_sigil'
mail = active_season_transition_notices(closed, lambda: {s4['id']: closed.isoformat()})
assert mail[-1]['notice_id'] == 'season-transition-4-5'
print(f'S2–S5 budgets, S4 settlement gate, free Recovery Beacon unlock ({limit}), S5 event and rewards verified')
"""


def prepare(previous, destination, version_code):
    if not destination.is_relative_to(ROOT / "qa_reports"):
        raise ValueError("Candidate output must be isolated under qa_reports")
    identity = read_json(previous / "package.json")
    if identity["version"] != "2.7.0" or version_code <= identity["gridshard"]["androidVersionCode"]:
        raise ValueError("Expected reviewed 2.7.0 source and a newer Android version code")
    destination.mkdir(parents=True, exist_ok=False)
    for path in release_files():
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for path in CONTINUITY_FILES:
        shutil.copyfile(previous / path, destination / path)
    patch_identity(destination, VERSION, version_code)
    stage_module(destination)
    rewards = stage_rewards(destination, read_json(previous / "server/data/cosmetic_releases_v1.json"))
    stage_calendar(destination, rewards)
    stage_notices(destination)
    env = dict(os.environ, PYTHONPATH=str(destination / "server"), GRIDSHARD_RUNTIME_MODE="production",
               GRIDSHARD_SEASON_AUTO_CYCLES="1", GRIDSHARD_SEASON_STARTS_AT="2026-11-24T00:00:00Z",
               GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT="2026-11-24T00:00:00Z",
               GRIDSHARD_FREE_ECONOMY_FROM="2026-12-28T00:00:00Z")
    subprocess.run([sys.executable, "tools/prepare_liveops_rewards.py", "sync"], cwd=destination, env=env, check=True)
    with TemporaryDirectory(prefix="s5-verify-", dir=destination.parent) as runtime:
        subprocess.run([sys.executable, "-c", VERIFY], cwd=destination,
                       env=dict(env, GRIDSHARD_RUNTIME_DATA_DIR=runtime), check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed_s4_source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--version-code", type=int, required=True)
    args = parser.parse_args()
    prepare(args.reviewed_s4_source.resolve(), args.destination.resolve(), args.version_code)
