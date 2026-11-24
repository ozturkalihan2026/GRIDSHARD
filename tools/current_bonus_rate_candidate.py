"""Offline-only bonus pacing hypothesis. Production must never import this tool."""
from contextlib import ExitStack
from math import floor
from unittest.mock import patch


class BonusRateCandidate:
    """One earned bonus per player per interval, first eligible grant immediate.

    Both HP banks carry over. Reaching the normal Current cap still clears them.
    A quiet tick may pay previously earned banks; elapsed idle time never pays
    catch-up bursts. Only damage_exchange grants are paced, not core rewards.
    """
    def __init__(self, *, enabled=True, start_ms=0, interval_ms=3000):
        if interval_ms <= 0 or start_ms < 0:
            raise ValueError('Invalid offline bonus pacing interval')
        self.enabled = enabled; self.start_ms = start_ms; self.interval_ms = interval_ms
        self.last_grant = {}; self.grants = []; self.stack = ExitStack()

    def __enter__(self):
        from app.game import pressure_current, battle_actions_v2
        self.pressure = pressure_current
        self.original_settle = pressure_current.settle_combat_current
        tick = battle_actions_v2.tick

        def paced_tick(e):
            if self.enabled and e.state.elapsed_ms >= self.start_ms:
                for side in sorted(e.state.players):
                    self.settle(e, side)
            return tick(e)

        self.stack.enter_context(patch.object(pressure_current, 'settle_combat_current', self.settle))
        self.stack.enter_context(patch.object(battle_actions_v2, 'tick', paced_tick))
        return self

    def __exit__(self, *args):
        return self.stack.__exit__(*args)

    def settle(self, e, side):
        now = e.state.elapsed_ms
        if not self.enabled or now < self.start_ms:
            return self.original_settle(e, side)
        c = e.circuit_credit_config; p = e.state.players[side]
        if p.circuit_credits >= c.maximum_current:
            self.pressure.clear_combat_progress(p)
            return
        prior = self.last_grant.get((e, side))
        if prior is not None and now-prior < self.interval_ms:
            return
        pairs = min(floor((p.damage_current_progress+1e-8)/c.damage_current_threshold),
                    floor((p.defense_current_progress+1e-8)/c.defense_current_threshold))
        if pairs < 1:
            return
        p.damage_current_progress = max(0, p.damage_current_progress-c.damage_current_threshold)
        p.defense_current_progress = max(0, p.defense_current_progress-c.defense_current_threshold)
        before = p.total_circuit_credits_earned
        p.damage_current_earned += 1
        e.award_circuit_credits(side, 1, 'damage_exchange')
        if p.total_circuit_credits_earned-before != 1:
            raise ValueError('Offline bonus did not reconcile with authoritative grant')
        self.last_grant[(e, side)] = now
        self.grants.append(dict(at_ms=now, side=side, amount=1))
        if p.circuit_credits >= c.maximum_current:
            self.pressure.clear_combat_progress(p)
