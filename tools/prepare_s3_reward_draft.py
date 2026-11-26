"""Audit the S3 event/season reward plan against separately sealed S1 and S2 stock."""
import argparse
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import json

from prepare_s2_reward_draft import ROOT, build as build_s2
from prepare_liveops_calendar import stage_rewards
from app.arena_canon import reward_shards_for_rarity
from app.cosmetic_releases import CosmeticReleaseRegistry, REGISTRY, S3_ART_THEMES
from app.liveops_calendar import expected_sources, resources, propose, seal, LiveopsCalendar
from app.module_roster import MODULE_SPECS

OUTPUT = ROOT / 'docs/planning/s3-reward-draft-v1.json'
START = datetime(2027, 1, 25, tzinfo=timezone.utc)


def build():
    s2 = build_s2()
    previous = stage_rewards(s2, propose(s2), now=datetime(2026, 11, 26, tzinfo=timezone.utc))
    baseline = CosmeticReleaseRegistry(previous)
    document = {**deepcopy(REGISTRY.document), 'releases': deepcopy(previous['releases']),
                'require_fresh_from': deepcopy(previous['require_fresh_from'])}
    sources = expected_sources(START)
    targets = [sources[0], sources[1], sources[-1]]
    new_ids = []
    for theme, (source, period) in zip(S3_ART_THEMES, targets):
        cosmetics = {'avatar_frame_id': f'{theme}_frame', 'profile_background_id': f'{theme}_background'}
        new_ids.extend(cosmetics.values())
        document['releases'].append(dict(id=f's3-{theme}', source=source, period_id=period, status='draft',
            placements=[dict(slot=40 if source == 'season_road' else 1, cosmetics=cosmetics)]))
    team = sources[2]
    team_cosmetics = {'team_emblem_id':'abyss_sigil','team_frame_id':'abyss_team_frame','team_name_color_id':'abyss_team_name'}
    new_ids.extend(team_cosmetics.values())
    document['releases'].append(dict(id='s3-team-derin-akim', source=team[0], period_id=team[1], status='draft',
        placements=[dict(slot=1, cosmetics=team_cosmetics)]))
    for index, (source, period) in enumerate(sources[3:6]):
        module = ('burst_cannon','barrier','railgun')[index]
        rarity = MODULE_SPECS[module]['rarity']
        placements = []
        for prize in s2['resource_weeks'][index]['prizes']:
            values = dict(prize, module_definition_id=module,
                          module_shards=reward_shards_for_rarity(prize['module_shards'], rarity))
            slot = values.pop('position')
            placements.append(dict(slot=slot, cosmetics={}, resources=values))
        document['releases'].append(dict(id=f's3-resources-{index+1}', source=source, period_id=period,
            status='draft', reward_kind='resource_only', placements=placements))
    if len(set(new_ids)) != 9 or set(new_ids) & set(baseline.used):
        raise ValueError('S3 stock overlaps earlier seasons')
    registry = CosmeticReleaseRegistry(document)
    chosen = [registry.releases[key] for key in sources]
    draft = dict(season_id='gridshard_2027_01_25', season_number=3, planned_module_id='ember_launcher',
                 starts_at_proposed=START.isoformat().replace('+00:00','Z'),
                 ends_at_proposed=(START+timedelta(days=28)).isoformat().replace('+00:00','Z'), cosmetic_catalog=document)
    calendar = seal({**propose(draft),'minimum_server_version':'2.6.0'})
    LiveopsCalendar({'schema_version':1,'periods':[calendar]})
    return dict(status='draft', runtime_activation=False, player_items=new_ids[:6], team_items=new_ids[6:],
                budget=resources(chosen), calendar=calendar, releases=chosen)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = build()
    expected = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    if args.write:
        OUTPUT.write_text(expected, encoding='utf-8')
    elif OUTPUT.read_text(encoding='utf-8') != expected:
        raise SystemExit('S3 draft differs from its reviewed inputs')
    print(json.dumps({key:result[key] for key in ('status','runtime_activation','budget')}))
