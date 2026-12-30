"""Stage GRIDSHARD 2.15.0 on top of the published 2.14.0 continuity data."""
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
from app.game.countershot_cannon import definition
from app.game.season12_events import SEASON_ID
from app.season_module_releases import validate_season_release
from app.liveops_calendar import BUDGET_SOURCES, LiveopsCalendar, propose, seal, utc
from app.release_announcements import validate as validate_announcements
from app.weekly_event_calendar import load_slots


VERSION = '2.15.0'
PREVIOUS = '2.14.0'
ARENA = 9
MANIFEST = 'server/data/season_module_releases_v2.json'
WEEKLY = 'server/data/weekly_events_v1.json'
DRAFT = ROOT / 'docs/planning/s12-liveops-opening-draft-v1.json'
RELEASE_AT = utc('2027-12-20T00:00:00Z')
NOTES_TR = ('Sezon 12’de Karşı Atış Denemesi, Ayna Devre, Devre Seferi ve Deste Bayrağı var. '
            'Karşı Atış Topu sezon açılışından itibaren Arena 9’da 3.150 zirve kupayla ücretsiz açılır. '
            'Sezon ödülleri Ters Akım, Karşı Darbe, Kış Atölyesi ve Kutup Devresi.')
NOTES_EN = ('Season 12 brings Countershot Trial, Mirror Circuit, Circuit Expedition and Deck Relay. '
            'Countershot Cannon unlocks for free at 3,150 peak trophies in Arena 9 when the season opens. '
            'Season rewards include Reverse Current, Counter Impact, Winter Workshop and Polar Circuit.')


def verify_media(destination, card):
    asset_root = destination / 'client/assets/ui/module-candidates-v1'
    directions = read_json(asset_root / f'{card.id}-directions.json')
    for key in ('frames', 'ready_frames'):
        frames = directions[key]
        if (directions['module_id'] != card.id or [frame['id'] for frame in frames] != [f'y{i:02}' for i in range(16)]
                or len({frame['sha256'] for frame in frames}) != 16
                or any(sha256((asset_root / frame['file']).read_bytes()).hexdigest() != frame['sha256'] for frame in frames)):
            raise ValueError(f'Countershot Cannon requires sixteen verified directions for {key}')
    audio = destination / 'client/assets/audio'
    for stem in tuple(f'countershot_cannon-{cue}' for cue in ('charge-1', 'charge-2', 'ready', 'normal', 'release')):
        for prefix, extension in (('', 'wav'), ('mobile/', 'ogg'), ('mobile/', 'm4a')):
            if not (audio / f'{prefix}candidates-v1/{stem}.{extension}').is_file():
                raise ValueError(f'Season 12 audio missing: {stem}.{extension}')


def stage_module(destination):
    card = definition()
    verify_media(destination, card)
    manifest_path = destination / MANIFEST
    manifest = read_json(manifest_path)
    roster_path = destination / 'server/data/module_roster_v2.json'
    roster = read_json(roster_path)
    previous_ids = {module['id'] for module in roster['modules']}
    release, = (row for row in read_json(ROOT / MANIFEST)['roadmap'] if row['season_offset'] == 11)
    planned, = release['modules']
    if planned['id'] != card.id or planned['arena_unlock'] != ARENA or card.id in previous_ids:
        raise ValueError('Unexpected Countershot Cannon release or Arena 9 assignment')
    planned['release_checks'] = dict.fromkeys(manifest['policy']['release_requires'], True)
    release.update(status='published', season_id=SEASON_ID, season_number=12, free_economy_revision=1)
    validate_season_release(release, existing_ids=previous_ids)
    manifest['roadmap'] = [row for row in manifest['roadmap'] if row['season_offset'] != 11] + [release]
    write_document(manifest_path, manifest)
    spec = dict(id=card.id, name_tr=card.name_tr, name_en='Countershot Cannon', category=card.combat_class,
                rarity=card.rarity, current_cost=card.current_cost, max_hp=card.max_hp, base_damage=card.base_damage,
                cooldown_ms=card.cooldown_ms, legacy_target_category=card.category, one_job=card.description_tr,
                candidate_effect='4 sn içinde 3 isabet · 58 ham hasar · 7 sn bekleme',
                rarity_signature=card.signature_mechanic, visible_feedback=card.telegraph_tr, counterplay=card.counterplay_tr,
                parameters=card.runtime_parameters, runtime_status='main_game', art_status='runtime_registered')
    roster['modules'].append(spec)
    write_document(roster_path, roster)
    public = dict(spec, unlock_arena=ARENA, unlock_trophies=ARENA_MINIMUM_RATING_BY_INDEX[ARENA], source_release=SEASON_ID)
    with (destination / 'client/src/canon-data.js').open('a', encoding='utf-8', newline='\n') as stream:
        stream.write('\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'
                     + json.dumps(public, ensure_ascii=False) + ']);\n')


def stage_season(previous, destination):
    data = destination / 'server/data'
    draft = read_json(DRAFT)
    starts, ends = map(utc, (draft['starts_at_proposed'], draft['ends_at_proposed']))
    calendar = read_json(data / CALENDAR)
    history = calendar['periods']
    if ([row['season_number'] for row in history] != list(range(2, 12))
            or any(row['status'] != 'published' for row in history)
            or utc(history[-1]['ends_at']) != RELEASE_AT or starts - RELEASE_AT != timedelta(days=7)
            or ends - starts != timedelta(weeks=4)
            or calendar.get('next_season') != {'number': 12, 'starts_at': iso(starts), 'intermission_days': 7}):
        raise ValueError('Season 11 closeout and Season 12 intermission do not match the approved plan')
    historical = read_json(data / CATALOG)
    draft['cosmetic_catalog'] = extend_rewards(historical, read_json(DATA / CATALOG), draft)
    profile = propose(draft)
    awards = stage_rewards(draft, profile, now=RELEASE_AT)
    if awards['releases'][:len(historical['releases'])] != historical['releases']:
        raise ValueError('Season 12 cannot change a historical reward')
    write_document(data / CATALOG, awards)

    weekly = read_json(previous / WEEKLY)
    planned = load_slots(read_json(ROOT / WEEKLY))
    required = {(12, row['week']): (row['event'], 'planned') for row in profile['opening_events']}
    if {key: value for key, value in planned.items() if key[0] == 12} != required:
        raise ValueError('Season 12 requires four reviewed event windows')
    weekly['windows'] = [row for row in weekly['windows'] if row['season'] < 12] + [
        dict(row, season=12, status='ready') for row in profile['opening_events']]
    write_document(destination / WEEKLY, weekly)
    economy = read_json(data / ECONOMY)
    economy['approved_seasons'].append(profile['id'])
    write_document(data / ECONOMY, economy)
    budget = {name: sha256((destination / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
              for name in BUDGET_SOURCES}
    calendar['periods'] = [seal({**row, 'budget_sources': budget}) for row in history] + [
        seal({**profile, 'status': 'published', 'budget_sources': budget})]
    calendar.pop('next_season')
    LiveopsCalendar(calendar)
    write_document(data / CALENDAR, calendar)
    updates = read_json(data / 'game_updates.json')
    updates.append(dict(version=VERSION, release_date=RELEASE_AT.date().isoformat(), publish_at=iso(RELEASE_AT),
                        body_tr=NOTES_TR, body_en=NOTES_EN))
    write_document(data / 'game_updates.json', updates)
    notices = read_json(data / 'season_transition_notices_v1.json')
    notices['notices'].append(dict(notice_id='season-transition-11-12', status='published', publish_at=iso(RELEASE_AT),
                                   finished_season_id=history[-1]['id'], next_season_id=profile['id'],
                                   rewards_tr=NOTES_TR, rewards_en=NOTES_EN))
    write_document(data / 'season_transition_notices_v1.json', notices)
    stage_release_notice(data, starts)


def stage_release_notice(data, starts):
    path = data / 'release_announcements_v1.json'
    notices = read_json(path)
    notices['announcements'].append(dict(
        notice_id='preview-2-15-0-update', target_version=VERSION, min_server_version=PREVIOUS,
        status='published', delivery='system_mail', publish_at=iso(RELEASE_AT - timedelta(days=3)),
        expires_at=iso(starts), target_release_on=RELEASE_AT.date().isoformat(), season_starts_on=starts.date().isoformat(),
        title_tr='2.15.0 güncellemesi yaklaşıyor', title_en='Update 2.15.0 is coming',
        body_tr='2.15.0 güncellemesi 20 Aralık, Sezon 12 açılışı 27 Aralık için planlandı.',
        body_en='Update 2.15.0 is planned for December 20. Season 12 is scheduled to open December 27.',
        released_title_tr='Sezon 12 açılışı', released_title_en='Season 12 opening',
        released_body_tr=NOTES_TR, released_body_en=NOTES_EN))
    write_document(path, validate_announcements(notices))


def prepare(previous, destination):
    if ROOT / 'qa_reports' not in destination.parents:
        raise ValueError('Candidate output must stay under qa_reports')
    identity = read_json(previous / 'package.json')
    if identity['version'] != PREVIOUS or identity['gridshard']['androidVersionCode'] != 28:
        raise ValueError('Expected the published 2.14.0 source candidate')
    paths = release_files()
    assert_canonical_migration_bytes(paths)
    destination.mkdir(parents=True, exist_ok=False)
    for source in paths:
        target = destination / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for path in (*CONTINUITY_FILES, f'server/data/{CATALOG}'):
        shutil.copyfile(previous / path, destination / path)
    stage_module(destination)
    stage_season(previous, destination)
    patch_identity(destination, VERSION, identity['gridshard']['androidVersionCode'] + 1)
    guard = destination / 'tools/release_guard.py'
    baseline = f'EXPECTED_VERSION="{read_json(ROOT / "package.json")["version"]}"'
    actual = guard.read_text(encoding='utf-8')
    if actual.count(baseline) != 1:
        raise ValueError('Unexpected release guard version')
    guard.write_text(actual.replace(baseline, f'EXPECTED_VERSION="{VERSION}"'), encoding='utf-8')
    subprocess.run([sys.executable, '-B', 'tools/prepare_liveops_rewards.py', 'sync'], cwd=destination,
                   env=dict(os.environ, GRIDSHARD_CLIENT_DIR=str(destination / 'client')), check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    prepare(args.previous.resolve(), args.destination.resolve())
