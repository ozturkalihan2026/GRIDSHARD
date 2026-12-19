"""Prepare an inert S2 stock/budget proposal, preserving the published S1 catalog."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'server'))
from app.cosmetic_releases import CATALOG_PATH, CosmeticReleaseRegistry, S4_ART_THEMES, S5_ART_THEMES, S6_ART_THEMES
from app.module_roster import MODULE_SPECS

OUTPUT = ROOT/'docs/planning/season-2-reward-draft-v1.json'
FROZEN = ROOT/'config/season-releases/S1-20261124'
# Keep the reviewed S2 draft inventory stable as the main catalog gains newer stock.
DRAFT_THEMES = {'aurora', 'solar', 'abyss', 'dockyard', 'workshop',
                'magnetic_bridge', 'copper_weave', 'broken_ring',
                *S4_ART_THEMES, 'expedition_interlock', *S5_ART_THEMES, 'supply_ward',
                *S6_ART_THEMES, 'twin_trace'}


def published_s1_catalog():
    from app.first_season_profile import validate_profile

    proof = json.loads((FROZEN/'manifest.json').read_text(encoding='utf-8'))
    if proof.get('live_verified') is not True or not all(
        sha256((FROZEN/name).read_bytes()).hexdigest() == proof['files'].get(name)
        for name in ('first_season_launch_v1.json', 'cosmetic_releases_v1.json')
    ):
        raise ValueError('Published S1 files do not match the live release pin')
    source = json.loads(CATALOG_PATH.read_text(encoding='utf-8'))
    source['themes'] = [row for row in source['themes'] if row['id'] in DRAFT_THEMES]
    source['items'] = [row for row in source['items'] if row['theme'] in DRAFT_THEMES]
    frozen = json.loads((FROZEN/'cosmetic_releases_v1.json').read_text(encoding='utf-8'))
    first = json.loads((FROZEN/'first_season_launch_v1.json').read_text(encoding='utf-8'))
    by_id = {i['id']: i for i in source['items']}
    if any(by_id.get(i['id']) != i for i in frozen['items']):
        raise ValueError('Published S1 artwork changed')
    registry_doc = deepcopy(source)
    registry_doc['releases'] = deepcopy(frozen['releases'])
    registry_doc['require_fresh_from'] = deepcopy(frozen['require_fresh_from'])
    past = CosmeticReleaseRegistry(registry_doc)
    validate_profile(first, cosmetics=past)
    return first, past


def build():
    first, past = published_s1_catalog()
    registry_doc = deepcopy(past.document)
    by_id = {i['id']: i for i in registry_doc['items']}
    start = datetime(2026,12,28,tzinfo=timezone.utc)
    season = 'gridshard_2026_12_28'
    allocations = [
        dict(source='season_road', period_id=season, slot=40,
            cosmetics=dict(avatar_frame_id='magnetic_bridge_frame', profile_background_id='magnetic_bridge_background')),
        dict(source='season_leaderboard', period_id=season, slot=1,
            cosmetics=dict(avatar_frame_id='copper_weave_frame', profile_background_id='copper_weave_background')),
        dict(source='weekly_tournament', period_id='2027-W03', slot=1,
            cosmetics=dict(avatar_frame_id='broken_ring_frame', profile_background_id='broken_ring_background')),
        dict(source='team_tournament', period_id=start.date().isoformat(), slot=1,
            cosmetics=dict(team_emblem_id='solar_sigil', team_frame_id='solar_team_frame', team_name_color_id='solar_team_name')),
    ]
    selected = [identity for row in allocations for identity in row['cosmetics'].values()]
    if len(set(selected)) != 9 or set(selected) & set(past.used):
        raise ValueError('S2 cannot reuse a previously reserved S1 reward')
    for row in allocations:
        for field, identity in row['cosmetics'].items():
            item = by_id[identity]
            if item['field'] != field or item.get('inventory_pool','competition') != 'competition' or item['status'] != 'approved':
                raise ValueError('Missing reviewed competition stock')
        registry_doc['releases'].append(dict(id='s2-draft-'+row['source'], source=row['source'],
            period_id=row['period_id'], status='draft', placements=[dict(slot=row['slot'], cosmetics=row['cosmetics'])]))
    # Same explicit resource budget as the frozen first-season baseline; different
    # existing common cards support the incoming weapon, without paid shortcuts.
    resource_weeks = []
    for index, module in enumerate(('armor','repair','amplifier')):
        if MODULE_SPECS[module]['rarity'] != 'common':
            raise ValueError('S2 resource piece quantities require a common card')
        year, week, _ = (start+timedelta(days=index*7)).isocalendar()
        period = f'{year}-W{week:02d}'
        prizes = [dict(p, module_definition_id=module) for p in first['resource_weeks'][index]['prizes']]
        resource_weeks.append(dict(period_id=period, prizes=prizes))
        placements = [dict(slot=p['position'], cosmetics={}, resources={k:v for k,v in p.items() if k!='position'}) for p in prizes]
        registry_doc['releases'].append(dict(id=f's2-draft-week-{index+1}', source='weekly_tournament',
            period_id=period, status='draft', reward_kind='resource_only', placements=placements))
    registry = CosmeticReleaseRegistry(registry_doc)
    budget = {k: sum(p[k] for w in resource_weeks for p in w['prizes'])
        for k in ('circuit_credits','flux_shards','module_shards')}
    original_budget = {k: sum(p[k] for w in first['resource_weeks'] for p in w['prizes']) for k in budget}
    if budget != original_budget:
        raise ValueError('S2 draft silently changed the resource budget')
    frozen_hashes = {}
    for path in sorted(FROZEN.glob('*.json')):
        payload = path.read_bytes()
        if path.name == 'manifest.json':
            # Published payloads were verified byte-for-byte in published_s1_catalog.
            payload = payload.replace(b'\r\n', b'\n')
        frozen_hashes[path.name] = sha256(payload).hexdigest()
    return dict(schema_version=1, status='draft', season_id=season, season_number=2,
        operator_approval_required=True, runtime_activation=False,
        starts_at_proposed=start.isoformat().replace('+00:00','Z'),
        ends_at_proposed=(start+timedelta(days=28)).isoformat().replace('+00:00','Z'),
        planned_module_id='recoil_cannon', minimum_server_version='2.5.0',
        allocations=allocations, resource_weeks=resource_weeks, resource_budget=budget,
        player_cosmetic_items=6, team_cosmetic_items=3,
        acceptance=dict(art_and_stock_reviewed=True, general_runtime_profile_ready=False,
            new_module_release_ready=False, economy_and_operator_approved=False,
            final_native_accepted=False, live_ownership_reconciled=False),
        frozen_s1_sha256=frozen_hashes,
        cosmetic_catalog=registry.document)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true');args=parser.parse_args()
    expected=json.dumps(build(),ensure_ascii=False,indent=2)+'\n'
    if args.write:
        OUTPUT.write_text(expected,encoding='utf-8')
    elif not OUTPUT.is_file() or OUTPUT.read_text(encoding='utf-8') != expected:
        raise SystemExit('S2 draft differs; review sources before --write')
    print(json.dumps(dict(draft=True, player_items=6, team_items=3,
        resource_budget=build()['resource_budget'], runtime_activation=False)))


if __name__ == '__main__':
    main()
