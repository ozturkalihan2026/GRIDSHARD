"""Guard the diagnostic's resource and coverage claims without accepting a card."""
from copy import deepcopy
import unittest

from tools.balance_recoil_cannon import cases, funded_levels, rarity
from app.game.catalog import BASIC_MODULE_DEFINITIONS
from app.game import battle_pool
from app.game.talents import TALENT_LEVELS
from app.meta_progression import rarity_upgrade_cost
from app.module_roster import MODULE_SPECS
from tools.recoil_cannon_candidate import candidate_catalog


class RecoilBalanceTests(unittest.TestCase):
    def test_shared_wallet_and_bound_fragments_reconcile_every_upgrade(self):
        deck = ('recoil_cannon', 'laser', 'barrier', 'repair', 'emp', 'cleanser')
        stock = {'common': 72, 'rare': 36, 'epic': 0, 'legendary': 0}
        result = funded_levels(deck, 19274, stock)
        total = 0
        for key, level in result['levels'].items():
            costs = [rarity_upgrade_cost(rarity(key), i) for i in range(level-1)]
            total += sum(c['circuit_credits'] for c in costs)
            self.assertEqual(stock[rarity(key)] - sum(c['shards'] for c in costs), result['remaining_fragments'][key])
            self.assertGreaterEqual(result['remaining_fragments'][key], 0)
        self.assertEqual(total, result['spent_credits'])
        self.assertEqual(total + result['remaining_credits'], 19274)
        self.assertLessEqual(total, 19274)

    def test_rare_card_cannot_use_common_pieces_or_free_credits(self):
        deck = ('recoil_cannon', 'laser', 'barrier', 'repair', 'emp', 'cleanser')
        result = funded_levels(deck, 33072, {'common': 1000, 'rare': 0})
        self.assertEqual(result['levels']['recoil_cannon'], 1)
        self.assertGreater(result['levels']['laser'], 1)
        empty = funded_levels(deck, 0, {'common': 1000, 'rare': 1000})
        self.assertEqual(set(empty['levels'].values()), {1})

    def test_matrix_covers_both_sides_all_core_types_and_valid_talents(self):
        matrix = cases(2)
        self.assertEqual(len(matrix)*2, 436)
        cores = [c for c in matrix if c['axis'] == 'cores']
        self.assertEqual(len({c['core'] for c in cores}), 7)
        self.assertEqual({c['level'] for c in cores}, {1, 15})
        talents = [c for c in matrix if c['axis'] == 'talents']
        self.assertEqual(len({tuple(c['picks'].items()) for c in talents}), 16)
        for c in talents:
            for tier in c['picks']:
                self.assertGreaterEqual(c['level'], TALENT_LEVELS['rare'][int(tier)])
        for axis in ('cores', 'synergies', 'talents', 'budget'):
            self.assertEqual({c['slot_side'] for c in matrix if c['axis'] == axis}, {'a', 'b'})

    def test_failed_diagnostic_restores_every_temporary_catalog_entry(self):
        original = deepcopy(MODULE_SPECS)
        definitions = dict(BASIC_MODULE_DEFINITIONS)
        selectable = battle_pool.PLAYER_SELECTABLE_MODULE_IDS
        with self.assertRaisesRegex(RuntimeError, 'controlled failure'):
            with candidate_catalog():
                self.assertIn('recoil_cannon', BASIC_MODULE_DEFINITIONS)
                raise RuntimeError('controlled failure')
        self.assertEqual(MODULE_SPECS, original)
        self.assertEqual(BASIC_MODULE_DEFINITIONS, definitions)
        self.assertEqual(battle_pool.PLAYER_SELECTABLE_MODULE_IDS, selectable)


if __name__ == '__main__':
    unittest.main()
