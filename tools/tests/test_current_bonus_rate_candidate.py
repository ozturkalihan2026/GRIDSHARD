"""Behavioral contract for the isolated 3s bonus candidate."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'server'))
from app.game import battle_actions_v2, pressure_current
from app.game.engine import BattleEngine
from app.game.models import BattleState
from tools.current_bonus_rate_candidate import BonusRateCandidate


def engine():
    e = BattleEngine(BattleState('rate-contract'))
    for side in ('a', 'b'):
        e.add_player(side)
        e.grant_module(side, side+'-core', 'core')
        e.set_initial_active_module(side, side+'-core', 2, 1)
    return e


class BonusRateContractTests(unittest.TestCase):
    def test_2500ms_candidate_honors_its_own_boundary_and_carries_surplus(self):
        e = engine(); p = e.state.players['a']
        p.damage_current_progress = 500; p.defense_current_progress = 250
        with BonusRateCandidate(interval_ms=2500) as candidate:
            candidate.settle(e, 'a')
            e.state.elapsed_ms = 2499; candidate.settle(e, 'a')
            self.assertEqual(p.circuit_credits, 8)
            e.state.elapsed_ms = 2500; battle_actions_v2.tick(e)
            self.assertEqual((p.circuit_credits, p.damage_current_progress, p.defense_current_progress), (9, 300, 150))

    def test_first_grant_is_immediate_and_surplus_waits_without_being_lost(self):
        e = engine(); p = e.state.players['a']
        p.damage_current_progress = 500; p.defense_current_progress = 250
        with BonusRateCandidate() as candidate:
            candidate.settle(e, 'a')
            self.assertEqual((p.circuit_credits, p.damage_current_progress, p.defense_current_progress), (8, 400, 200))
            for time in (0, 100, 2999):
                e.state.elapsed_ms = time; candidate.settle(e, 'a')
            self.assertEqual(p.circuit_credits, 8)
            e.state.elapsed_ms = 3000; candidate.settle(e, 'a')
            self.assertEqual((p.circuit_credits, p.damage_current_progress, p.defense_current_progress), (9, 300, 150))

    def test_silent_combat_tick_pays_earned_banks_but_never_catches_up_in_a_burst(self):
        e = engine(); p = e.state.players['a']
        p.damage_current_progress = 500; p.defense_current_progress = 250
        with BonusRateCandidate() as candidate:
            candidate.settle(e, 'a'); e.state.elapsed_ms = 9000
            battle_actions_v2.tick(e)
            battle_actions_v2.tick(e)
            self.assertEqual(p.circuit_credits, 9)
            self.assertEqual(len(candidate.grants), 2)

    def test_players_have_independent_clocks_and_both_banks_are_required(self):
        e = engine()
        with BonusRateCandidate() as candidate:
            for side in ('a', 'b'):
                p = e.state.players[side]; p.damage_current_progress = 100
                candidate.settle(e, side); self.assertEqual(p.circuit_credits, 7)
                p.defense_current_progress = 50; candidate.settle(e, side)
                self.assertEqual(p.circuit_credits, 8)

    def test_cap_discards_banks_but_spending_does_not_reset_pacing_clock(self):
        e = engine(); p = e.state.players['a']; p.circuit_credits = 11
        p.damage_current_progress = 500; p.defense_current_progress = 250
        with BonusRateCandidate() as candidate:
            candidate.settle(e, 'a')
            self.assertEqual((p.circuit_credits, p.damage_current_progress, p.defense_current_progress), (12, 0, 0))
            p.circuit_credits = 9; p.damage_current_progress = 100; p.defense_current_progress = 50
            e.state.elapsed_ms = 100; candidate.settle(e, 'a')
            self.assertEqual(p.circuit_credits, 9)

    def test_before_activation_original_bulk_income_is_preserved_and_hooks_restore(self):
        e = engine(); p = e.state.players['a']
        p.damage_current_progress = 300; p.defense_current_progress = 150
        original = pressure_current.settle_combat_current
        with BonusRateCandidate(start_ms=600000) as candidate:
            candidate.settle(e, 'a'); self.assertEqual(p.circuit_credits, 10)
            self.assertFalse(candidate.grants)
        self.assertIs(pressure_current.settle_combat_current, original)


if __name__ == '__main__':
    unittest.main()
