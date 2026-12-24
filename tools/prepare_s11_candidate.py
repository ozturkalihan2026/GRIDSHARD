"""Stage GRIDSHARD 2.14.0 on top of the published 2.13.0 continuity data."""
import argparse
from datetime import timedelta
from hashlib import sha256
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
from app.liveops_calendar import BUDGET_SOURCES, LiveopsCalendar, propose, seal, utc
from app.release_announcements import validate as validate_announcements
from app.weekly_event_calendar import load_slots


VERSION = '2.14.0'
PREVIOUS = '2.13.0'
WEEKLY = 'server/data/weekly_events_v1.json'
DRAFT = ROOT / 'docs/planning/s11-liveops-opening-draft-v1.json'
RELEASE_AT = utc('2027-11-15T00:00:00Z')
NEXT_START = utc('2027-12-27T00:00:00Z')
NOTES_TR = ('Sezon 11’de Akım Fırtınası, Kapı Savunması, Günün Koşusu, Kırılma Noktası ve Sinyal Hattı var. '
            'Kırılma Noktası’nda iki ayrı hattı kazanınca İki Hat rozeti açılır. '
            'Sezon ödülleri Rezonans Halkası, Titreşim Tacı ve Son Vuruş.')
NOTES_EN = ('Season 11 brings Current Storm, Gate Defense, Daily Run, Breakpoint and Signal Line. '
            'Win both Breakpoint routes to earn the Two Lines badge. '
            'Season rewards include Resonance Ring, Vibration Crown and Final Strike.')


def stage_season(previous, destination):
    data = destination / 'server/data'
    draft = read_json(DRAFT)
    starts, ends = map(utc, (draft['starts_at_proposed'], draft['ends_at_proposed']))
    calendar = read_json(data / CALENDAR)
    history = calendar['periods']
    if ([row['season_number'] for row in history] != list(range(2, 11))
            or any(row['status'] != 'published' for row in history)
            or utc(history[-1]['ends_at']) != RELEASE_AT or starts - RELEASE_AT != timedelta(days=7)
            or NEXT_START - ends != timedelta(days=7)
            or calendar.get('next_season') != {'number': 11, 'starts_at': iso(starts), 'intermission_days': 7}):
        raise ValueError('Season 10 closeout and Season 11 intermission do not match the approved plan')
    historical = read_json(data / CATALOG)
    draft['cosmetic_catalog'] = extend_rewards(historical, read_json(DATA / CATALOG), draft)
    profile = propose(draft)
    awards = stage_rewards(draft, profile, now=RELEASE_AT)
    if awards['releases'][:len(historical['releases'])] != historical['releases']:
        raise ValueError('Season 11 cannot change a historical reward')
    write_document(data / CATALOG, awards)

    weekly = read_json(previous / WEEKLY)
    planned = load_slots(read_json(ROOT / WEEKLY))
    required = {(11, row['week']): (row['event'], 'planned') for row in profile['opening_events']}
    if {key: value for key, value in planned.items() if key[0] == 11} != required:
        raise ValueError('Season 11 requires four reviewed event windows')
    weekly['windows'] = [row for row in weekly['windows'] if row['season'] < 11] + [
        dict(row, season=11, status='ready') for row in profile['opening_events']]
    write_document(destination / WEEKLY, weekly)
    economy = read_json(data / ECONOMY)
    economy['approved_seasons'].append(profile['id'])
    write_document(data / ECONOMY, economy)
    budget = {name: sha256((destination / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
              for name in BUDGET_SOURCES}
    calendar['periods'] = [seal({**row, 'budget_sources': budget}) for row in history] + [
        seal({**profile, 'status': 'published', 'budget_sources': budget})]
    calendar['next_season'] = {'number': 12, 'starts_at': iso(NEXT_START), 'intermission_days': 7}
    LiveopsCalendar(calendar)
    write_document(data / CALENDAR, calendar)
    updates = read_json(data / 'game_updates.json')
    updates.append(dict(version=VERSION, release_date=RELEASE_AT.date().isoformat(), publish_at=iso(RELEASE_AT),
                        body_tr=NOTES_TR, body_en=NOTES_EN))
    write_document(data / 'game_updates.json', updates)
    notices = read_json(data / 'season_transition_notices_v1.json')
    notices['notices'].append(dict(notice_id='season-transition-10-11', status='published', publish_at=iso(RELEASE_AT),
                                   finished_season_id=history[-1]['id'], next_season_id=profile['id'],
                                   rewards_tr=NOTES_TR, rewards_en=NOTES_EN))
    write_document(data / 'season_transition_notices_v1.json', notices)
    stage_release_notice(data, starts)


def stage_release_notice(data, starts):
    path = data / 'release_announcements_v1.json'
    notices = read_json(path)
    notices['announcements'].append(dict(
        notice_id='preview-2-14-0-update', target_version=VERSION, min_server_version=PREVIOUS,
        status='published', delivery='system_mail', publish_at=iso(RELEASE_AT - timedelta(days=3)),
        expires_at=iso(starts), target_release_on=RELEASE_AT.date().isoformat(), season_starts_on=starts.date().isoformat(),
        title_tr='2.14.0 güncellemesi yaklaşıyor', title_en='Update 2.14.0 is coming',
        body_tr='2.14.0 güncellemesi 15 Kasım, Sezon 11 açılışı 22 Kasım için planlandı.',
        body_en='Update 2.14.0 is planned for November 15. Season 11 is scheduled to open November 22.',
        released_title_tr='Sezon 11 açılışı', released_title_en='Season 11 opening',
        released_body_tr=NOTES_TR, released_body_en=NOTES_EN))
    write_document(path, validate_announcements(notices))


def prepare(previous, destination):
    if ROOT / 'qa_reports' not in destination.parents:
        raise ValueError('Candidate output must stay under qa_reports')
    identity = read_json(previous / 'package.json')
    if identity['version'] != PREVIOUS or identity['gridshard']['androidVersionCode'] != 27:
        raise ValueError('Expected the published 2.13.0 source candidate')
    paths = release_files()
    assert_canonical_migration_bytes(paths)
    destination.mkdir(parents=True, exist_ok=False)
    for source in paths:
        target = destination / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    for path in (*CONTINUITY_FILES, f'server/data/{CATALOG}'):
        shutil.copyfile(previous / path, destination / path)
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
