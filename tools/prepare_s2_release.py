"""Prepare the same reviewed Season 2 source for the server and signed Android build."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

from package_release import ROOT, release_files, sha256
from prepare_liveops_calendar import DRAFT_PATH, build, stage_rewards, write_document
from prepare_s2_reward_draft import FROZEN

from app.game.recoil_cannon import definition
from app.liveops_calendar import LiveopsCalendar, seal, utc

VERSION = '2.5.2'
VERSION_CODE = 18
S2 = 'gridshard_2026_12_28'

BODY_TR = 'Geri Tepme Topu, yeni sezon görevleri ve özgün ödüller Sezon 2 ile açılır. Sezon 2 ve iki turnuva 28 Aralık 2026 saat 03.00’te (Türkiye saati) başlar. Geri Tepme Topu, Devre Yolu’nda 600 kupa eşiğinde ücretsiz ve kalıcı olarak açılır.'
BODY_EN = 'Recoil Cannon, new season orders and original rewards unlock with Season 2. Season 2 and both tournaments begin on December 28, 2026 at 00:00 UTC. Recoil Cannon unlocks permanently for free at 600 peak trophies on Circuit Road.'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def patch_identity(destination, version=VERSION, version_code=VERSION_CODE):
    for name, values in (('package.json', {'version': version}), ('config/android-production.json', {
        'versionName': version, 'versionCode': version_code,
    })):
        path = destination / name
        document = read_json(path)
        document.update(values)
        if name == 'package.json':
            document['gridshard']['androidVersionCode'] = version_code
        write_document(path, document)
    replacements = {
        'server/app/version.py': [(r'^VERSION = "[^"]+"', f'VERSION = "{version}"')],
        'android/app/build.gradle': [(r'versionCode \d+', f'versionCode {version_code}'),
                                     (r'versionName "[^"]+"', f'versionName "{version}"')],
        'client/index.html': [(r'(id="boot-version"[^>]*data-version=")[^"]+("[^>]*>)[^<]+', rf'\g<1>{version}\2Sürüm: {version}'),
                              (r'(id="ui-build-version">)[^<]+', rf'\g<1>{version}')],
    }
    for name, patterns in replacements.items():
        path = destination / name
        value = path.read_text(encoding='utf-8')
        for pattern, replacement in patterns:
            value, count = re.subn(pattern, replacement, value, flags=re.M)
            if count != 1:
                raise ValueError(f'Unexpected release identity in {name}')
        path.write_text(value, encoding='utf-8', newline='\n')


def stage_module(destination):
    manifest_path = destination / 'server/data/season_module_releases_v2.json'
    manifest = read_json(manifest_path)
    release = next(row for row in manifest['roadmap'] if row['season_offset'] == 1)
    d = definition()
    module, = release['modules']
    if module['id'] != d.id or module['arena_unlock'] != 3:
        raise ValueError('S2 module no longer matches the accepted design')
    release.update(status='published', season_id=S2, season_number=2, free_economy_revision=1)
    module['release_checks'] = dict.fromkeys(manifest['policy']['release_requires'], True)
    write_document(manifest_path, manifest)

    roster_path = destination / 'server/data/module_roster_v2.json'
    roster = read_json(roster_path)
    if len(roster['modules']) != 24 or any(row['id'] == d.id for row in roster['modules']):
        raise ValueError('Expected the frozen S1 base roster')
    spec = dict(id=d.id, name_tr=d.name_tr, category=d.combat_class, rarity=d.rarity,
        current_cost=d.current_cost, max_hp=d.max_hp, base_damage=d.base_damage, cooldown_ms=d.cooldown_ms,
        legacy_target_category=d.category, one_job=d.description_tr,
        candidate_effect='50 hasar / 3 sn · 16 kendi CAN', rarity_signature=d.signature_mechanic,
        visible_feedback=d.telegraph_tr, counterplay=d.counterplay_tr, parameters=d.runtime_parameters,
        runtime_status='main_game', art_status='runtime_registered')
    roster['modules'].append(spec)
    write_document(roster_path, roster)
    path = destination / 'client/src/canon-data.js'
    client_spec = dict(spec, unlock_arena=3, unlock_trophies=600, source_release=S2)
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write('\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'
                     + json.dumps(client_spec, ensure_ascii=False) + ']);\n')


def stage_notice(destination):
    path = destination / 'server/data/game_updates.json'
    updates = [item for item in read_json(path) if item['version'] not in {'2.5.1', VERSION}]
    updates.extend([
        dict(version='2.5.1', release_date='2026-11-25',
             body_tr='Günlük ödülleri alırken yaşanan bekleme süresi kısaltıldı.',
             body_en='Reduced the wait when claiming daily rewards.'),
        dict(version=VERSION, release_date='2026-12-21', publish_at='2026-12-21T00:00:00Z',
             body_tr=BODY_TR, body_en=BODY_EN),
    ])
    write_document(path, updates)
    path = destination / 'server/data/release_announcements_v1.json'
    document = read_json(path)
    notice_id = 'preview-2-5-2-season-two'
    document['announcements'] = [item for item in document['announcements'] if item['notice_id'] != notice_id]
    title_tr, title_en = 'GRIDSHARD Sezon 2', 'GRIDSHARD Season 2'
    document['announcements'].append(dict(notice_id=notice_id, target_version=VERSION, min_server_version=VERSION,
        status='published', delivery='popup_and_system', target_release_on='2026-12-21', season_starts_on='2026-12-28',
        publish_at='2026-12-21T00:00:00Z', expires_at='2027-01-04T00:00:00Z',
        title_tr=title_tr, title_en=title_en, body_tr=BODY_TR, body_en=BODY_EN,
        released_title_tr=title_tr, released_title_en=title_en, released_body_tr=BODY_TR, released_body_en=BODY_EN))
    from app.release_announcements import validate
    write_document(path, validate(document))


def finalize(destination, reviewed_at):
    """Import generated runtime inputs in a fresh interpreter before sealing them."""
    from app.shop_offers import ShopOfferCatalog, seal_offer
    from prepare_reward_definitions import economy_policy

    data = destination / 'server/data'
    write_document(data / 'free_economy_rewards_v1.json', economy_policy())
    path = data / 'shop_offers_v1.json'
    offers = read_json(path)
    art = 'assets/ui/module-candidates-v1/recoil_cannon-s.webp'
    row = next(item for item in offers['offers'] if item['id'] == 'weekly.module-parts')
    row['targets'].append(dict(module_definition_id='recoil_cannon', rarity='rare',
        name_tr='Geri Tepme Topu', name_en='Recoil Cannon',
        art={'path':art, 'sha256':sha256(destination / 'client' / art)}))
    row['content_hash'] = seal_offer(row)['content_hash']
    catalog = ShopOfferCatalog(offers)
    for item in offers['offers']:
        catalog = catalog.publish(item['id'], item['revision'], moment=reviewed_at)
    write_document(path, catalog.document)
    period, = build()['periods']
    calendar = {'schema_version':1, 'periods':[seal(dict(period, status='published', minimum_server_version=VERSION))]}
    LiveopsCalendar(calendar)
    write_document(data / 'liveops_calendar_v1.json', calendar)


def prepare(destination, reviewed_at):
    destination = destination.resolve()
    if not destination.is_relative_to(ROOT / 'qa_reports'):
        raise ValueError('The isolated release must be under qa_reports')
    period, = build()['periods']
    rewards = stage_rewards(read_json(DRAFT_PATH), period, now=utc(reviewed_at))
    files = release_files()
    destination.mkdir(parents=True, exist_ok=False)
    for source in files:
        target = destination / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    patch_identity(destination)
    stage_module(destination)
    stage_notice(destination)
    shutil.copyfile(FROZEN / 'first_season_launch_v1.json', destination / 'server/data/first_season_launch_v1.json')
    write_document(destination / 'server/data/cosmetic_releases_v1.json', rewards)
    subprocess.run([sys.executable, 'tools/prepare_s2_release.py', str(destination), '--reviewed-at', reviewed_at, '--finalize'],
                   cwd=destination, check=True)
    print(str(destination))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--reviewed-at', required=True)
    parser.add_argument('--finalize', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.finalize:
        if args.destination.resolve() != ROOT:
            parser.error('Finalization can only run inside the staged copy')
        finalize(ROOT, args.reviewed_at)
    else:
        prepare(args.destination, args.reviewed_at)
