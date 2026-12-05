"""Guard against misleading causal comparisons in the recorded long-fight report."""
from copy import deepcopy
import json
import unittest
import pytest
from tools.check_long_battle_investigation import OUTPUT, validate
from tools.check_long_battle_income import OUTPUT as PILOT_OUTPUT, validate as validate_pilot

pytestmark = pytest.mark.usefixtures('archived_long_battle_sources')


class LongBattleEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(OUTPUT.read_text(encoding='utf-8'))

    def test_complete_recorded_experiment_reconciles(self):
        summary = validate(self.report)
        self.assertEqual(summary['baseline']['matches'], 36)
        self.assertEqual(sum(g['matches'] for g in summary.values()), 66)

    def test_control_with_different_early_game_is_not_a_matched_comparison(self):
        changed = deepcopy(self.report)
        next(r for r in changed['matches'] if r['arm'] == 'no-healing')['prefix_hash'] = 'wrong'
        with self.assertRaisesRegex(ValueError, 'common pre-600s'):
            validate(changed)

    def test_missing_resource_income_cannot_be_hidden_in_total_wallet(self):
        changed = deepcopy(self.report)
        changed['matches'][0]['stats']['all']['a']['counters']['passive_current'] += 1
        with self.assertRaisesRegex(ValueError, 'income/spend ledger'):
            validate(changed)

    def test_longest_exposure_cannot_exceed_total_exposure(self):
        changed = deepcopy(self.report)
        stats = changed['matches'][0]['stats']['all']['a']
        stats['max_exposed_ms'] = stats['counters'].get('core_exposed_ms', 0)+1
        with self.assertRaisesRegex(ValueError, 'contiguous exposure'):
            validate(changed)

    def test_experiment_cannot_mark_card_as_release_accepted(self):
        changed = deepcopy(self.report); changed['release_accepted'] = True
        with self.assertRaisesRegex(ValueError, 'approve a release'):
            validate(changed)


class LongBattleIncomePilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(PILOT_OUTPUT.read_text(encoding='utf-8'))

    def test_threshold_pilots_are_complete_and_use_the_same_baseline(self):
        summary = validate_pilot(self.report)
        self.assertEqual(sum(g['matches'] for g in summary.values()), 18)

    def test_threshold_arm_cannot_be_relabelled(self):
        changed = deepcopy(self.report)
        changed['matches'][0]['arm'] = 'threshold-x2.0'
        with self.assertRaisesRegex(ValueError, 'arm or horizon'):
            validate_pilot(changed)


if __name__ == '__main__':
    unittest.main()
