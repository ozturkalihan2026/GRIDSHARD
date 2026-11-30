"""Assemble and verify an isolated S4 server and Android source from the reviewed S3 candidate."""
import argparse
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import shutil
import subprocess
import sys

from package_release import ROOT, release_files
from prepare_liveops_calendar import write_document
from prepare_s2_release import patch_identity, read_json
from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, reward_shards_for_rarity
from app.cosmetic_releases import CosmeticReleaseRegistry, REGISTRY, S4_ART_THEMES
from app.game.impact_guard import definition
from app.liveops_calendar import BUDGET_SOURCES, expected_sources, propose, seal, utc
from app.module_roster import MODULE_SPECS
from app.release_announcements import CATALOG as CURRENT_ANNOUNCEMENTS, FIRST_SEASON_NOTICE_ID, validate
from app.season_module_releases import FREE_ACQUISITION
from app.shop_offers import seal_offer
from hashlib import sha256

VERSION = '2.7.0'
REVIEW = datetime(2026, 11, 28, tzinfo=timezone.utc)
PLAN = json.loads((ROOT / 'docs/planning/release_calendar_v1.json').read_text(encoding='utf-8'))
STARTS = {row['season']['number']: datetime.fromisoformat(row['season']['starts_on']).replace(tzinfo=timezone.utc)
          for row in PLAN['releases']}
START = STARTS[4]
THRESHOLD = ARENA_MINIMUM_RATING_BY_INDEX[7]
CONTINUITY_FILES = (
    'client/src/canon-data.js',
    'server/data/module_roster_v2.json',
    'server/data/season_module_releases_v2.json',
    'server/data/first_season_launch_v1.json',
    'server/data/liveops_calendar_v1.json',
    'server/data/free_economy_rewards_v1.json',
    'server/data/game_updates.json',
    'server/data/shop_offers_v1.json',
    'server/data/release_announcements_v1.json',
    'server/data/season_transition_notices_v1.json',
)


def iso(moment):
    return moment.isoformat().replace('+00:00', 'Z')


def season_id(moment):
    return 'gridshard_' + moment.strftime('%Y_%m_%d')


S4 = season_id(START)
S3 = season_id(STARTS[3])


def rebase_unstarted(source, rewards):
    """Move only the unstarted S2/S3 source records to the reviewed intermissions."""
    data = source / 'server/data'
    calendar = read_json(data / 'liveops_calendar_v1.json')
    moves, new_ids, deltas = {}, {}, {}
    checked_at = max(REVIEW, datetime.now(timezone.utc))
    for row in calendar['periods']:
        old_start = utc(row['starts_at'])
        new_start = STARTS[row['season_number']]
        if old_start == new_start:
            continue
        if old_start <= checked_at or new_start <= checked_at or row['season_number'] not in {2, 3}:
            raise ValueError('An already started season or unsupported period may not be moved')
        moves.update(zip(expected_sources(old_start), expected_sources(new_start), strict=True))
        new_ids[row['id']] = season_id(new_start)
        deltas[old_start] = new_start - old_start

    updated = deepcopy(rewards)
    shifted = []
    for release in updated['releases']:
        key = release['source'], release['period_id']
        if key in moves:
            release.update(period_id=moves[key][1], status='draft')
            release.pop('content_hash', None)
            shifted.append(release['id'])
    registry = CosmeticReleaseRegistry({**REGISTRY.document, **{
        key: updated[key] for key in ('releases', 'require_fresh_from')
    }})
    for identity in shifted:
        registry = registry.publish(identity, now=REVIEW)

    manifest_path = data / 'season_module_releases_v2.json'
    manifest = read_json(manifest_path)
    for row in manifest['roadmap']:
        if row.get('season_id') in new_ids:
            row['season_id'] = new_ids[row['season_id']]
    write_document(manifest_path, manifest)
    canon = source / 'client/src/canon-data.js'
    js = canon.read_text(encoding='utf-8')
    for old, new in new_ids.items():
        js = js.replace(f'"source_release": "{old}"', f'"source_release": "{new}"')
    canon.write_text(js, encoding='utf-8')

    offers_path = data / 'shop_offers_v1.json'
    offers = read_json(offers_path)
    for index, offer in enumerate(offers['offers']):
        delta = deltas.get(utc(offer['starts_at']))
        if delta is None:
            continue
        offers['offers'][index] = seal_offer(dict(offer, starts_at=iso(utc(offer['starts_at']) + delta),
                                                   ends_at=iso(utc(offer['ends_at']) + delta)))
    write_document(offers_path, offers)
    return registry.document


def stage_module(source):
    data = source / 'server/data'
    manifest_path = data / 'season_module_releases_v2.json'
    manifest = read_json(manifest_path)
    period, = (row for row in manifest['roadmap'] if row['season_offset'] == 3)
    period.update(status='published', season_id=S4, season_number=4, free_economy_revision=1)
    planned, = period['modules']
    planned.update(acquisition=FREE_ACQUISITION, release_checks=dict.fromkeys(manifest['policy']['release_requires'], True))
    write_document(manifest_path, manifest)

    roster_path = data / 'module_roster_v2.json'
    roster = read_json(roster_path)
    module = definition()
    spec = dict(id=module.id, name_tr=module.name_tr, category=module.combat_class, rarity=module.rarity,
                current_cost=module.current_cost, max_hp=module.max_hp, base_damage=module.base_damage,
                cooldown_ms=module.cooldown_ms, legacy_target_category=module.category,
                one_job=module.description_tr, candidate_effect='4 isabet · %55 koruma · 44 CAN tavanı',
                rarity_signature=module.signature_mechanic, visible_feedback=module.telegraph_tr,
                counterplay=module.counterplay_tr, parameters=module.runtime_parameters,
                runtime_status='main_game', art_status='runtime_registered')
    roster['modules'].append(spec)
    write_document(roster_path, roster)
    client_spec = dict(spec, name_en='Impact Guard', unlock_arena=7, unlock_trophies=THRESHOLD, source_release=S4)
    with (source / 'client/src/canon-data.js').open('a', encoding='utf-8', newline='\n') as stream:
        stream.write('\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'
                     + json.dumps(client_spec, ensure_ascii=False) + ']);\n')


def stage_rewards(previous):
    document = deepcopy(REGISTRY.document)
    document['releases'] = deepcopy(previous['releases'])
    document['require_fresh_from'] = deepcopy(previous['require_fresh_from'])
    sources = expected_sources(START)
    drafts = []
    for theme, (source, period) in zip(S4_ART_THEMES, (sources[0], sources[1], sources[-1]), strict=True):
        cosmetics = {'avatar_frame_id': f'{theme}_frame', 'profile_background_id': f'{theme}_background'}
        drafts.append(dict(id=f's4-{theme}', source=source, period_id=period, status='draft',
                           placements=[dict(slot=40 if source == 'season_road' else 1, cosmetics=cosmetics)]))
    source, period = sources[2]
    cosmetics = {'team_emblem_id': 'expedition_interlock_sigil',
                 'team_frame_id': 'expedition_interlock_team_frame',
                 'team_name_color_id': 'expedition_interlock_team_name'}
    drafts.append(dict(id='s4-team-sefer-halkasi', source=source, period_id=period, status='draft',
                       placements=[dict(slot=1, cosmetics=cosmetics)]))
    modules = ('pulse_cannon', 'guardian_dome', 'arc_cannon')
    prize_budget = ((1, 1200, 90, 36), (2, 760, 55, 24), (3, 420, 30, 18))
    for number, ((source, period), module) in enumerate(zip(sources[3:6], modules, strict=True), 1):
        rarity = MODULE_SPECS[module]['rarity']
        placements = [dict(slot=slot, cosmetics={}, resources=dict(
            circuit_credits=credits, flux_shards=flux, module_definition_id=module,
            module_shards=reward_shards_for_rarity(shards, rarity)))
            for slot, credits, flux, shards in prize_budget]
        drafts.append(dict(id=f's4-resources-{number}', source=source, period_id=period, status='draft',
                           reward_kind='resource_only', placements=placements))
    document['releases'].extend(drafts)
    registry = CosmeticReleaseRegistry(document)
    for draft in drafts:
        registry = registry.publish(draft['id'], now=REVIEW)
    return registry.document


def stage_calendar(source, rewards):
    data = source / 'server/data'
    economy_path = data / 'free_economy_rewards_v1.json'
    economy = read_json(economy_path)
    economy['approved_seasons'] = [season_id(STARTS[n]) for n in (2, 3, 4)]
    write_document(economy_path, economy)
    budgets = {name: sha256((source / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
               for name in BUDGET_SOURCES}
    calendar_path = data / 'liveops_calendar_v1.json'
    calendar = read_json(calendar_path)
    existing = [(*row['new_module_ids'], row['minimum_server_version'], row['season_number'])
                for row in calendar['periods']]
    calendar['periods'] = []
    for module, version, number in [*existing, ('impact_guard', VERSION, 4)]:
        start = STARTS[number]
        gap = start - (STARTS[number - 1] + timedelta(days=28))
        if not timedelta(days=7) <= gap <= timedelta(days=14):
            raise ValueError('Season intermission must be one to two weeks')
        profile = propose(dict(season_id=season_id(start), season_number=number, planned_module_id=module,
                               starts_at_proposed=iso(start), ends_at_proposed=iso(start + timedelta(days=28)),
                               cosmetic_catalog=rewards))
        calendar['periods'].append(seal(dict(profile, status='published', minimum_server_version=version,
                                              budget_sources=budgets)))
    write_document(calendar_path, calendar)


def stage_notices(source):
    data = source / 'server/data'
    previews_path = data / 'release_announcements_v1.json'
    previews = read_json(previews_path)
    first_season, = (row for row in CURRENT_ANNOUNCEMENTS['announcements'] if row['notice_id'] == FIRST_SEASON_NOTICE_ID)
    previews['announcements'] = [deepcopy(first_season) if row['notice_id'] == FIRST_SEASON_NOTICE_ID else row
                                 for row in previews['announcements']]
    previews['announcements'].append(dict(notice_id='preview-2-7-0-circuit-expedition', target_version=VERSION,
        min_server_version='2.6.0', status='published', delivery='popup_and_system',
        publish_at='2027-02-12T00:00:00Z', expires_at=iso(START),
        target_release_on='2027-02-15', season_starts_on=START.date().isoformat(),
        title_tr='2.7.0 güncellemesi yaklaşıyor', title_en='Update 2.7.0 is coming',
        body_tr='2.7.0 için yayın hedefi 15 Şubat. Bu güncelleme haftalık etkinlik takvimini ve ödül teslimini hazırlıyor.',
        body_en='Update 2.7.0 is planned for February 15. This update prepares the weekly activity schedule and reward delivery.',
        released_title_tr='2.7.0 güncellemesi hazır', released_title_en='Update 2.7.0 is ready',
        released_body_tr='2.7.0 haftalık etkinlik takvimini ve ödül teslimini güncelliyor.',
        released_body_en='Update 2.7.0 updates the weekly activity schedule and reward delivery.'))
    write_document(previews_path, validate(previews))
    notes_path = data / 'game_updates.json'
    notes = read_json(notes_path)
    s1_update, = (row for row in read_json(ROOT / 'server/data/game_updates.json') if row['version'] == '2.4.0')
    notes = [s1_update if row['version'] == '2.4.0' else row for row in notes]
    notes.append(dict(version=VERSION, release_date='2027-02-15', publish_at='2027-02-15T00:00:00Z',
        body_tr='Sezon geçişi, etkinlik koşularını sürdürme ve ödül teslimi güncellendi. Sezon içeriği sunucu takvimine göre açılır.',
        body_en='Updated season transitions, event recovery and reward delivery. Season content opens on the server schedule.'))
    write_document(notes_path, notes)
    notices_path = data / 'season_transition_notices_v1.json'
    notices = read_json(notices_path)
    for number, item in enumerate(notices['notices'], 1):
        item.update(finished_season_id=season_id(STARTS[number]), next_season_id=season_id(STARTS[number + 1]),
                    publish_at=iso(STARTS[number] + timedelta(days=28)))
    notices['notices'].append(dict(notice_id='season-transition-3-4', status='published',
        publish_at=iso(STARTS[3] + timedelta(days=28)),
        finished_season_id=S3, next_season_id=S4,
        rewards_tr=f'Sezon Yolu 40. kademesinde Seramik Siper, lider panosu birinciliğinde Kablo Kemeri ve son hafta Haftalık Devre Turnuvası birinciliğinde Kristal Kıskaç kazanılabilir. Takım turnuvası galibi Sefer Halkası takım setini kazanır. İlk üç turnuva haftasında Devre Kredisi, Akı ve modül parçaları var. Darbe Muhafızı {THRESHOLD} kupada ücretsiz açılır. İlk hafta Devre Seferi’nde finali ilk kez kazananlar modül parçası ödülünü seçebilir.',
        rewards_en=f'Earn Ceramic Bastion at Season Road tier 40, Cable Arch for first place on the leaderboard, and Crystal Clamp for first place in the final Weekly Circuit Tournament. The Team Tournament winner earns the Expedition Interlock set. The first three weeks award Circuit Credits, Flux and module shards. Impact Guard unlocks free at {THRESHOLD} trophies. In the first week, defeat the Circuit Expedition finale for the first time to choose a module shard reward.'))
    write_document(notices_path, notices)


VERIFY = """
from datetime import datetime, timedelta, timezone
from server.app import competition_control as control
from server.app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, module_talent_options, unlocked_module_ids
from server.app.game.catalog import get_module_definition
from server.app.liveops_calendar import content_ready, load_calendar, utc
from server.app.season_transition_notices import active_season_transition_notices
from server.app.release_announcements import active_announcements, pending_announcement, system_inbox_announcements
from server.app.release_updates import active_update_notices
from server.app.cosmetic_releases import REGISTRY
from server.app.player_profile import PlayerProfileError, PlayerProfileService
from server.app.team_service import InMemoryTeamRepository, TeamService, TeamServiceError
from server.app.weekly_event_calendar import open_now

periods = {period['season_number']: period for period in load_calendar().periods.values()}
s2, s3, s4 = (utc(periods[number]['starts_at']) for number in (2, 3, 4))
tick = timedelta(seconds=1)
for start in (s2, s3, s4):
    assert content_ready(start, start), start
assert control.launch_status(s2 - tick)['intermission']
assert not control.launch_status(s2)['active']
control.confirm_s1_closeout()
assert control.launch_status(s2)['active'] and control.launch_status(s3 - tick)['intermission']
assert not control.launch_status(s3)['active']
assert not open_now('random_deck_event', s3)
control.confirm_followup_closeout(periods[2]['id'])
assert open_now('random_deck_event', s3)
assert not open_now('random_deck_event', s3 + timedelta(days=7))
assert control.launch_status(s3)['active'] and control.launch_status(s4 - tick)['intermission']
assert not control.launch_status(s4)['active']
assert not open_now('pve_expedition', s4)
control.confirm_followup_closeout(periods[3]['id'])
assert control.launch_status(s4)['season_number'] == 4
assert control.launch_status(s4)['active'] and control.launch_status(s4, team=True)['active']
assert open_now('pve_expedition', s4) and not open_now('random_deck_event', s4)
assert not open_now('pve_expedition', s4 + timedelta(days=7))
threshold = ARENA_MINIMUM_RATING_BY_INDEX[7]
assert 'impact_guard' not in unlocked_module_ids(9999, moment=s4 - tick)
assert 'impact_guard' not in unlocked_module_ids(threshold - 1, moment=s4)
assert 'impact_guard' in unlocked_module_ids(threshold, moment=s4)
assert 'impact_guard' in unlocked_module_ids(threshold, moment=s4 + timedelta(days=28))
assert get_module_definition('impact_guard').max_hp == 350
assert len(module_talent_options('impact_guard')) == 4
preview_at = datetime(2027, 2, 12, tzinfo=timezone.utc)
assert not active_announcements('2.6.0', preview_at - tick)
preview, = active_announcements('2.6.0', preview_at)
assert preview['delivery'] == 'popup_and_system'
assert not active_announcements('2.7.0', s4)
assert not active_season_transition_notices(s4, lambda: {})
s1_now = datetime(2026, 11, 29, tzinfo=timezone.utc)
s1_notice, = system_inbox_announcements('2.7.0', s1_now)
assert s1_notice['notice_id'] == 'preview-s1-automatic-opening-20261124'
assert s1_notice['delivery'] == 'system_mail'
assert [row['version'] for row in active_update_notices(s1_now)] == [
    '2.1.1', '2.2.0', '2.2.1', '2.3.0', '2.4.0', '2.5.0', '2.5.1',
]
ends = {1: datetime(2026, 12, 22, tzinfo=timezone.utc), **{n: utc(p['ends_at']) for n, p in periods.items()}}
ids = {1: 'gridshard_2026_11_24', **{n: p['id'] for n, p in periods.items()}}
settlements = {}
assert not active_season_transition_notices(ends[1] - tick, lambda: settlements)
for number in (1, 2, 3):
    closed_at = ends[number]
    settlements[ids[number]] = (closed_at + tick).isoformat()
    assert len(active_season_transition_notices(closed_at, lambda: settlements)) == number - 1
    visible = active_season_transition_notices(closed_at + tick, lambda: settlements)
    assert len(visible) == number
    assert visible[-1]['notice_id'] == f'season-transition-{number}-{number+1}'
    assert visible[-1]['delivery'] == 'system_mail'
assert not control.launch_status(s4 + timedelta(days=28))['active']

players = PlayerProfileService(now_func=lambda: s4)
pilot = players.get_or_create('s4-candidate-pilot')
assert pending_announcement(pilot, '2.7.0', preview_at)['notice_id'] == preview['notice_id']
pilot.acknowledged_announcement_ids = (preview['notice_id'],)
assert pending_announcement(pilot, '2.7.0', preview_at) is None
assert active_announcements('2.7.0', preview_at)[0]['notice_id'] == preview['notice_id']
road = dict(avatar_frame_id='ceramic_bastion_frame', profile_background_id='ceramic_bastion_background')
try:
    players.set_cosmetics(pilot.player_id, **road)
except PlayerProfileError:
    pass
else:
    raise AssertionError('Unearned Season Road rewards were equippable')
pilot.season_xp = 999_999
players.claim_season_tier(pilot.player_id, 40, request_id='claim-s4-road')
receipt = pilot.engagement_claim_receipts['claim-s4-road']
assert {key: receipt[key] for key in road} == road
players.set_cosmetics(pilot.player_id, **road)
assert pilot.selected_avatar_frame_id == road['avatar_frame_id']
assert pilot.selected_profile_background_id == road['profile_background_id']

teams = TeamService(InMemoryTeamRepository())
team = teams.create_team(player_id=pilot.player_id, name='Sefer Kontrol', request_id='s4-team')['team_id']
reward = REGISTRY.reward('team_tournament', s4.date().isoformat(), 1, {})
fields = {'team_emblem_id':'emblem_id', 'team_frame_id':'frame_id', 'team_name_color_id':'name_color_id'}
selections = {alias: reward[field] for field, alias in fields.items()}
try:
    teams.set_cosmetics(team_id=team, owner_id=pilot.player_id, selections=selections, request_id='locked-team')
except TeamServiceError:
    pass
else:
    raise AssertionError('Unearned team set was equippable')
assert teams.grant_reward_cosmetics(team, reward, grant_id='s4-team-prize') == selections
teams.set_cosmetics(team_id=team, owner_id=pilot.player_id, selections=selections, request_id='equip-team')
assert not teams.grant_reward_cosmetics(team, reward, grant_id='s4-team-prize')
print(f'S2/S3/S4 calendars, closeouts, free Impact Guard unlock ({threshold}), S4 rewards and expiry verified')
"""


def prepare(previous, destination, version_code):
    if not destination.is_relative_to(ROOT / 'qa_reports') or previous == destination:
        raise ValueError('Destination must be an isolated new directory below qa_reports')
    prior_package = read_json(previous / 'package.json')
    if prior_package['version'] != '2.6.0' or version_code <= prior_package['gridshard']['androidVersionCode']:
        raise ValueError('Expected verified 2.6.0 source and a higher Android version code')
    files = release_files()
    destination.mkdir(parents=True, exist_ok=False)
    for path in files:
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for name in CONTINUITY_FILES:
        shutil.copyfile(previous / name, destination / name)
    patch_identity(destination, VERSION, version_code)
    prior_rewards = rebase_unstarted(destination, read_json(previous / 'server/data/cosmetic_releases_v1.json'))
    stage_module(destination)
    rewards = stage_rewards(prior_rewards)
    write_document(destination / 'server/data/cosmetic_releases_v1.json', rewards)
    stage_calendar(destination, rewards)
    stage_notices(destination)
    env = dict(os.environ, PYTHONPATH=str(destination / 'server'),
               GRIDSHARD_RUNTIME_MODE='production', GRIDSHARD_SEASON_AUTO_CYCLES='1',
               GRIDSHARD_SEASON_STARTS_AT='2026-11-24T00:00:00Z',
               GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT='2026-11-24T00:00:00Z',
               GRIDSHARD_FREE_ECONOMY_FROM='2026-12-28T00:00:00Z')
    subprocess.run([sys.executable, 'tools/prepare_liveops_rewards.py', 'sync'], cwd=destination, env=env, check=True)
    with TemporaryDirectory(prefix='calendar-verification-', dir=destination.parent) as runtime:
        subprocess.run([sys.executable, '-c', VERIFY], cwd=destination,
                       env=dict(env, GRIDSHARD_RUNTIME_DATA_DIR=runtime), check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewed_s3_source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--version-code', type=int, required=True)
    args = parser.parse_args()
    prepare(args.reviewed_s3_source.resolve(), args.destination.resolve(), args.version_code)
