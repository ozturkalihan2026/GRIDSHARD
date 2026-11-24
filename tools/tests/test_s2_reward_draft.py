from copy import deepcopy
import json
from pathlib import Path
import unittest
from tools.prepare_s2_reward_draft import build, OUTPUT, CosmeticReleaseRegistry


class S2RewardDraftTests(unittest.TestCase):
    def test_saved_draft_is_inert_and_matches_reviewed_sources(self):
        draft=build()
        self.assertEqual(json.loads(OUTPUT.read_text(encoding='utf-8')),draft)
        self.assertFalse(draft['runtime_activation'])
        self.assertTrue(draft['operator_approval_required'])
        self.assertFalse(draft['acceptance']['general_runtime_profile_ready'])
        self.assertEqual(draft['resource_budget'],dict(circuit_credits=7140,flux_shards=525,module_shards=234))

    def test_three_sets_and_three_resource_weeks_are_unique_without_s1_reuse(self):
        draft=build(); registry=CosmeticReleaseRegistry(draft['cosmetic_catalog'])
        current=[r for r in registry.releases.values() if r['status']=='draft']
        self.assertEqual(len(current),7)
        fresh={v for r in current for p in r['placements'] for v in p['cosmetics'].values()}
        old={v for r in registry.releases.values() if r['status']=='published' for p in r['placements'] for v in p['cosmetics'].values()}
        self.assertEqual(len(fresh),9);self.assertFalse(fresh & old)
        self.assertEqual([w['period_id'] for w in draft['resource_weeks']],['2026-W53','2027-W01','2027-W02'])

    def test_draft_cannot_award_and_a_second_period_cannot_reuse_reserved_art(self):
        draft=build(); registry=CosmeticReleaseRegistry(draft['cosmetic_catalog'])
        with self.assertRaises(ValueError):
            registry.reward('season_road',draft['season_id'],40,{})
        duplicate=deepcopy(draft['cosmetic_catalog'])
        copied=deepcopy(next(r for r in duplicate['releases'] if r['id']=='s2-draft-season_road'))
        copied.update(id='s3-illegal-reuse',period_id='gridshard_2027_01_25')
        duplicate['releases'].append(copied)
        with self.assertRaises(ValueError): CosmeticReleaseRegistry(duplicate)


if __name__=='__main__':unittest.main()
