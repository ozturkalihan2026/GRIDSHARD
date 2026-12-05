"""Stage GRIDSHARD 2.9.0 from the reviewed 2.8.1 production source."""
import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, reward_shards_for_rarity
from app.cosmetic_releases import CosmeticReleaseRegistry, REGISTRY, S6_ART_THEMES
from app.game.threshold_shield import definition
from app.liveops_calendar import BUDGET_SOURCES, LiveopsCalendar, expected_sources, propose, seal
from app.module_roster import MODULE_SPECS
from app.release_announcements import validate as validate_announcements
from package_release import ROOT, release_files
from prepare_liveops_calendar import write_document
from prepare_s2_release import patch_identity, read_json
from prepare_s4_candidate import CONTINUITY_FILES, iso, season_id


VERSION = '2.9.0'
RELEASE_DATE = datetime(2027, 4, 12, tzinfo=timezone.utc)
START = datetime(2027, 5, 24, tzinfo=timezone.utc)
END = START + timedelta(weeks=4)
SEASON = season_id(START)
ARENA = 10


def stage_module(destination):
    card = definition()
    asset_root = destination / 'client/assets/ui/module-candidates-v1'
    frames = read_json(asset_root / f'{card.id}-directions.json')['frames']
    if (len({frame['sha256'] for frame in frames}) != 16 or any(
            sha256((asset_root / frame['file']).read_bytes()).hexdigest() != frame['sha256'] for frame in frames)):
        raise ValueError('Season 6 module has unverified directional art')
    audio = destination / 'client/assets/audio'
    if not all((audio / name).is_file() for name in ('candidates-v1/threshold_shield-close.wav',
            'mobile/candidates-v1/threshold_shield-close.ogg', 'mobile/candidates-v1/threshold_shield-close.m4a')):
        raise ValueError('Season 6 module is missing its mobile sound')

    manifest_name = 'server/data/season_module_releases_v2.json'
    manifest_path = destination / manifest_name
    manifest = read_json(manifest_path)
    release, = (row for row in read_json(ROOT / manifest_name)['roadmap'] if row['season_offset'] == 5)
    candidate, = release['modules']
    if candidate['id'] != card.id or candidate['arena_unlock'] != ARENA:
        raise ValueError('Unexpected Season 6 module')
    release.update(status='published', season_id=SEASON, season_number=6, free_economy_revision=1)
    candidate['release_checks'] = dict.fromkeys(manifest['policy']['release_requires'], True)
    manifest['roadmap'].append(release)
    write_document(manifest_path, manifest)

    roster_path = destination / 'server/data/module_roster_v2.json'
    roster = read_json(roster_path)
    spec = dict(id=card.id, name_tr=card.name_tr, name_en='Threshold Bulwark', category=card.combat_class,
                rarity=card.rarity, current_cost=card.current_cost, max_hp=card.max_hp,
                base_damage=card.base_damage, cooldown_ms=card.cooldown_ms, legacy_target_category=card.category,
                one_job=card.description_tr, candidate_effect='54 CAN · 4 sn · maçta bir kez · 62 CAN tavanı',
                rarity_signature=card.signature_mechanic, visible_feedback=card.telegraph_tr,
                counterplay=card.counterplay_tr, parameters=card.runtime_parameters,
                runtime_status='main_game', art_status='runtime_registered')
    roster['modules'].append(spec)
    write_document(roster_path, roster)
    public = dict(spec, unlock_arena=ARENA, unlock_trophies=ARENA_MINIMUM_RATING_BY_INDEX[ARENA], source_release=SEASON)
    with (destination / 'client/src/canon-data.js').open('a', encoding='utf-8', newline='\n') as stream:
        stream.write('\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'
                     + json.dumps(public, ensure_ascii=False) + ']);\n')


def stage_rewards(destination, previous):
    document = deepcopy(previous)
    for key in ('themes', 'items'):
        known = {row['id'] for row in document[key]}
        document[key].extend(deepcopy(row) for row in REGISTRY.document[key] if row['id'] not in known)
    sources = expected_sources(START)
    drafts = []
    for theme, (source, period) in zip(S6_ART_THEMES, (sources[0], sources[1], sources[-1]), strict=True):
        cosmetics = dict(avatar_frame_id=f'{theme}_frame', profile_background_id=f'{theme}_background')
        drafts.append(dict(id=f's6-{theme}', source=source, period_id=period, status='draft',
                           placements=[dict(slot=40 if source == 'season_road' else 1, cosmetics=cosmetics)]))
    source, period = sources[2]
    team = dict(team_emblem_id='twin_trace_sigil', team_frame_id='twin_trace_team_frame', team_name_color_id='twin_trace_team_name')
    drafts.append(dict(id='s6-twin-trace', source=source, period_id=period, status='draft',
                       placements=[dict(slot=1, cosmetics=team)]))
    for index, ((source, period), module) in enumerate(zip(sources[3:6], ('shield', 'pulse_cannon', 'amplifier'), strict=True), 1):
        rarity = MODULE_SPECS[module]['rarity']
        placements = [dict(slot=slot, cosmetics={}, resources=dict(circuit_credits=credits, flux_shards=flux,
            module_definition_id=module, module_shards=reward_shards_for_rarity(shards, rarity)))
            for slot, credits, flux, shards in ((1, 1140, 84, 36), (2, 710, 51, 24), (3, 410, 27, 18))]
        drafts.append(dict(id=f's6-resources-{index}', source=source, period_id=period, status='draft',
                           reward_kind='resource_only', placements=placements))
    document['releases'].extend(drafts)
    registry = CosmeticReleaseRegistry(document)
    for row in drafts:
        registry = registry.publish(row['id'], now=START - timedelta(days=1))
    write_document(destination / 'server/data/cosmetic_releases_v1.json', registry.document)
    return registry.document


def stage_calendar(destination, catalog):
    data = destination / 'server/data'
    economy_path = data / 'free_economy_rewards_v1.json'
    economy = read_json(economy_path)
    economy['approved_seasons'].append(SEASON)
    write_document(economy_path, economy)
    budget = {name: sha256((destination / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for name in BUDGET_SOURCES}
    calendar_path = data / 'liveops_calendar_v1.json'
    calendar = read_json(calendar_path)
    periods = calendar['periods']
    if [period['season_number'] for period in periods] != [2, 3, 4, 5]:
        raise ValueError('Expected the reviewed S2–S5 archive')
    if periods[-1]['ends_at'] != iso(START - timedelta(weeks=1)):
        raise ValueError('Season 6 must follow the approved S5 break')
    periods = [seal({**row, 'budget_sources': budget}) for row in periods]
    row = propose(dict(season_id=SEASON, season_number=6, planned_module_id=definition().id,
                       starts_at_proposed=iso(START), ends_at_proposed=iso(END), cosmetic_catalog=catalog))
    calendar['periods'] = [*periods, seal(dict(row, status='published', minimum_server_version=VERSION, budget_sources=budget))]
    calendar['next_season'] = read_json(ROOT / 'server/data/liveops_calendar_v1.json')['next_season']
    LiveopsCalendar(calendar)
    write_document(calendar_path, calendar)


def stage_notices(destination):
    data = destination / 'server/data'
    release_on = RELEASE_DATE.date().isoformat()
    preview_path = data / 'release_announcements_v1.json'
    previews = read_json(preview_path)
    previews['announcements'].append(dict(notice_id='preview-2-9-0-update', target_version=VERSION,
        min_server_version='2.8.1', status='published', delivery='popup_and_system',
        publish_at=iso(RELEASE_DATE - timedelta(days=3)), expires_at=iso(START),
        target_release_on=release_on, season_starts_on=START.date().isoformat(),
        title_tr='2.9.0 güncellemesi yaklaşıyor', title_en='Update 2.9.0 is coming',
        body_tr='2.9.0 güncellemesi 12 Nisan için planlandı. Ayna Devre ve Eşik Siperi Sezon 6 takvimiyle açılacak.',
        body_en='Update 2.9.0 is planned for April 12. Mirror Circuit and Threshold Bulwark open on the Season 6 schedule.',
        released_title_tr='2.9.0 güncellemesi hazır', released_title_en='Update 2.9.0 is ready',
        released_body_tr='Ayrı etkinlik sayfaları ve Akım Fırtınası savaş göstergeleri güncellendi.',
        released_body_en='Event detail pages and Current Storm battle indicators have been updated.'))
    write_document(preview_path, validate_announcements(previews))

    updates = read_json(data / 'game_updates.json')
    known_dates = {row['version']: row['release_date'] for row in read_json(ROOT / 'server/data/game_updates.json')
                   if row.get('release_date')}
    for row in updates:
        if not row.get('release_date') and row['version'] in known_dates:
            row['release_date'] = known_dates[row['version']]
    updates.append(dict(version=VERSION, release_date=release_on, publish_at=iso(RELEASE_DATE),
        body_tr='Etkinlik sayfaları ve Akım Fırtınası göstergeleri güncellendi. Ayna Devre, Eşik Siperi ve ödül setleri Sezon 6 takvimiyle açılır.',
        body_en='Updated event pages and Current Storm indicators. Mirror Circuit, Threshold Bulwark and reward sets open on the Season 6 schedule.'))
    write_document(data / 'game_updates.json', updates)
    path = data / 'season_transition_notices_v1.json'
    document = read_json(path)
    document['notices'].append(dict(notice_id='season-transition-5-6', status='published',
        publish_at=iso(START - timedelta(weeks=1)), finished_season_id=season_id(START - timedelta(weeks=5)),
        next_season_id=SEASON,
        rewards_tr='Ayna Menteşesi, Kuvars İrisi ve Sinyal Köprüsü yeni sezon görünümleri. Takım turnuvasının galibine Çift İz. İlk hafta Ayna Devre’nin ilk galibiyetinde bir rolün modül parçaları seçilir. Eşik Siperi 3.650 kupada ücretsiz açılır.',
        rewards_en='Mirror Hinge, Quartz Iris and Signal Bridge are the new season looks. The team winner earns Twin Trace. Choose one role’s module shards after your first Mirror Circuit win during week one. Threshold Bulwark unlocks for free at 3,650 trophies.'))
    write_document(path, document)


VERIFY = """
from datetime import timedelta
from app import competition_control as control, mirror_circuit_event as mirror
from app import current_storm_event, gate_defense_event, pve_expedition, random_deck_event, team_shared_goal
from app.arena_canon import unlocked_module_ids, module_talent_options
from app.cosmetic_releases import REGISTRY
from app.first_season_profile import PROFILE
from app.liveops_calendar import content_ready, load_calendar, utc
from app.season_transition_notices import active_season_transition_notices
from app.weekly_event_calendar import activity_occurrences, activity_periods, activity_window, introduced, open_now

periods = sorted(load_calendar().periods.values(), key=lambda row: row['season_number'])
assert [row['season_number'] for row in periods] == [2, 3, 4, 5, 6]
for row in periods:
    assert content_ready(utc(row['starts_at']), utc(row['starts_at'])), row['id']
control.confirm_s1_closeout()
for row in periods[:3]:
    control.confirm_followup_closeout(row['id'])
s5, s6 = periods[-2:]
start, closed = utc(s6['starts_at']), utc(s5['ends_at'])
assert not control.launch_status(start)['active']
assert not mirror.open_period(start)
assert not active_season_transition_notices(closed, dict)
control.confirm_followup_closeout(s5['id'])
assert not mirror.open_period(start - timedelta(seconds=1))
assert control.launch_status(start)['active'] and control.launch_status(start, team=True)['active']
assert mirror.open_period(start) == s6['id']
assert not mirror.open_period(start + timedelta(weeks=1))
assert open_now('pve_expedition', start + timedelta(weeks=2))
assert 'threshold_shield' not in unlocked_module_ids(3650, moment=start-timedelta(seconds=1))
assert 'threshold_shield' not in unlocked_module_ids(3649, moment=start)
assert 'threshold_shield' in unlocked_module_ids(3650, moment=start)
assert 'threshold_shield' in unlocked_module_ids(3650, moment=utc(s6['ends_at']))
assert len(module_talent_options('threshold_shield')) == 4
assert REGISTRY.reward('season_road', s6['id'], 40, {})['avatar_frame_id'] == 'mirror_hinge_frame'
assert REGISTRY.reward('team_tournament', '2027-05-24', 1, {})['team_emblem_id'] == 'twin_trace_sigil'
mail = active_season_transition_notices(closed, lambda: {s5['id']: closed.isoformat()})
assert mail[-1]['notice_id'] == 'season-transition-5-6'
print('S2–S6 continuity, S5 closeout gate and notices, Ayna Devre week, S6 module and reward stock passed')

# Compare real admission functions and card dates with the reviewed release timeline.
def midnight(day):
    return utc(day + 'T00:00:00Z')

expected = {
    'random-deck': [('2026-12-08', '2026-12-15', 'ready'), ('2027-01-25', '2027-02-01', 'ready'),
                    ('2027-02-08', '2027-02-15', 'ready'), ('2027-05-03', '2027-05-10', 'ready')],
    'circuit-expedition': [('2026-12-15', '2026-12-22', 'ready'), ('2027-02-22', '2027-03-01', 'ready'),
                           ('2027-03-15', '2027-03-22', 'ready'), ('2027-06-07', '2027-06-14', 'ready')],
    'current-storm': [('2027-01-11', '2027-01-18', 'ready'), ('2027-03-29', '2027-04-05', 'ready'),
                      ('2027-04-19', '2027-04-26', 'ready')],
    'team-supply': [('2027-04-19', '2027-05-17', 'ready')],
    'mirror-circuit': [('2027-05-24', '2027-05-31', 'ready')],
    'gate-defense': [('2027-05-31', '2027-06-07', 'ready')],
}
windows = {event: [(midnight(first), midnight(last), status) for first, last, status in entries]
           for event, entries in expected.items()}
admission = {
    'random-deck': lambda at: introduced(random_deck_event.MATCH_TYPE, at) and random_deck_event.available(at, scheduled=True),
    'circuit-expedition': lambda at: pve_expedition.available(at, scheduled=True),
    'current-storm': current_storm_event.available,
    'team-supply': team_shared_goal.active_period,
    'mirror-circuit': mirror.open_period,
    'gate-defense': gate_defense_event.open_period,
}
periods = activity_periods()
assert [period['season_number'] for period in periods] == list(range(1, 7))
ready_by_season = {period['season_number']: set() for period in periods}
for event, entries in windows.items():
    occurrences = tuple(activity_occurrences(event, periods))
    assert [(first, last, status) for _, first, last, status in occurrences] == entries, event
    for period, _, _, status in occurrences:
        if status == 'ready':
            ready_by_season[period['season_number']].add(event)
assert [len(ready_by_season[season]) for season in range(1, 7)] == [2, 2, 2, 2, 3, 3]
first_day, last_day = utc(PROFILE['starts_at']), utc(s6['ends_at'])
day_boundaries = {first_day + timedelta(days=index) for index in range((last_day - first_day).days + 1)}
moments = day_boundaries | {boundary - timedelta(seconds=1) for entries in windows.values()
                           for first, last, _ in entries for boundary in (first, last)}
maximum = 0
for moment in sorted(moments):
    active_events = set()
    for event, entries in windows.items():
        running = next((row for row in entries if row[0] <= moment < row[1]), None)
        upcoming = next((row for row in entries if moment < row[0]), None)
        active = bool(running and running[2] == 'ready')
        assert bool(event in admission and admission[event](moment)) == active, (event, moment)
        card = activity_window(event, moment, periods, active=active)
        visible = running or upcoming
        assert card['starts_at'] == (visible[0].isoformat() if visible else None), (event, moment)
        assert card['ends_at'] == (visible[1].isoformat() if visible else None), (event, moment)
        assert card['planned'] == bool(visible and visible[2] == 'planned'), (event, moment)
        if active:
            active_events.add(event)
    maximum = max(maximum, len(active_events))
    if len(active_events) == 2:
        assert 'team-supply' in active_events and len(active_events & {'current-storm', 'random-deck'}) == 1
assert maximum == 2
print(f'S1–S6 activity calendar: {len(moments)} clock checks, '
      f'{sum(len(entries) for entries in windows.values())} windows, at least two distinct ready events in each season')

s7_opening = midnight('2027-07-05')
assert s7_opening - last_day == timedelta(days=14)
for day in range(14):
    moment = last_day + timedelta(days=day)
    for team in (False, True):
        waiting = control.launch_status(moment, team=team)
        assert waiting['intermission'] and not waiting['active'] and utc(waiting['starts_at']) == s7_opening
    assert not any(check(moment) for check in admission.values())
assert not control.launch_status(s7_opening)['active']
print('S6–S7: 14 closed days; 5 July UTC midnight advertised pending S7 content approval')
"""


def prepare(previous, destination, version_code):
    if not destination.is_relative_to(ROOT / 'qa_reports'):
        raise ValueError('Candidate output must stay under qa_reports')
    previous_identity = read_json(previous / 'package.json')
    if previous_identity['version'] != '2.8.1' or version_code <= previous_identity['gridshard']['androidVersionCode']:
        raise ValueError('Expected reviewed 2.8.1 source and a newer Android version code')
    destination.mkdir(parents=True, exist_ok=False)
    for path in release_files():
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for name in CONTINUITY_FILES:
        shutil.copyfile(previous / name, destination / name)
    patch_identity(destination, VERSION, version_code)
    guard = destination / 'tools/release_guard.py'
    template = guard.read_text(encoding='utf-8')
    baseline = f'EXPECTED_VERSION="{read_json(ROOT / "package.json")["version"]}"'
    if template.count(baseline) != 1:
        raise ValueError('Unexpected source validation version')
    guard.write_text(template.replace(baseline, f'EXPECTED_VERSION="{VERSION}"'), encoding='utf-8', newline='\n')
    stage_module(destination)
    catalog = stage_rewards(destination, read_json(previous / 'server/data/cosmetic_releases_v1.json'))
    stage_calendar(destination, catalog)
    stage_notices(destination)
    env = dict(os.environ, PYTHONPATH=str(destination / 'server'), GRIDSHARD_RUNTIME_MODE='production',
               GRIDSHARD_SEASON_AUTO_CYCLES='1', GRIDSHARD_SEASON_STARTS_AT='2026-11-24T00:00:00Z',
               GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT='2026-11-24T00:00:00Z',
               GRIDSHARD_FREE_ECONOMY_FROM='2026-12-28T00:00:00Z')
    subprocess.run([sys.executable, 'tools/prepare_liveops_rewards.py', 'sync'], cwd=destination, env=env, check=True)
    subprocess.run([sys.executable, 'tools/release_guard.py'], cwd=destination, env=env, check=True)
    with TemporaryDirectory(prefix='s6-verify-', dir=destination.parent) as runtime:
        subprocess.run([sys.executable, '-c', VERIFY], cwd=destination,
                       env=dict(env, GRIDSHARD_RUNTIME_DATA_DIR=runtime), check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewed_source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--version-code', type=int, required=True)
    arguments = parser.parse_args()
    prepare(arguments.reviewed_source.resolve(), arguments.destination.resolve(), arguments.version_code)
