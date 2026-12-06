"""Two defense lines in one continuous battle."""

from .engine import BattleEngine
from .models import BattleState, BattleStatus, ModuleStatus, Position


MATCH_TYPE = 'breakpoint'
DEFENSE = 'breakpoint-defense'
PLAYER_DECK = ('laser', 'pulse_cannon', 'missile_launcher', 'shield_breaker', 'armor', 'repair')
PUSH_COMMAND = 'breakpoint_push_in'
PREPARATION_MS = 6_000
OUTER_LINE = (('armor', 2, 0), ('pulse_cannon', 3, 0))
INNER_LINE = (('railgun', 3, 1),)
REINFORCEMENT = ('barrier', 2, 0)


class BreakpointBattle(BattleEngine):
    def __init__(self, *, battle_id, player_id, season_id=''):
        super().__init__(BattleState(battle_id=battle_id, match_type=MATCH_TYPE, season_id=season_id,
                                     ranked_eligible=False, account_player_ids=(player_id,)))
        self.player_id = player_id
        self.phase = 'outer'
        self.preparation_ends_at = None
        self.reinforced = False
        self.add_player(player_id)
        self.add_player(DEFENSE)
        self.set_battle_pool(player_id, PLAYER_DECK)
        self.grant_module(player_id, 'pilot-core', 'core')
        self.set_initial_active_module(player_id, 'pilot-core', self.board.core_position.x, self.board.core_position.y)
        self.inner_core = self.grant_module(DEFENSE, 'inner-core', 'core')
        self.outer_defenders = tuple(
            self._place(f'outer-{index}', definition, x, y)
            for index, (definition, x, y) in enumerate(OUTER_LINE)
        )
        self.start()

    def _place(self, instance, definition, x, y):
        unit = self.grant_module(DEFENSE, instance, definition)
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

    def _process_command(self, command):
        if command.kind != PUSH_COMMAND:
            super()._process_command(command)
            return
        try:
            if command.player_id != self.player_id:
                raise ValueError('Bu komut saldırı oyuncusuna ait.')
            self.push_in()
        except ValueError as exc:
            self._emit('command_rejected', {'player_id': command.player_id, 'kind': command.kind, 'reason': str(exc)})

    def push_in(self):
        if self.phase != 'preparing' or self.state.status != BattleStatus.RUNNING:
            raise ValueError('İkinci hatta geçmek için ilk hattı temizle.')
        self._open_inner_line(reinforced=False)

    def _open_inner_line(self, *, reinforced):
        self.phase = 'inner'
        self.preparation_ends_at = None
        self.reinforced = reinforced
        self.inner_core.position = self.board.core_position
        self.inner_core.status = ModuleStatus.ACTIVE
        for index, (definition, x, y) in enumerate(INNER_LINE):
            self._place(f'inner-{index}', definition, x, y)
        if reinforced:
            self._place('inner-reinforcement', *REINFORCEMENT)
        self._emit('breakpoint_inner_opened', {
            'reinforced': reinforced,
            'player_current': self.state.players[self.player_id].circuit_credits,
        })

    def view(self):
        remaining_ms = max(0, self.preparation_ends_at - self.state.elapsed_ms) if self.preparation_ends_at else 0
        return {'phase': self.phase, 'preparation_remaining_ms': remaining_ms, 'reinforced': self.reinforced,
                'outer_remaining': sum(unit.hp > 0 for unit in self.outer_defenders),
                'outer_total': len(self.outer_defenders), 'preview': not self.state.season_id}
