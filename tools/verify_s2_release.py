"""Check Season 2 time and acquisition on the exact staged release data."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))


def main():
    from app import competition_control as competition, free_economy_rewards as economy
    from app.arena_canon import unlocked_module_ids
    from app.competition_cycle import competition_cycle, weekly_cycle
    from app.first_season_profile import PROFILE
    from app.game.catalog import get_module_definition
    from app.game.catalog_view import build_module_catalog_view
    from app.liveops_calendar import expected_sources, load_calendar
    from app.cosmetic_releases import REGISTRY
    from app.shop_offers import load_catalog
    from app.release_updates import active_update_notices
    from app.version import VERSION

    assert VERSION == '2.5.2' and PROFILE['status'] == 'published'
    assert os.environ.get('GRIDSHARD_RUNTIME_MODE') == 'production'
    assert os.environ.get('GRIDSHARD_SEASON_AUTO_CYCLES') == '1'
    assert competition.configured_start() == competition.configured_start(team=True)
    assert competition.configured_start() == datetime(2026, 11, 24, tzinfo=timezone.utc)
    start = datetime(2026, 12, 28, tzinfo=timezone.utc)
    previous_end = datetime(2026, 12, 22, tzinfo=timezone.utc)
    end = datetime(2027, 1, 25, tzinfo=timezone.utc)
    step = timedelta(seconds=1)
    identity = 'gridshard_2026_12_28'
    module = 'recoil_cannon'
    profile = dict(load_calendar().periods[identity])
    assert profile['status'] == 'published' and profile['new_module_ids'] == [module]
    assert profile['starts_at'] == start.isoformat().replace('+00:00', 'Z')
    assert profile['ends_at'] == end.isoformat().replace('+00:00', 'Z')
    assert get_module_definition(module).runtime_parameters == {'recoil_hp': 16}
    assert len(build_module_catalog_view()['modules']) == 24
    announce = datetime(2026, 12, 21, tzinfo=timezone.utc)
    assert all(item['version'] != VERSION for item in active_update_notices(announce - step))
    assert active_update_notices(announce)[-1]['version'] == VERSION
    assert competition.launch_status(previous_end - step)['active']
    for moment in (previous_end, start - step, start):
        assert not competition.launch_status(moment)['active']
        assert not competition.launch_status(moment, team=True)['active']
        assert not economy.enabled(moment)
        assert module not in unlocked_module_ids(9999, (module,), moment=moment)
    competition.confirm_s1_closeout()
    assert not competition.launch_status(start - step)['active']
    assert not economy.enabled(start - step)
    for moment in (start, start + step, end - step):
        assert competition.launch_status(moment)['season_number'] == 2
        assert competition.launch_status(moment)['active'] and competition.launch_status(moment, team=True)['active']
        assert economy.enabled(moment)
        assert len(unlocked_module_ids(0, moment=moment)) == 6
        assert module not in unlocked_module_ids(599, (module,), moment=moment)
        assert module in unlocked_module_ids(600, moment=moment)
    assert module in unlocked_module_ids(600, moment=end)
    assert not competition.launch_status(end)['active']
    assert competition_cycle(start, team=True)['starts_at'] == start
    assert [weekly_cycle(start + timedelta(days=7 * i))['id'] for i in range(4)] == [
        '2026-W53', '2027-W01', '2027-W02', '2027-W03']
    assert all(REGISTRY.releases[key]['status'] == 'published' for key in expected_sources(start))
    offers = load_catalog().document['offers']
    assert all(row['status'] == 'published' and row['price']['currency'] in {'circuit_credits', 'flux_shards'} for row in offers)
    print(json.dumps({'version': VERSION, 's1_closes': previous_end.isoformat(), 's2_starts': start.isoformat(),
                      's2_ends': end.isoformat(), 'reward_sources': len(expected_sources(start)),
                      'budget': profile['resource_budget'], 'starting_modules': 6, 'arena_3_threshold': 600,
                      'shop_offers': len(offers), 'verified': True}))


if __name__ == '__main__':
    main()
