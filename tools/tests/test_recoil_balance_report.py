"""Regression checks for stale/misleading recorded balance evidence."""
from copy import deepcopy
import json
import unittest
import pytest

from tools.check_recoil_balance import OUTPUT, RARE_OUTPUT, validate

pytestmark = pytest.mark.usefixtures('archived_recoil_balance_sources')


class RecoilBalanceReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(OUTPUT.read_text(encoding='utf-8'))

    def test_full_recorded_evidence_is_intact(self):
        self.assertEqual(validate(self.report), 436)

    def test_equal_rarity_control_is_complete(self):
        report = json.loads(RARE_OUTPUT.read_text(encoding='utf-8'))
        self.assertEqual(validate(report, rare_reference=True), 108)

    def test_candidate_replays_match_in_all_fifty_four_shared_cases(self):
        report = json.loads(RARE_OUTPUT.read_text(encoding='utf-8'))
        key = lambda case: json.dumps(case, sort_keys=True)
        original = {key(row['case']): row['candidate'] for row in self.report['pairs']}
        for row in report['pairs']:
            self.assertEqual(original[key(row['case'])], row['candidate'])

    def test_diagnostic_cannot_promote_itself_to_release_acceptance(self):
        changed = deepcopy(self.report)
        changed['release_accepted'] = True
        with self.assertRaisesRegex(ValueError, 'approve'):
            validate(changed)

    def test_dropped_match_cannot_leave_a_complete_matrix_claim(self):
        changed = deepcopy(self.report)
        changed['pairs'].pop()
        with self.assertRaisesRegex(ValueError, 'coverage'):
            validate(changed)

    def test_extra_credit_spend_cannot_hide_inside_a_valid_summary(self):
        changed = deepcopy(self.report)
        row = next(r for r in changed['pairs'] if r['case']['axis'] == 'budget')
        row['candidate']['budgets']['a']['spent_credits'] += 1
        with self.assertRaisesRegex(ValueError, 'Budget ledger'):
            validate(changed)


if __name__ == '__main__':
    unittest.main()
