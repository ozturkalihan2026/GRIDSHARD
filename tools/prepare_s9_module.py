"""Build the 2.12.0 Lock Cannon acquisition candidate from reviewed 2.11.0 sources."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

from package_release import ROOT, assert_canonical_migration_bytes, release_files
from prepare_liveops_calendar import write_document
from prepare_s2_release import patch_identity, read_json
from prepare_s4_candidate import CONTINUITY_FILES
from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX
from app.game.lock_cannon import AIM_MS, CHARGE_MS, LOCK_DAMAGE, definition
from app.game.lock_trial import SEASON_ID
from app.season_module_releases import MANIFEST, validate_season_release


VERSION = '2.12.0'
ARENA = 6
MANIFEST_PATH = 'server/data/season_module_releases_v2.json'
WEEKLY_PATH = 'server/data/weekly_events_v1.json'


def stage_module(destination):
    card = definition()
    asset_root = destination / 'client/assets/ui/module-candidates-v1'
    directions = read_json(asset_root / f'{card.id}-directions.json')
    frames = directions['frames']
    if (directions['module_id'] != card.id or len(frames) != 16
            or len({frame['sha256'] for frame in frames}) != 16
            or any(sha256((asset_root / frame['file']).read_bytes()).hexdigest() != frame['sha256']
                   for frame in frames)):
        raise ValueError('Lock Cannon requires all sixteen verified directions')
    audio = destination / 'client/assets/audio'
    for cue in ('normal', 'aim', 'release', 'cancel'):
        stem = f'candidates-v1/{card.id}-{cue}'
        if not all((audio / f'{prefix}{stem}.{extension}').is_file()
                   for prefix, extension in (('', 'wav'), ('mobile/', 'ogg'), ('mobile/', 'm4a'))):
            raise ValueError(f'Lock Cannon cue is missing a required format: {cue}')

    manifest_path = destination / MANIFEST_PATH
    manifest = read_json(manifest_path)
    roster_path = destination / 'server/data/module_roster_v2.json'
    roster = read_json(roster_path)
    previous_ids = {module['id'] for module in roster['modules']}
    if card.id in previous_ids or any(row.get('season_number') == 9 for row in manifest['roadmap']):
        raise ValueError('Season 9 module already staged')

    release, = (row for row in read_json(ROOT / MANIFEST_PATH)['roadmap'] if row['season_offset'] == 8)
    planned, = release['modules']
    if planned['id'] != card.id or planned['arena_unlock'] != ARENA:
        raise ValueError('Unexpected Season 9 module or arena')
    planned['release_checks'] = dict.fromkeys(MANIFEST['policy']['release_requires'], True)
    release.update(status='published', season_id=SEASON_ID, season_number=9, free_economy_revision=1)
    validate_season_release(release, existing_ids=previous_ids)
    manifest['roadmap'] = [row for row in manifest['roadmap'] if row['season_offset'] != 8] + [release]
    write_document(manifest_path, manifest)

    spec = dict(id=card.id, name_tr=card.name_tr, name_en='Lock Cannon', category=card.combat_class,
                rarity=card.rarity, current_cost=card.current_cost, max_hp=card.max_hp,
                base_damage=card.base_damage, cooldown_ms=card.cooldown_ms, legacy_target_category=card.category,
                one_job=card.description_tr, candidate_effect=f'{CHARGE_MS // 1000} sn dolum · {AIM_MS / 1000:g} sn nişan · {LOCK_DAMAGE} ham hasar',
                rarity_signature=card.signature_mechanic, visible_feedback=card.telegraph_tr,
                counterplay=card.counterplay_tr, parameters=card.runtime_parameters,
                runtime_status='main_game', art_status='runtime_registered')
    roster['modules'].append(spec)
    write_document(roster_path, roster)
    public = dict(spec, unlock_arena=ARENA, unlock_trophies=ARENA_MINIMUM_RATING_BY_INDEX[ARENA],
                  source_release=SEASON_ID)
    with (destination / 'client/src/canon-data.js').open('a', encoding='utf-8', newline='\n') as stream:
        stream.write('\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'
                     + json.dumps(public, ensure_ascii=False) + ']);\n')


def prepare(previous, destination):
    if ROOT / 'qa_reports' not in destination.parents:
        raise ValueError('Candidate output must stay under qa_reports')
    release = read_json(previous / 'package.json')
    if release['version'] != '2.11.0':
        raise ValueError('Expected the reviewed 2.11.0 candidate')
    paths = release_files()
    assert_canonical_migration_bytes(paths)
    destination.mkdir(parents=True, exist_ok=False)
    for path in paths:
        target = destination / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    for name in (*CONTINUITY_FILES, 'server/data/cosmetic_releases_v1.json'):
        shutil.copyfile(previous / name, destination / name)
    weekly = read_json(ROOT / WEEKLY_PATH)
    prior_weekly = read_json(previous / WEEKLY_PATH)
    weekly['windows'] = [row for row in prior_weekly['windows'] if row['season'] < 9] + [
        row for row in weekly['windows'] if row['season'] >= 9]
    weekly['season_windows'] = prior_weekly['season_windows']
    write_document(destination / WEEKLY_PATH, weekly)
    stage_module(destination)
    patch_identity(destination, VERSION, release['gridshard']['androidVersionCode'] + 1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    prepare(args.previous.resolve(), args.destination.resolve())
