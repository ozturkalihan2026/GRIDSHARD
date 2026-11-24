"""Validate two real browser clients; this never grants human/release acceptance."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'docs/planning/recoil-cannon-pvp-250-v1.json'
PROJECTS = ('desktop-chromium', 'android-chrome-emulated')
SOURCES = ('client/src/app.js', 'client/src/module-device-art.js',
           'client/src/gridshard-audio.js', 'server/app/main.py',
           'server/app/game/recoil_cannon.py', 'e2e/recoil-cannon-pvp.spec.js')


def hashes():
    return {p: hashlib.sha256((ROOT / p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            for p in SOURCES}


def validate_case(row, project):
    if (row['origin'] != 'automated_pvp' or row['human_balance_accepted'] is not False
            or row['project'] != project):
        raise ValueError('Automated PvP cannot grant human acceptance')
    if row['source_sha256'] != hashes():
        raise ValueError('PvP evidence is stale; run both browser clients again')
    observations = row['observations']
    if len(observations) != 2 or observations[0]['reconnects'] < 2 or observations[1]['reconnects'] < 1:
        raise ValueError('Two clients and an actual reconnect are required')
    events = observations[0]['events']
    if not events or events != observations[1]['events']:
        raise ValueError('Both clients must observe identical authoritative events')
    cursors = [e['cursor'] for e in events]
    if cursors != sorted(set(cursors)):
        raise ValueError('Replayed or unordered events')
    wears = [e for e in events if e['type'] == 'module_recoil']
    if not wears:
        raise ValueError('No real Recoil shot')
    cannon = wears[0]['data']['module_id']
    owner = wears[0]['data']['player_id']
    deaths = [e for e in events if e['type'] == 'module_destroyed' and e['data']['module_id'] == cannon]
    if len(deaths) != 1 or deaths[0]['data']['player_id'] != owner:
        raise ValueError('The worn cannon must be destroyed exactly once')
    for event in wears:
        d = event['data']
        fee = min(16, max(0, d['hp_before'] - 1))
        if (event['cursor'] >= deaths[0]['cursor'] or d['module_id'] != cannon
                or d['player_id'] != owner or d['definition_id'] != 'recoil_cannon'
                or d['requested_hp'] != 16 or d['hp_loss'] != fee
                or d['hp_before'] - d['hp_after'] != fee or d['hp_after'] < 1
                or d['counts_as_enemy_damage'] is not False):
            raise ValueError('Self-wear, one-HP floor or destruction ordering failed')
    finals = row['finals']
    if (len(finals) != 2 or finals[0] != finals[1]
            or finals[0]['reason'] != 'player_forfeit' or finals[0]['loser'] != owner
            or not finals[0]['winner'] or finals[0]['winner'] == owner):
        raise ValueError('Both clients must agree on the real result')


def validate(report):
    if (report['schema_version'] != 1 or report['origin'] != 'automated_pvp'
            or any(report[k] is not False for k in
                   ('release_accepted', 'human_balance_accepted', 'production_changed'))):
        raise ValueError('Integration evidence cannot approve a release or change production')
    if set(report['projects']) != set(PROJECTS):
        raise ValueError('Incomplete two-client browser matrix')
    for project, row in report['projects'].items():
        validate_case(row, project)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    if args.write:
        report = dict(schema_version=1, origin='automated_pvp', release_accepted=False,
                      human_balance_accepted=False, production_changed=False,
                      projects={p: json.loads((ROOT / f'qa_reports/recoil-pvp-{p}.json').read_text(encoding='utf-8'))
                                for p in PROJECTS})
    else:
        report = json.loads(OUTPUT.read_text(encoding='utf-8'))
    validate(report)
    if args.write:
        OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Two-client PvP verified; human balance and release gates remain open')


if __name__ == '__main__':
    main()
