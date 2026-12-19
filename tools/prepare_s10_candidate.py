"""Assemble GRIDSHARD 2.13.0 with reviewed Season 10 data in a local candidate."""
import argparse
from datetime import timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from prepare_liveops_calendar import ROOT, stage_rewards, write_document
from package_release import assert_canonical_migration_bytes, release_files
from prepare_s2_release import patch_identity, read_json
from prepare_s4_candidate import CONTINUITY_FILES, iso
from prepare_s7_calendar_review import CALENDAR, CATALOG, DATA, ECONOMY, extend_rewards
from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX
from app.game.impact_brace import BOND_MS, CYCLE_MS, TRANSFER_LIMIT, TRANSFER_PERCENT, definition
from app.game.signal_line import SEASON_ID
from app.liveops_calendar import BUDGET_SOURCES, LiveopsCalendar, propose, seal, utc
from app.release_announcements import validate as validate_announcements
from app.season_module_releases import validate_season_release
from app.weekly_event_calendar import load_slots


VERSION = '2.13.0'
PREVIOUS = '2.12.0'
ARENA = 8
RELEASE_AT = utc('2027-10-11T00:00:00Z')
NEXT_START = utc('2027-11-22T00:00:00Z')
DRAFT = ROOT / 'docs/planning/s10-liveops-opening-draft-v1.json'
MANIFEST = 'server/data/season_module_releases_v2.json'
WEEKLY = 'server/data/weekly_events_v1.json'
NOTES_TR = ('Sezon 10’da Koruma Rotası, Payanda Denemesi, Takım İkmali ve Sinyal Hattı var. '
            'Darbe Payandası Arena 8’de 2.650 zirve kupayla ücretsiz açılır. Çelik Bağ, Payanda Tacı, '
            'Siper Çizgisi ve Bağlı Kalkanlar sezon ödüllerine eklendi.')
NOTES_EN = ('Season 10 brings Protection Route, Brace Trial, Team Supply, and Signal Line. '
            'Impact Brace unlocks for free at 2,650 peak trophies in Arena 8. Season rewards include '
            'Steel Bond, Brace Crown, Bulwark Line, and Linked Shields.')


def verify_media(destination, card):
    asset_root = destination / 'client/assets/ui/module-candidates-v1'
    directions = read_json(asset_root / f'{card.id}-directions.json')
    frames = directions['frames']
    if (directions['module_id'] != card.id or [frame['id'] for frame in frames] != [f'y{i:02}' for i in range(16)]
            or len({frame['sha256'] for frame in frames}) != 16
            or any(sha256((asset_root / frame['file']).read_bytes()).hexdigest() != frame['sha256'] for frame in frames)):
        raise ValueError('Impact Brace requires all sixteen verified directions')
    audio = destination / 'client/assets/audio'
    for stem in ('impact_brace-latch', 'impact_brace-transfer', 'impact_brace-release', 'signal_line-zone'):
        for prefix, extension in (('', 'wav'), ('mobile/', 'ogg'), ('mobile/', 'm4a')):
            if not (audio / f'{prefix}candidates-v1/{stem}.{extension}').is_file():
                raise ValueError(f'Season 10 audio missing: {stem}.{extension}')


def stage_module(destination):
    card = definition()
    verify_media(destination, card)
    manifest_path = destination / MANIFEST
    manifest = read_json(manifest_path)
    roster_path = destination / 'server/data/module_roster_v2.json'
    roster = read_json(roster_path)
    previous_ids = {module['id'] for module in roster['modules']}
    release, = (row for row in read_json(ROOT / MANIFEST)['roadmap'] if row['season_offset'] == 9)
    planned, = release['modules']
    if planned['id'] != card.id or planned['arena_unlock'] != ARENA or card.id in previous_ids:
        raise ValueError('Unexpected Impact Brace release or Arena 8 assignment')
    planned['release_checks'] = dict.fromkeys(manifest['policy']['release_requires'], True)
    release.update(status='published', season_id=SEASON_ID, season_number=10, free_economy_revision=1)
    validate_season_release(release, existing_ids=previous_ids)
    manifest['roadmap'] = [row for row in manifest['roadmap'] if row['season_offset'] != 9] + [release]
    write_document(manifest_path, manifest)
    spec = dict(id=card.id, name_tr=card.name_tr, name_en='Impact Brace', category=card.combat_class,
                rarity=card.rarity, current_cost=card.current_cost, max_hp=card.max_hp, base_damage=card.base_damage,
                cooldown_ms=card.cooldown_ms, legacy_target_category=card.category, one_job=card.description_tr,
                candidate_effect=f'{CYCLE_MS / 1000:g} sn dolum · {BOND_MS / 1000:g} sn bağ · %{TRANSFER_PERCENT} · {TRANSFER_LIMIT} CAN',
                rarity_signature=card.signature_mechanic, visible_feedback=card.telegraph_tr, counterplay=card.counterplay_tr,
                parameters=card.runtime_parameters, runtime_status='main_game', art_status='runtime_registered')
    roster['modules'].append(spec)
    write_document(roster_path, roster)
    public = dict(spec, unlock_arena=ARENA, unlock_trophies=ARENA_MINIMUM_RATING_BY_INDEX[ARENA], source_release=SEASON_ID)
    with (destination / 'client/src/canon-data.js').open('a', encoding='utf-8', newline='\n') as stream:
        stream.write('\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'
                     + json.dumps(public, ensure_ascii=False) + ']);\n')


def stage_season(destination):
    data = destination / 'server/data'
    calendar_path = data / CALENDAR
    calendar = read_json(calendar_path)
    history = calendar['periods']
    draft = read_json(DRAFT)
    starts, ends = map(utc, (draft['starts_at_proposed'], draft['ends_at_proposed']))
    if ([row['season_number'] for row in history] != list(range(2, 10))
            or any(row['status'] != 'published' for row in history)
            or utc(history[-1]['ends_at']) != RELEASE_AT
            or starts - RELEASE_AT != timedelta(days=7) or NEXT_START - ends != timedelta(days=7)):
        raise ValueError('Unexpected Season 9 continuity or Season 10 intermission')
    catalog_path = data / CATALOG
    historical = read_json(catalog_path)
    draft['cosmetic_catalog'] = extend_rewards(historical, read_json(DATA / CATALOG), draft)
    profile = propose(draft)
    awards = stage_rewards(draft, profile, now=RELEASE_AT)
    if awards['releases'][:len(historical['releases'])] != historical['releases']:
        raise ValueError('Season 10 may not modify a historical reward')
    write_document(catalog_path, awards)
    slots = load_slots(read_json(destination / WEEKLY))
    required = {(10, row['week']): (row['event'], 'ready') for row in profile['opening_events']}
    if {key: value for key, value in slots.items() if key[0] == 10} != required:
        raise ValueError('Season 10 needs its four exact ready event slots')
    economy_path = data / ECONOMY
    economy = read_json(economy_path)
    economy['approved_seasons'].append(SEASON_ID)
    write_document(economy_path, economy)
    budget = {name: sha256((destination / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
              for name in BUDGET_SOURCES}
    calendar['periods'] = [seal({**row, 'budget_sources': budget}) for row in history]
    calendar['periods'].append(seal({**profile, 'status': 'published', 'budget_sources': budget}))
    calendar['next_season'] = {'number': 11, 'starts_at': iso(NEXT_START), 'intermission_days': 7}
    LiveopsCalendar(calendar)
    write_document(calendar_path, calendar)
    return starts


def stage_notes(destination, starts):
    data = destination / 'server/data'
    update_path = data / 'game_updates.json'
    updates = read_json(update_path)
    updates.append(dict(version=VERSION, release_date=RELEASE_AT.date().isoformat(), publish_at=iso(RELEASE_AT),
                        body_tr=NOTES_TR, body_en=NOTES_EN))
    write_document(update_path, updates)
    notice_path = data / 'release_announcements_v1.json'
    notices = read_json(notice_path)
    notices['announcements'].append(dict(
        notice_id='preview-2-13-0-update', target_version=VERSION, min_server_version=PREVIOUS,
        status='published', delivery='system_mail', publish_at=iso(RELEASE_AT - timedelta(days=3)),
        expires_at=iso(starts), target_release_on=RELEASE_AT.date().isoformat(), season_starts_on=starts.date().isoformat(),
        title_tr='2.13.0 güncellemesi yaklaşıyor', title_en='Update 2.13.0 is coming',
        body_tr='2.13.0 güncellemesi 11 Ekim, Sezon 10 açılışı 18 Ekim için planlandı.',
        body_en='Update 2.13.0 is planned for October 11. Season 10 is scheduled to open October 18.',
        released_title_tr='Sezon 10 açılışı', released_title_en='Season 10 opening',
        released_body_tr=NOTES_TR, released_body_en=NOTES_EN))
    write_document(notice_path, validate_announcements(notices))
    transition_path = data / 'season_transition_notices_v1.json'
    transition = read_json(transition_path)
    transition['notices'].append(dict(notice_id='season-transition-9-10', status='published',
        publish_at=iso(RELEASE_AT), finished_season_id='gridshard_2027_09_13', next_season_id=SEASON_ID,
        rewards_tr=NOTES_TR, rewards_en=NOTES_EN))
    write_document(transition_path, transition)


def prepare(previous, destination):
    if ROOT / 'qa_reports' not in destination.parents:
        raise ValueError('Candidate output must stay under qa_reports')
    identity = read_json(previous / 'package.json')
    if identity['version'] != PREVIOUS or identity['gridshard']['androidVersionCode'] != 26:
        raise ValueError('Expected the reviewed 2.12.0 source candidate')
    paths = release_files()
    assert_canonical_migration_bytes(paths)
    destination.mkdir(parents=True, exist_ok=False)
    for path in paths:
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for name in (*CONTINUITY_FILES, 'server/data/cosmetic_releases_v1.json'):
        shutil.copyfile(previous / name, destination / name)
    weekly = read_json(ROOT / WEEKLY)
    approved = read_json(previous / WEEKLY)
    weekly['windows'] = [row for row in approved['windows'] if row['season'] < 10] + [
        row for row in weekly['windows'] if row['season'] >= 10]
    weekly['season_windows'] = approved['season_windows']
    write_document(destination / WEEKLY, weekly)
    stage_module(destination)
    starts = stage_season(destination)
    stage_notes(destination, starts)
    patch_identity(destination, VERSION, identity['gridshard']['androidVersionCode'] + 1)
    guard = destination / 'tools/release_guard.py'
    baseline = f'EXPECTED_VERSION="{read_json(ROOT / "package.json")["version"]}"'
    actual = guard.read_text(encoding='utf-8')
    if actual.count(baseline) != 1:
        raise ValueError('Unexpected release guard version')
    guard.write_text(actual.replace(baseline, f'EXPECTED_VERSION="{VERSION}"'), encoding='utf-8')
    environment = dict(os.environ, GRIDSHARD_CLIENT_DIR=str(destination / 'client'))
    subprocess.run([sys.executable, '-B', 'tools/prepare_liveops_rewards.py', 'sync'], cwd=destination,
                   env=environment, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    prepare(args.previous.resolve(), args.destination.resolve())
