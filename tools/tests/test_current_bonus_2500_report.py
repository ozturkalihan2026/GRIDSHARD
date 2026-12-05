"""Protect fair comparisons of 2.5s, 3s and the unchanged stock rule."""
from copy import deepcopy
import json
import unittest
import pytest
from tools.check_current_bonus_2500 import validate, probe
from tools.check_current_bonus_rate import validate_grants

pytestmark = pytest.mark.usefixtures('archived_bonus_sources')


class Bonus2500EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.late = json.loads(probe.OUTPUTS['late'].read_text(encoding='utf-8'))
        cls.fresh = json.loads(probe.OUTPUTS['fresh'].read_text(encoding='utf-8'))

    def test_complete_2500ms_reports_share_the_exact_reference_baselines(self):
        self.assertEqual(validate(self.late)['pairs']['count'], 9)
        self.assertEqual(validate(self.fresh)['pairs']['count'], 118)

    def test_reused_baseline_cannot_be_silently_recomputed_or_changed(self):
        changed = deepcopy(self.fresh); changed['matches'][0]['runtime_seconds'] += 1
        with self.assertRaisesRegex(ValueError, 'Reused baseline differs'):
            validate(changed)

    def test_new_run_count_cannot_include_reused_baselines(self):
        changed = deepcopy(self.fresh); changed['new_runs'] *= 2
        with self.assertRaisesRegex(ValueError, 'counts mismatch'):
            validate(changed)

    def test_effective_2500ms_grants_are_distinct_from_3000ms_and_reject_bursts(self):
        grants = [dict(side='a', amount=1, at_ms=0), dict(side='a', amount=1, at_ms=2500)]
        validate_grants(grants, 0, 10, interval_ms=2500)
        with self.assertRaisesRegex(ValueError, 'less than 3s'):
            validate_grants(grants, 0, 10)
        grants[1]['at_ms'] = 2400
        with self.assertRaisesRegex(ValueError, 'less than 2.5s'):
            validate_grants(grants, 0, 10, interval_ms=2500)


if __name__ == '__main__':
    unittest.main()
