"""Isolate the future 2.6 Android assets without publishing the S3 server profile."""
import argparse
import json
from pathlib import Path
import shutil

from prepare_s2_release import ROOT, patch_identity, release_files, stage_module, stage_notice
from app.arena_canon import ARENA_MINIMUM_RATING_BY_INDEX
from app.game.ember_launcher import definition
from app.release_announcements import validate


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
        body_tr='Günlük Devre Deneyi, Keşif Günlüğü, Kor Fırlatıcı ve S3 ödülleri için hazırlık yapıldı.',
        body_en='Prepared the Daily Circuit Challenge, Discovery Journal, Ember Launcher and Season 3 rewards.'))
    updates_path.write_text(json.dumps(updates, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    notices_path = destination / 'server/data/release_announcements_v1.json'
    notices = json.loads(notices_path.read_text(encoding='utf-8'))
    tr = ('Günlük Devre Deneyi yedi özgün problem ve Keşif Günlüğü getiriyor. Kor Fırlatıcı ve yeni ödüller, '
          'S2 kapanışı doğrulandıktan sonra 25 Ocak saat 03.00 TRT hedefiyle Sezon 3’te açılacak.')
    en = ('Daily Circuit Challenge brings seven original problems and a Discovery Journal. Ember Launcher and new rewards '
          'are planned for January 25 at 00:00 UTC with Season 3, after Season 2 settlement is confirmed.')
    notices['announcements'].append(dict(notice_id='preview-2-6-0-season-three', target_version='2.6.0', min_server_version='2.5.2',
        status='published', delivery='popup_and_system', target_release_on='2027-01-18', season_starts_on='2027-01-25',
        publish_at='2027-01-11T00:00:00Z', expires_at='2027-02-01T00:00:00Z', title_tr='GRIDSHARD Sezon 3',
        title_en='GRIDSHARD Season 3', body_tr=tr, body_en=en, released_title_tr='GRIDSHARD Sezon 3',
        released_title_en='GRIDSHARD Season 3', released_body_tr=tr, released_body_en=en))
    notices_path.write_text(json.dumps(validate(notices), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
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
