"""Local Breakpoint rules prototype built on the existing battle engine."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))

from app.game.engine import BattleEngine, TICK_MS
from app.game.models import BattleCommand, BattleState, BattleStatus, ModuleStatus, Position


PLAYER = 'pilot'
DEFENSE = 'breakpoint-defense'
PLAYER_DECK = ('laser', 'pulse_cannon', 'missile_launcher', 'shield_breaker', 'armor', 'repair')
PREPARATION_MS = 6_000
OUTER_LINE = (('armor', 2, 0), ('pulse_cannon', 3, 0))
INNER_LINE = (('railgun', 3, 1),)
REINFORCEMENT = ('barrier', 2, 0)


class BreakpointBattle(BattleEngine):
    def __init__(self):
        super().__init__(BattleState(battle_id='breakpoint-pilot', match_type='breakpoint_pilot',
                                     ranked_eligible=False, account_player_ids=(PLAYER,)))
        self.phase = 'outer'
        self.preparation_ends_at = None
        self.add_player(PLAYER)
        self.add_player(DEFENSE)
        self.set_battle_pool(PLAYER, PLAYER_DECK)
        self.grant_module(PLAYER, 'pilot-core', 'core')
        self.set_initial_active_module(PLAYER, 'pilot-core', self.board.core_position.x, self.board.core_position.y)
        self.inner_core = self.grant_module(DEFENSE, 'inner-core', 'core')
        self.outer_defenders = tuple(
            self._place(DEFENSE, f'outer-{index}', definition, x, y)
            for index, (definition, x, y) in enumerate(OUTER_LINE)
        )
        self.start()

    def _place(self, side, instance, definition, x, y):
        unit = self.grant_module(side, instance, definition)
        unit.position = Position(x, y)
        unit.status = ModuleStatus.ACTIVE
        return unit

    def step(self):
        super().step()
        if self.state.status != BattleStatus.RUNNING:
            return

        now = self.state.elapsed_ms
        if self.phase == 'outer' and all(unit.hp <= 0 for unit in self.outer_defenders):
            self.phase = 'preparing'
            self.preparation_ends_at = now + PREPARATION_MS
            self._emit('breakpoint_preparation_started', {'ends_at_ms': self.preparation_ends_at})
        elif self.phase == 'preparing' and now >= self.preparation_ends_at:
            self._open_inner_line(reinforced=True)

    def push_in(self):
        if self.phase != 'preparing' or self.state.status != BattleStatus.RUNNING:
            raise ValueError('İkinci hatta geçmek için ilk hattı temizle.')
        self._open_inner_line(reinforced=False)

    def _open_inner_line(self, *, reinforced):
        self.phase = 'inner'
        self.preparation_ends_at = None
        self.inner_core.position = self.board.core_position
        self.inner_core.status = ModuleStatus.ACTIVE
        for index, (definition, x, y) in enumerate(INNER_LINE):
            self._place(DEFENSE, f'inner-{index}', definition, x, y)
        if reinforced:
            self._place(DEFENSE, 'inner-reinforcement', *REINFORCEMENT)
        self._emit('breakpoint_inner_opened', {
            'reinforced': reinforced,
            'player_current': self.state.players[PLAYER].circuit_credits,
        })


def simulate(wait_for_current):
    battle = BreakpointBattle()
    player = battle.state.players[PLAYER]
    for tick in range(150_000 // TICK_MS):
        if battle.state.status == BattleStatus.FINISHED:
            break
        if battle.phase == 'preparing' and not wait_for_current:
            battle.push_in()
        if battle.phase != 'preparing' and tick % (2_000 // TICK_MS) == 0 and player.circuit_credits >= 3:
            battle.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
        battle.step()
    stages = [(event.type, event.at_ms, event.data) for event in battle.state.events
              if event.type.startswith('breakpoint_')]
    return {'stages': stages, 'winner': battle.state.winner_player_id, 'finished_at_ms': battle.state.finished_at_ms}


if __name__ == '__main__':
    for wait in (False, True):
        print(simulate(wait))
