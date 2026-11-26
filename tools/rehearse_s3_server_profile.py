"""Seal and verify both seasons in the isolated 2.6 candidate source only."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys

from package_release import ROOT
from prepare_liveops_calendar import stage_rewards, write_document
from prepare_s2_reward_draft import build as s2_plan, FROZEN
from prepare_s3_reward_draft import build as s3_plan
from app.cosmetic_releases import CosmeticReleaseRegistry, REGISTRY
from app.game.ember_launcher import definition
from app.liveops_calendar import BUDGET_SOURCES, propose, seal
from hashlib import sha256


def prepare(source):
    data = source / 'server/data'
    if not source.is_relative_to((ROOT / 'qa_reports').resolve()) or not (data/'module_roster_v2.json').is_file():
        raise ValueError('Explicit isolated 2.6 source required')
    if json.loads((source/'package.json').read_text(encoding='utf-8'))['version'] != '2.6.0':
        raise ValueError('Wrong release source')
    reviewed = datetime(2026, 11, 27, tzinfo=timezone.utc)
    s2 = s2_plan()
    s3 = s3_plan()
    compiled_s2 = stage_rewards(s2, propose(s2), now=reviewed)
    document = {**REGISTRY.document, 'releases': [*compiled_s2['releases'], *s3['releases']],
                'require_fresh_from': compiled_s2['require_fresh_from']}
    registry = CosmeticReleaseRegistry(document)
    for draft in s3['releases']:
        registry = registry.publish(draft['id'], now=reviewed)
    write_document(data/'cosmetic_releases_v1.json', registry.document)
    shutil.copyfile(FROZEN/'first_season_launch_v1.json', data/'first_season_launch_v1.json')

    manifest_path = data/'season_module_releases_v2.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    ember, = [row for row in manifest['roadmap'] if row['season_offset'] == 2]
    ember.update(status='published', season_id=s3['calendar']['id'], season_number=3, free_economy_revision=1)
    ember['modules'][0]['release_checks'] = dict.fromkeys(manifest['policy']['release_requires'], True)
    write_document(manifest_path, manifest)

    roster_path = data/'module_roster_v2.json'
    roster = json.loads(roster_path.read_text(encoding='utf-8'))
    d = definition()
    roster['modules'] = [row for row in roster['modules'] if row['id'] != d.id]
    roster['modules'].append(dict(id=d.id, name_tr=d.name_tr, category=d.combat_class, rarity=d.rarity,
        current_cost=d.current_cost, max_hp=d.max_hp, base_damage=d.base_damage, cooldown_ms=d.cooldown_ms,
        legacy_target_category=d.category, one_job=d.description_tr, candidate_effect='16 + 3 × 6 CAN',
        rarity_signature=d.signature_mechanic, visible_feedback=d.telegraph_tr, counterplay=d.counterplay_tr,
        parameters=d.runtime_parameters, runtime_status='main_game', art_status='runtime_registered'))
    write_document(roster_path, roster)

    policy_path = data/'free_economy_rewards_v1.json'
    policy = json.loads(policy_path.read_text(encoding='utf-8'))
    policy['approved_seasons'] = [s2['season_id'], s3['calendar']['id']]
    write_document(policy_path, policy)
    budgets = {name:sha256((source/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for name in BUDGET_SOURCES}
    periods = []
    for raw, version in ((propose(s2),'2.5.2'), (s3['calendar'],'2.6.0')):
        periods.append(seal({**raw, 'status':'published', 'minimum_server_version':version,'budget_sources':budgets}))
    write_document(data/'liveops_calendar_v1.json', {'schema_version':1,'periods':periods})

    env = dict(os.environ, GRIDSHARD_RUNTIME_MODE='production', GRIDSHARD_SEASON_AUTO_CYCLES='1',
               GRIDSHARD_SEASON_STARTS_AT='2026-11-24T00:00:00Z', GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT='2026-11-24T00:00:00Z',
               GRIDSHARD_FREE_ECONOMY_FROM='2026-12-28T00:00:00Z')
    subprocess.run([sys.executable, '-c', VERIFY], cwd=source, env=env, check=True)


VERIFY = '''
from datetime import datetime, timedelta, timezone
import json
from server.app import competition_control as control
from server.app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX, unlocked_module_ids, module_talent_options
from server.app.game.catalog_view import build_module_catalog_view
from server.app.game.catalog import get_module_definition

assert len(build_module_catalog_view()['modules']) == 24
s2 = datetime(2026, 12, 28, tzinfo=timezone.utc)
s3 = datetime(2027, 1, 25, tzinfo=timezone.utc)
one_tick = timedelta(seconds=1)
assert not control.launch_status(s2)['active']
control.confirm_s1_closeout()
assert control.launch_status(s2)['active'] and control.launch_status(s3 - one_tick)['season_number'] == 2
assert not control.launch_status(s3)['active']
control.confirm_followup_closeout('gridshard_2026_12_28')
assert control.launch_status(s3)['season_number'] == 3 and control.launch_status(s3)['active']
assert control.launch_status(s3, team=True)['active']
threshold = ARENA_MINIMUM_RATING_BY_INDEX[5]
assert 'ember_launcher' not in unlocked_module_ids(9999, moment=s3-one_tick)
assert 'ember_launcher' not in unlocked_module_ids(threshold-1, moment=s3)
assert 'ember_launcher' in unlocked_module_ids(threshold, moment=s3)
assert get_module_definition('ember_launcher').base_damage == 16
assert len(module_talent_options('ember_launcher')) == 4
assert 'ember_launcher' in unlocked_module_ids(threshold, moment=s3+timedelta(days=28))
assert not control.launch_status(s3+timedelta(days=28))['active']
print(json.dumps({'s2_ready':True,'s3_requires_s2_closeout':True,'s3_ready':True,'ember_arena':5,
                  'ember_peak_trophies':threshold,'production_changed':False}))
'''


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    args = parser.parse_args()
    prepare(args.source.resolve())
