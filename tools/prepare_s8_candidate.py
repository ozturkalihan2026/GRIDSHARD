"""Prepare a local 2.11.0 candidate from the reviewed 2.10.0 sources."""
import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from prepare_s7_calendar_review import CALENDAR, CATALOG, DATA, ECONOMY, ROOT, WEEKLY, extend_rewards, read
from prepare_liveops_calendar import stage_rewards, write_document
from app.liveops_calendar import BUDGET_SOURCES, LiveopsCalendar, propose, seal, utc
from app.release_announcements import validate as validate_announcements
from package_release import assert_canonical_migration_bytes, release_files
from prepare_s2_release import patch_identity
from prepare_s4_candidate import CONTINUITY_FILES, iso


VERSION = '2.11.0'
RELEASE_ON = datetime(2027, 8, 2, tzinfo=timezone.utc)
DRAFT = ROOT / 'docs/planning/s8-liveops-opening-draft-v1.json'
NOTES_TR = ('Sekiz Hamle’de rakip çekirdeğini en fazla sekiz yerleştirmeyle yık. Devre Seferi’nin iki ödül '
            'rotasını keşfet. Yeni kozmetikler Sezon 8 ödüllerine katılıyor. Menüde çalan parçanın adı parça değiştiğinde görünür.')
NOTES_EN = ('Destroy the enemy core in up to eight deployments, explore two Circuit Expedition reward routes, '
            'and discover the new Season 8 cosmetics. The menu shows the track title whenever the song changes.')


def prepare_documents(previous):
    if read(previous / 'package.json')['version'] != '2.10.0':
        raise ValueError('Expected reviewed 2.10.0 sources')
    data = previous / 'server/data'
    calendar = read(data / CALENDAR)
    if [(row['season_number'], row['status']) for row in calendar['periods']] != [
            (number, 'published') for number in range(2, 8)]:
        raise ValueError('Expected published seasons 2 through 7 in order')
    profile = read(DRAFT)
    begins = utc(profile['starts_at_proposed'])
    if begins - utc(calendar['periods'][-1]['ends_at']) != timedelta(days=7):
        raise ValueError('Expected seven days between Seasons 7 and 8')
    history = read(data / CATALOG)
    profile['cosmetic_catalog'] = extend_rewards(history, read(DATA / CATALOG), profile)
    opening = propose(profile)
    rewards = stage_rewards(profile, opening, now=RELEASE_ON)
    assert rewards['releases'][:len(history['releases'])] == history['releases']
    economy = read(data / ECONOMY)
    economy['approved_seasons'].append(opening['id'])
    economy_bytes = (json.dumps(economy, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    budget = {name: sha256(economy_bytes if Path(name).name == ECONOMY else
                          (ROOT / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
              for name in BUDGET_SOURCES}
    calendar['periods'] = [seal({**row, 'budget_sources': budget}) for row in calendar['periods']]
    calendar['periods'].append(seal({**opening, 'status': 'published', 'budget_sources': budget}))
    calendar['next_season'] = {'number': 9, 'starts_at': '2027-09-13T00:00:00Z', 'intermission_days': 7}
    LiveopsCalendar(calendar)
    weekly = read(DATA / WEEKLY)
    baseline = read(data / WEEKLY)
    slots = {(8, row['week']): row['event'] for row in opening['opening_events']}
    for row in weekly['windows']:
        key = row['season'], row['week']
        if key in slots and row['event'] == slots[key]:
            row['status'] = 'ready'
    # Copy the earlier approved event dates and statuses from the previous candidate.
    weekly['windows'] = [row for row in baseline['windows'] if row['season'] < 8] + [
        row for row in weekly['windows'] if row['season'] >= 8]
    weekly['season_windows'] = baseline['season_windows']
    return {CALENDAR: calendar, CATALOG: rewards, ECONOMY: economy, WEEKLY: weekly}


def stage_notes(destination, opens):
    data = destination / 'server/data'
    target = data / 'game_updates.json'
    announcements = data / 'release_announcements_v1.json'
    updates = read(target)
    updates.append(dict(version=VERSION, release_date=RELEASE_ON.date().isoformat(), publish_at=iso(RELEASE_ON),
                        body_tr=NOTES_TR, body_en=NOTES_EN))
    write_document(target, updates)
    notices = read(announcements)
    notices['announcements'].append(dict(
        notice_id='preview-2-11-0-update', target_version=VERSION, min_server_version='2.10.0',
        status='published', delivery='system_mail', publish_at=iso(RELEASE_ON - timedelta(days=3)),
        expires_at=opens, target_release_on=RELEASE_ON.date().isoformat(), season_starts_on=opens[:10],
        title_tr='2.11.0 güncellemesi yaklaşıyor', title_en='Update 2.11.0 is coming',
        body_tr='2.11.0 güncellemesi 2 Ağustos, Sezon 8 açılışı 9 Ağustos için planlandı.',
        body_en='Update 2.11.0 is planned for August 2. Season 8 is scheduled to open August 9.',
        released_title_tr='Sezon 8 açılışı', released_title_en='Season 8 opening',
        released_body_tr=NOTES_TR, released_body_en=NOTES_EN))
    write_document(announcements, validate_announcements(notices))


def verify_staged(destination):
    from app import competition_control as control, eight_deployments_event, gate_defense_event
    from app import liveops_calendar, mirror_circuit_event, pve_expedition, version, weekly_event_calendar as weekly
    from app.client_compatibility import health_release_fields
    from app.cosmetic_releases import REGISTRY
    from app.season_transition_notices import active_season_transition_notices

    assert version.VERSION == VERSION
    assert {'2.9.0', '2.10.0', VERSION} <= set(health_release_fields(VERSION)['compatible_client_releases'])
    periods = list(liveops_calendar.load_calendar().periods.values())
    assert [period['season_number'] for period in periods] == list(range(2, 9))
    for period in periods:
        start = utc(period['starts_at'])
        assert liveops_calendar.content_ready(start, start), period['id']
    previous, season = periods[-2:]
    starts, ends, rest_starts = map(utc, (season['starts_at'], season['ends_at'], previous['ends_at']))
    checks = [
        ('mirror-circuit', mirror_circuit_event.open_period),
        ('gate-defense', gate_defense_event.open_period),
        ('circuit-expedition', lambda at: pve_expedition.available(at, scheduled=True)),
        ('eight-deployments', eight_deployments_event.open_period),
    ]
    control.confirm_s1_closeout()
    for period in periods[:-2]:
        control.confirm_followup_closeout(period['id'])
    assert not control.launch_status(starts)['active']
    assert not mirror_circuit_event.open_period(starts)
    control.confirm_followup_closeout(previous['id'])
    assert control.launch_status(starts)['active']
    assert control.launch_status(starts, team=True)['active']
    with patch.object(version, 'VERSION', '2.10.0'):
        assert not control.launch_status(starts)['active']
    with patch.dict(weekly.SLOTS, {(8, 4): ('eight-deployments', 'planned')}):
        assert not control.launch_status(starts)['active']
    second = timedelta(seconds=1)
    test_times = {rest_starts + timedelta(days=day) for day in range(43)}
    starts_by_week = [starts + weekly.WEEK * index for index in range(5)]
    test_times.update(point + offset for point in [rest_starts, *starts_by_week]
                      for offset in (-second, timedelta(0), second))
    max_concurrent = 0
    for at in sorted(test_times):
        expected_season = 7 if at < rest_starts else 8 if starts <= at < ends else None
        for team in (False, True):
            status = control.launch_status(at, team=team)
            assert status['active'] == (expected_season is not None), at
            if expected_season is not None:
                assert status['season_number'] == expected_season, at
        if rest_starts <= at < starts:
            assert utc(control.launch_status(at)['starts_at']) == starts
        if ends <= at < ends + weekly.WEEK:
            assert utc(control.launch_status(at)['starts_at']) == ends + weekly.WEEK
        active = []
        for index, (identity, available) in enumerate(checks):
            opens, closes = starts_by_week[index:index + 2]
            expected = opens <= at < closes
            active.append(bool(available(at)))
            assert active[-1] == expected, (identity, at)
            card = weekly.activity_window(identity, at, weekly.activity_periods(), active=active[-1])
            if rest_starts <= at < closes:
                assert utc(card['starts_at']) == opens and utc(card['ends_at']) == closes
        max_concurrent = max(max_concurrent, sum(active))
    assert max_concurrent == 1
    assert pve_expedition.route_reward_period(starts_by_week[2], scheduled=True)['id'] == season['id']
    assert pve_expedition.route_reward_period(starts_by_week[3], scheduled=True) is None
    assert REGISTRY.reward('season_road', season['id'], 20, {})['season_road_currency_bonus'] == {'flux_shards': 10}
    assert REGISTRY.reward('season_road', season['id'], 40, {})['avatar_frame_id'] == 'broken_prism_frame'
    assert REGISTRY.reward('season_leaderboard', season['id'], 1, {})['profile_background_id'] == 'night_fortress_background'
    assert REGISTRY.reward('weekly_tournament', '2027-W35', 1, {})['avatar_frame_id'] == 'twin_route_stamp_frame'
    assert REGISTRY.reward('team_tournament', '2027-08-09', 1, {})['team_emblem_id'] == 'route_union_sigil'
    notice_id = 'season-transition-7-8'
    assert all(row['notice_id'] != notice_id for row in active_season_transition_notices(starts, lambda: {}))
    settled = {previous['id']: iso(rest_starts)}
    notice, = (row for row in active_season_transition_notices(rest_starts, lambda: settled)
               if row['notice_id'] == notice_id)
    assert '9 Ağustos 2027, saat 03.00' in notice['body_tr'] and 'Kırık Prizma' in notice['body_tr']
    assert 'August 9, 2027 at 00:00 UTC' in notice['body_en'] and 'Broken Prism' in notice['body_en']
    artifact = {'release': VERSION, 'android_version_code': read(destination / 'package.json')['gridshard']['androidVersionCode'],
                'season': season['id'], 'season_start': iso(starts), 'season_end': iso(ends), 'rest_days': 7,
                'clock_checks': len(test_times), 'max_concurrent_events': max_concurrent, 'reward_sources': len(season['source_hashes']),
                'resource_budget': season['resource_budget'],
                'event_windows': {key: [iso(starts_by_week[index]), iso(starts_by_week[index+1])]
                                  for index, (key, _) in enumerate(checks)}}
    write_document(destination.parent / f'{destination.name}-verification.json', artifact)


def prepare(previous, destination, version_code):
    if ROOT / 'qa_reports' not in destination.parents:
        raise ValueError('Candidate output must stay under qa_reports')
    if version_code <= read(previous / 'package.json')['gridshard']['androidVersionCode']:
        raise ValueError('Version code must advance from 2.10.0')
    documents = prepare_documents(previous)
    paths = release_files()
    assert_canonical_migration_bytes(paths)
    destination.mkdir(parents=True, exist_ok=False)
    for path in paths:
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for name in CONTINUITY_FILES:
        if Path(name).name not in documents:
            shutil.copyfile(previous / name, destination / name)
    for name, document in documents.items():
        write_document(destination / 'server/data' / name, document)
    patch_identity(destination, VERSION, version_code)
    guard = destination / 'tools/release_guard.py'
    baseline = f'EXPECTED_VERSION="{read(ROOT / "package.json")["version"]}"'
    value = guard.read_text(encoding='utf-8')
    if value.count(baseline) != 1:
        raise ValueError('Unexpected source validation version')
    guard.write_text(value.replace(baseline, f'EXPECTED_VERSION="{VERSION}"'), encoding='utf-8')
    stage_notes(destination, documents[CALENDAR]['periods'][-1]['starts_at'])
    first = read(destination / 'server/data/first_season_launch_v1.json')['starts_at']
    with TemporaryDirectory(prefix='gridshard-s8-candidate-') as runtime:
        environment = dict(os.environ, PYTHONPATH=str(destination / 'server'), GRIDSHARD_RUNTIME_MODE='production',
                           GRIDSHARD_RUNTIME_DATA_DIR=runtime, GRIDSHARD_SEASON_STARTS_AT=first,
                           GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT=first, GRIDSHARD_SEASON_AUTO_CYCLES='1',
                           GRIDSHARD_FREE_ECONOMY_FROM=documents[ECONOMY]['earliest_effective_at'],
                           GRIDSHARD_PAUSE_NEW_CONTENT='', GRIDSHARD_CLIENT_DIR=str(destination / 'client'))
        for command in (['tools/prepare_liveops_rewards.py', 'sync'], ['tools/release_guard.py'],
                        ['tools/prepare_s8_candidate.py', '--verify-staged']):
            subprocess.run([sys.executable, *command], check=True, cwd=destination, env=environment)


if __name__ == '__main__':
    if sys.argv[1:] == ['--verify-staged']:
        verify_staged(ROOT)
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('previous', type=Path)
        parser.add_argument('destination', type=Path)
        parser.add_argument('--version-code', type=int, required=True)
        args = parser.parse_args()
        prepare(args.previous.resolve(), args.destination.resolve(), args.version_code)
