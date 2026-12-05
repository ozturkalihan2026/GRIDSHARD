from copy import deepcopy
import json
import unittest
import pytest
from tools.recoil_counterplay_review import matrix,picks,ledger,SUPPORTS
from tools.check_recoil_counterplay_review import OUTPUT,validate

pytestmark = pytest.mark.usefixtures('archived_recoil_counterplay_sources')


class RecoilCounterplayProtocolTests(unittest.TestCase):
    def test_signature_costs_are_equal_at_both_real_unlock_levels(self):
        deck=('recoil_cannon',*SUPPORTS['control'])
        for level in (9,15):
            selections={k:picks(k,level,True) for k in deck}
            power=ledger(deck,{k:level for k in deck},selections)
            selections=deepcopy(selections);selections['recoil_cannon']['1']='resilience'
            self.assertEqual(power,ledger(deck,{k:level for k in deck},selections))

    def test_talents_do_not_cross_rarity_level_gates(self):
        self.assertEqual(set(picks('recoil_cannon',9,True)),{'0','1'})
        self.assertEqual(set(picks('shield_breaker',9,True)),{'0'})
        self.assertEqual(picks('repair',15,False),{})

    def test_review_has_complete_live_rule_and_core_controls(self):
        cases=matrix()
        self.assertEqual(len(cases),176)
        self.assertEqual(sum(not c['afk'] for c in cases),12)
        cores=[c for c in cases if c['axis']=='core-extremes']
        self.assertEqual(len({c['core'] for c in cores}),7)
        self.assertEqual({c['core_path'] for c in cores},{'energy','charge'})
        self.assertEqual({c['side'] for c in cores},{'a','b'})
        self.assertTrue(all(c['full'] and c['afk'] for c in cores))


class RecoilCounterplayEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads(OUTPUT.read_text(encoding='utf-8'))

    def test_recorded_matrix_is_complete(self):
        self.assertEqual(sum(r['matches'] for r in validate(self.report).values()),176)

    def test_ai_results_cannot_grant_release_acceptance(self):
        changed=deepcopy(self.report);changed['release_accepted']=True
        with self.assertRaisesRegex(ValueError,'approve'):
            validate(changed)

    def test_same_price_extra_talent_change_invalidates_signature_isolation(self):
        changed=deepcopy(self.report)
        row=next(r for r in changed['matches'] if r['case']['axis']=='signature')
        row['selected'][row['case']['side']]['recoil_cannon']['0']='resilience'
        with self.assertRaisesRegex(ValueError,'isolated signature'):
            validate(changed)

    def test_early_stop_cannot_be_reported_as_full_censored_observation(self):
        changed=deepcopy(self.report)
        row=next(r for r in changed['matches'] if not r['finished']);row['seconds']=899
        with self.assertRaisesRegex(ValueError,'full censored'):
            validate(changed)

    def test_finish_requires_destroyed_losing_core(self):
        changed=deepcopy(self.report)
        row=next(r for r in changed['matches'] if r['finished'])
        row['core_hp']['b' if row['winner']=='a' else 'a']=1
        with self.assertRaisesRegex(ValueError,'living losing core'):
            validate(changed)

    def test_tail_damage_cannot_exceed_whole_match(self):
        changed=deepcopy(self.report)
        row=changed['matches'][0]
        row['tail_from_600s']['core_damage']=row['total'].get('core_damage',0)+1
        with self.assertRaisesRegex(ValueError,'Tail counters'):
            validate(changed)


if __name__=='__main__':unittest.main()
