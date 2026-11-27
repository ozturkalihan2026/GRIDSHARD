"""Isolate the future 2.6 Android assets without publishing the S3 server profile."""
import argparse
import json
from pathlib import Path
import shutil

from prepare_s2_release import ROOT, patch_identity, release_files, stage_module, stage_notice
from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX
from app.game.ember_launcher import definition


def prepare(destination, version_code):
    destination = destination.resolve()
    if (ROOT / 'qa_reports').resolve() not in destination.parents:
        raise ValueError('Build source must be isolated under qa_reports')
    files = release_files()
    destination.mkdir(parents=True, exist_ok=False)
    for source in files:
        target = destination / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    patch_identity(destination, '2.6.0', version_code)
    stage_module(destination)  # Carry the already prepared S2 client art forward.
    stage_notice(destination)
    updates_path = destination / 'server/data/game_updates.json'
    updates = json.loads(updates_path.read_text(encoding='utf-8'))
    updates.append(dict(version='2.6.0', release_date='2027-01-18', publish_at='2027-01-18T00:00:00Z',
        body_tr='Günlük meta çarkındaki seçili dilimin vurgusu düzeltildi.',
        body_en='Aligned the highlight with the selected segment on the daily meta wheel.'))
    updates_path.write_text(json.dumps(updates, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    weapon = definition()
    row = dict(id=weapon.id, name_tr=weapon.name_tr, name_en='Ember Launcher', category=weapon.combat_class,
        rarity=weapon.rarity, max_hp=weapon.max_hp, current_cost=weapon.current_cost, base_damage=weapon.base_damage,
        cooldown_ms=weapon.cooldown_ms, unlock_arena=5, unlock_trophies=ARENA_MINIMUM_RATING_BY_INDEX[5],
        source_release='gridshard_2027_01_25', parameters=weapon.runtime_parameters)
    canon = destination / 'client/src/canon-data.js'
    with canon.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write('\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'
                     + json.dumps(row, ensure_ascii=False) + ']);\n')
    print(json.dumps({'version':'2.6.0','staging_version_code':version_code,'source':str(destination),
                      'ember_available_in_production':False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--version-code', type=int, required=True)
    args = parser.parse_args()
    prepare(args.destination, args.version_code)
