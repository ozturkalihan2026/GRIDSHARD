"""Guard matched pacing evidence, actual payouts and publication boundaries."""
from copy import deepcopy
import json
import unittest
import pytest
from tools.check_current_bonus_rate import validate, validate_grants, probe

pytestmark = pytest.mark.usefixtures('archived_bonus_sources')


class BonusRateEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.late = json.loads(probe.OUTPUTS['late'].read_text(encoding='utf-8'))
        cls.fresh = json.loads(probe.OUTPUTS['fresh'].read_text(encoding='utf-8'))

    def test_late_evidence_has_all_nine_matched_stalls(self):
        self.assertEqual(validate(self.late)['pairs']['count'], 9)

    def test_fresh_evidence_has_both_sides_levels_and_all_active_cards(self):
        self.assertEqual(validate(self.fresh)['pairs']['count'], 118)
        rows = self.fresh['matches']
        self.assertEqual({r['case']['level'] for r in rows}, {1, 9, 15})
        self.assertEqual({r['case']['side'] for r in rows}, {'a', 'b'})
        cards = {k for r in rows for d in r['decks'].values() for k in d}
        self.assertTrue(set(probe.MODULE_SPECS) <= cards)
        self.assertEqual(len({r['case']['core'] for r in rows}), 7)

    def test_burst_payout_cannot_masquerade_as_three_second_pacing(self):
        with self.assertRaisesRegex(ValueError, 'less than 3s'):
            validate_grants([dict(side='a', amount=1, at_ms=0),
                             dict(side='a', amount=1, at_ms=100)], 0, 10)

    def test_fresh_pilot_cannot_hide_disabling_live_afk_rule(self):
        changed = deepcopy(self.fresh); changed['matches'][0]['afk_enabled'] = False
        with self.assertRaisesRegex(ValueError, 'live-rule horizon'):
            validate(changed)

    def test_paired_economy_comparison_cannot_hide_extra_spending(self):
        changed = deepcopy(self.fresh)
        changed['matches'][1]['module_costs']['a']['circuit_credits'] += 1
        with self.assertRaisesRegex(ValueError, 'module budget'):
            validate(changed)

    def test_fixed_ai_results_cannot_be_labelled_human_win_rates(self):
        changed = deepcopy(self.fresh); changed['human_win_rate'] = True
        with self.assertRaisesRegex(ValueError, 'human win rates'):
            validate(changed)


if __name__ == '__main__':
    unittest.main()
