"""Rehearse the 2.10.0 calendar on top of a reviewed 2.9.0 source snapshot."""
import argparse
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from prepare_liveops_calendar import ROOT, stage_rewards, write_document
from app import competition_control as control, cosmetic_releases, first_season_profile
from app import free_economy_rewards, liveops_calendar, module_roster, season_module_releases, version
from app import breakpoint_event, current_storm_event, team_shared_goal, weekly_event_calendar as events
from app.liveops_calendar import LiveopsCalendar, expected_sources, propose, seal, utc


DRAFT = ROOT / 'docs/planning/s7-liveops-opening-draft-v1.json'
NEXT_DRAFT = ROOT / 'docs/planning/s8-liveops-opening-draft-v1.json'
DATA = ROOT / 'server/data'
CATALOG = 'cosmetic_releases_v1.json'
CALENDAR = 'liveops_calendar_v1.json'
ECONOMY = 'free_economy_rewards_v1.json'
WEEKLY = 'weekly_events_v1.json'
VERSION = '2.10.0'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def extend_rewards(previous, draft, profile):
    start = utc(profile['starts_at_proposed'])
    keys = set(expected_sources(start))
    releases = [row for row in draft['releases'] if (row['source'], row['period_id']) in keys]
    items = {identity for release in releases for placement in release['placements']
             for identity in placement['cosmetics'].values()}
    art = [row for row in draft['items'] if row['id'] in items]
    themes = {row['theme'] for row in art} - {row['id'] for row in previous['themes']}
    return {**previous, 'releases': [*previous['releases'], *releases], 'items': [*previous['items'], *art],
            'themes': [*previous['themes'], *(row for row in draft['themes'] if row['id'] in themes)]}


def prepare_documents(source):
    if read(source / 'package.json')['version'] != '2.9.0':
        raise ValueError('Expected the reviewed 2.9.0 source snapshot')
    base = source / 'server/data'
    calendar = read(base / CALENDAR)
    if [(row['season_number'], row['status']) for row in calendar['periods']] != [
            (number, 'published') for number in range(2, 7)]:
        raise ValueError('Expected published seasons 2 through 6 in order')
    profile = read(DRAFT)
    start = utc(profile['starts_at_proposed'])
    if start - utc(calendar['periods'][-1]['ends_at']) != timedelta(days=14):
        raise ValueError('Season 7 must start after the 14-day break')
    previous_rewards = read(base / CATALOG)
    profile['cosmetic_catalog'] = extend_rewards(previous_rewards, read(DATA / CATALOG), profile)
    opening = propose(profile)
    rewards = stage_rewards(profile, opening, now=start - timedelta(days=1))
    assert rewards['releases'][:len(previous_rewards['releases'])] == previous_rewards['releases']

    economy = read(base / ECONOMY)
    economy['approved_seasons'].append(opening['id'])
    economy_text = json.dumps(economy, ensure_ascii=False, indent=2) + '\n'
    budget = {name: sha256((economy_text.encode() if Path(name).name == ECONOMY else
                            (ROOT / name).read_bytes().replace(b'\r\n', b'\n'))).hexdigest()
              for name in liveops_calendar.BUDGET_SOURCES}
    calendar['periods'] = [seal({**row, 'budget_sources': budget}) for row in calendar['periods']]
    calendar['periods'].append(seal({**opening, 'status': 'published', 'budget_sources': budget}))
    next_season = read(NEXT_DRAFT)
    next_start = utc(next_season['starts_at_proposed'])
    rest = next_start - utc(opening['ends_at'])
    if next_season['season_number'] != 8 or rest != timedelta(days=7):
        raise ValueError('Expected the seven-day Season 8 intermission')
    calendar['next_season'] = {'number': 8, 'starts_at': next_season['starts_at_proposed'], 'intermission_days': rest.days}

    weekly = read(DATA / WEEKLY)
    previous_weekly = read(base / WEEKLY)
    assert [row for row in weekly['windows'] if row['season'] < 7] == [
        row for row in previous_weekly['windows'] if row['season'] < 7]
    assert weekly['season_windows'] == previous_weekly['season_windows']
    reviewed = {(7, row['week']): row['event'] for row in opening['opening_events']}
    for row in weekly['windows']:
        key = row['season'], row['week']
        if reviewed.get(key) == row['event']:
            row['status'] = 'ready'
    return {CALENDAR: calendar, CATALOG: rewards, ECONOMY: economy, WEEKLY: weekly}, budget


def verify(source, documents, budget, runtime_dir):
    base = source / 'server/data'
    calendar = LiveopsCalendar(documents[CALENDAR])
    s6, s7 = documents[CALENDAR]['periods'][-2:]
    s1 = read(base / 'first_season_launch_v1.json')
    registry = cosmetic_releases.CosmeticReleaseRegistry(documents[CATALOG])
    first_season_profile.validate_profile(s1, cosmetics=registry)
    slots = events.load_slots(documents[WEEKLY])
    season_windows = events.load_season_windows(documents[WEEKLY])
    start, end, s6_end = map(utc, (s7['starts_at'], s7['ends_at'], s6['ends_at']))
    second = timedelta(seconds=1)
    env = {'GRIDSHARD_RUNTIME_MODE': 'production', 'GRIDSHARD_SEASON_AUTO_CYCLES': '1',
           'GRIDSHARD_RUNTIME_DATA_DIR': str(runtime_dir), 'GRIDSHARD_PAUSE_NEW_CONTENT': '',
           'GRIDSHARD_SEASON_STARTS_AT': s1['starts_at'], 'GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT': s1['starts_at'],
           'GRIDSHARD_FREE_ECONOMY_FROM': documents[ECONOMY]['earliest_effective_at']}
    roster = read(base / 'module_roster_v2.json')['modules']
    checks = {'breakpoint': breakpoint_event.open_period, 'current-storm': current_storm_event.available,
              'team-supply': team_shared_goal.weekend_period}
    expected = {'current-storm': (start, start + events.WEEK),
                'breakpoint': (start + events.WEEK, start + 2 * events.WEEK),
                'team-supply': (start + timedelta(days=18), start + 3 * events.WEEK)}
    with (patch.dict(control.os.environ, env), patch.object(control, '_s1_closeout_verified', False),
          patch.object(control, '_followup_closeouts', set()), patch.object(first_season_profile, 'PROFILE', s1),
          patch.object(first_season_profile, 'REGISTRY', registry), patch.object(cosmetic_releases, 'REGISTRY', registry),
          patch.object(liveops_calendar, 'load_calendar', lambda: calendar),
          patch.object(events, 'load_calendar', lambda: calendar), patch.object(events, 'SLOTS', slots),
          patch.object(events, 'SEASON_WINDOWS', season_windows),
          patch.object(liveops_calendar, 'budget_sources', lambda: budget),
          patch.object(free_economy_rewards, 'POLICY', documents[ECONOMY]), patch.object(version, 'VERSION', VERSION),
          patch.object(module_roster, 'MODULE_SPECS', {row['id']: row for row in roster}),
          patch.object(season_module_releases, 'MANIFEST', read(base / 'season_module_releases_v2.json'))):
        periods = events.activity_periods()
        assert [row['season_number'] for row in periods] == list(range(1, 8))
        for period in periods[1:]:
            at = utc(period['starts_at'])
            assert liveops_calendar.content_ready(at, at), period['id']
        control.confirm_s1_closeout()
        for period in periods[1:-2]:
            control.confirm_followup_closeout(period['id'])
        assert not control.launch_status(start)['active']
        assert not checks['current-storm'](start)
        control.confirm_followup_closeout(s6['id'])
        for team in (False, True):
            for day in range(14):
                closed = control.launch_status(s6_end + timedelta(days=day), team=team)
                assert closed['intermission'] and not closed['active'] and utc(closed['starts_at']) == start
            assert not control.launch_status(start - second, team=team)['active']
            assert control.launch_status(start, team=team)['active']
            assert control.launch_status(end - second, team=team)['active']
            assert not control.launch_status(end, team=team)['active']
            assert control.launch_status(end, team=team)['starts_at'] == documents[CALENDAR]['next_season']['starts_at']
            with patch.object(version, 'VERSION', '2.9.0'):
                assert not control.launch_status(start, team=team)['active']
        with patch.dict(slots, {(7, 2): ('breakpoint', 'planned')}):
            assert not control.launch_status(start)['active']

        boundaries = {s6_end, end, *(moment for bounds in expected.values() for moment in bounds)}
        moments = {point + delta for point in boundaries for delta in (-second, timedelta(0), second)}
        moments.update(s6_end + timedelta(days=day) for day in range((end - s6_end).days + 1))
        active_counts = []
        for moment in sorted(moments):
            active_counts.append(0)
            for identity, (opens, closes) in expected.items():
                active = opens <= moment < closes
                assert bool(checks[identity](moment)) == active, (identity, moment)
                active_counts[-1] += active
                card = events.activity_window(identity, moment, periods, active=active)
                assert card['active'] == active
                if s6_end <= moment < closes:
                    assert utc(card['starts_at']) == opens and utc(card['ends_at']) == closes
        assert max(active_counts) == 1
    return {'release': VERSION, 'physical_android_acceptance': 'pending', 'deployed': False,
            'season': s7['id'], 'previous_season_close': s6_end.isoformat(), 'intermission_days': 14,
            'season_close': end.isoformat(), 'clock_checks': len(moments), 'max_concurrent_events': max(active_counts),
            'reward_sources': len(s7['source_hashes']), 'minimum_version_checked': VERSION,
            'event_windows': {key: [point.isoformat() for point in bounds] for key, bounds in expected.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewed_source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    destination = args.destination.resolve()
    if not destination.is_relative_to(ROOT / 'qa_reports') or destination == ROOT / 'qa_reports':
        parser.error('Calendar review files belong in a subdirectory of qa_reports')
    source = args.reviewed_source.resolve()
    documents, budget = prepare_documents(source)
    with TemporaryDirectory(prefix='gridshard-s7-review-') as runtime:
        report = verify(source, documents, budget, Path(runtime).resolve())
    destination.mkdir(parents=True, exist_ok=False)
    for name, document in documents.items():
        write_document(destination / name, document)
    assert sha256((destination / ECONOMY).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == budget[f'server/data/{ECONOMY}']
    write_document(destination / 'verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
