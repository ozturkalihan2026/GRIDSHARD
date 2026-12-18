"""Assemble the reviewed Season 9 calendar and reward stock in the 2.12.0 candidate."""
import argparse
from datetime import timedelta
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

from prepare_liveops_calendar import stage_rewards, write_document
from prepare_s2_release import read_json
from prepare_s4_candidate import iso
from prepare_s7_calendar_review import CALENDAR, CATALOG, DATA, ECONOMY, extend_rewards
from prepare_s9_module import ROOT, VERSION, WEEKLY_PATH, prepare as prepare_module
from app.liveops_calendar import BUDGET_SOURCES, LiveopsCalendar, propose, seal, utc
from app.release_announcements import validate as validate_announcements
from app.weekly_event_calendar import load_slots


DRAFT = ROOT / 'docs/planning/s9-liveops-opening-draft-v1.json'
RELEASE_AT = utc('2027-09-06T00:00:00Z')
NEXT_START = utc('2027-10-18T00:00:00Z')
NOTES_TR = ('Sezon 9’da Rastgele Deste, Kilit Denemesi, Ayna Devre ve Sekiz Hamle yer alıyor. '
            'Kilit Topu, Sezon 9 açıldığında Arena 6’da 1.700 zirve kupayla ücretsiz açılır. '
            'Sezon Yolu ve turnuvalara yeni kozmetik ödüller eklendi.')
NOTES_EN = ('Season 9 brings Random Deck, Lock Trial, Mirror Circuit, and Eight Deployments. '
            'Lock Cannon unlocks for free at 1,700 peak trophies in Arena 6 when Season 9 begins. '
            'Season Road and tournaments feature new cosmetic rewards.')


def stage_season(destination):
    data = destination / 'server/data'
    calendar_path = data / CALENDAR
    calendar = read_json(calendar_path)
    history = calendar['periods']
    draft = read_json(DRAFT)
    starts, ends = map(utc, (draft['starts_at_proposed'], draft['ends_at_proposed']))
    if ([row['season_number'] for row in history] != list(range(2, 9))
            or any(row['status'] != 'published' for row in history)
            or utc(history[-1]['ends_at']) != RELEASE_AT
            or starts - RELEASE_AT != timedelta(days=7) or NEXT_START - ends != timedelta(days=7)):
        raise ValueError('Unexpected Season 8 continuity or Season 9 intermission')

    catalog_path = data / CATALOG
    existing = read_json(catalog_path)
    draft['cosmetic_catalog'] = extend_rewards(existing, read_json(DATA / CATALOG), draft)
    profile = propose(draft)
    rewards = stage_rewards(draft, profile, now=RELEASE_AT)
    if rewards['releases'][:len(existing['releases'])] != existing['releases']:
        raise ValueError('Season 9 may not change a historical reward')
    write_document(catalog_path, rewards)

    weekly_path = destination / WEEKLY_PATH
    weekly = read_json(weekly_path)
    events = {row['week']: row['event'] for row in profile['opening_events']}
    actual = {row['week']: row for row in weekly['windows'] if row['season'] == 9}
    if {week: row['event'] for week, row in actual.items()} != events:
        raise ValueError('Season 9 slots do not match the reviewed plan')
    for row in actual.values():
        row['status'] = 'ready'
    load_slots(weekly)
    write_document(weekly_path, weekly)

    economy_path = data / ECONOMY
    economy = read_json(economy_path)
    economy['approved_seasons'].append(profile['id'])
    write_document(economy_path, economy)
    budget = {name: sha256((destination / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
              for name in BUDGET_SOURCES}
    calendar['periods'] = [seal({**row, 'budget_sources': budget}) for row in history]
    calendar['periods'].append(seal({**profile, 'status': 'published', 'budget_sources': budget}))
    calendar['next_season'] = {'number': 10, 'starts_at': iso(NEXT_START), 'intermission_days': 7}
    LiveopsCalendar(calendar)
    write_document(calendar_path, calendar)
    return starts


def stage_notes(destination, opens):
    data = destination / 'server/data'
    updates_path = data / 'game_updates.json'
    updates = read_json(updates_path)
    updates.append(dict(version=VERSION, release_date=RELEASE_AT.date().isoformat(),
                        publish_at=iso(RELEASE_AT), body_tr=NOTES_TR, body_en=NOTES_EN))
    write_document(updates_path, updates)

    notice_path = data / 'release_announcements_v1.json'
    notices = read_json(notice_path)
    notices['announcements'].append(dict(
        notice_id='preview-2-12-0-update', target_version=VERSION, min_server_version='2.11.0',
        status='published', delivery='system_mail', publish_at=iso(RELEASE_AT - timedelta(days=3)),
        expires_at=iso(opens), target_release_on=RELEASE_AT.date().isoformat(), season_starts_on=opens.date().isoformat(),
        title_tr='2.12.0 güncellemesi yaklaşıyor', title_en='Update 2.12.0 is coming',
        body_tr='2.12.0 güncellemesi 6 Eylül, Sezon 9 açılışı 13 Eylül için planlandı.',
        body_en='Update 2.12.0 is planned for September 6. Season 9 is scheduled to open September 13.',
        released_title_tr='Sezon 9 açılışı', released_title_en='Season 9 opening',
        released_body_tr=NOTES_TR, released_body_en=NOTES_EN))
    write_document(notice_path, validate_announcements(notices))


def prepare(previous, destination):
    prepare_module(previous, destination)
    starts = stage_season(destination)
    stage_notes(destination, starts)
    guard = destination / 'tools/release_guard.py'
    baseline = f'EXPECTED_VERSION="{read_json(ROOT / "package.json")["version"]}"'
    content = guard.read_text(encoding='utf-8')
    if content.count(baseline) != 1:
        raise ValueError('Unexpected release guard version')
    guard.write_text(content.replace(baseline, f'EXPECTED_VERSION="{VERSION}"'), encoding='utf-8')
    environment = dict(os.environ, GRIDSHARD_CLIENT_DIR=str(destination / 'client'))
    subprocess.run([sys.executable, 'tools/prepare_liveops_rewards.py', 'sync'], cwd=destination,
                   env=environment, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    prepare(args.previous.resolve(), args.destination.resolve())
