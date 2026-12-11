"""Two defense lines in one continuous battle."""

from .engine import BattleEngine
from .models import BattleState, BattleStatus, ModuleStatus, Position


MATCH_TYPE = 'breakpoint'
DEFENSE = 'breakpoint-defense'
PLAYER_DECK = ('laser', 'pulse_cannon', 'missile_launcher', 'shield_breaker', 'armor', 'repair')
OUTER_LINE = (('armor', 2, 0), ('pulse_cannon', 3, 0))
ROUTE_COMMANDS = {'shield': 'breakpoint_choose_shield', 'artillery': 'breakpoint_choose_artillery'}
ROUTE_FORMATIONS = {
    'shield': (('shield', 2, 0), ('repair', 3, 0), ('pulse_cannon', 3, 1)),
    'artillery': (('railgun', 3, 1), ('pulse_cannon', 2, 0), ('pulse_cannon', 3, 0)),
}
COMMAND_ROUTES = {command: route for route, command in ROUTE_COMMANDS.items()}


class BreakpointBattle(BattleEngine):
    def __init__(self, *, battle_id, player_id, season_id=''):
        super().__init__(BattleState(battle_id=battle_id, match_type=MATCH_TYPE, season_id=season_id,
                                     ranked_eligible=False, account_player_ids=(player_id,)))
        self.player_id = player_id
        self.phase = 'outer'
        self.route = None
        self.inner_defenders = ()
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
        if self.phase == 'preparing' and self.state.status == BattleStatus.RUNNING:
            self._process_commands()
            if self.phase == 'preparing' or self.state.status != BattleStatus.RUNNING:
                return
        super().step()
        if self.state.status != BattleStatus.RUNNING:
            return
        if self.phase == 'outer' and all(unit.hp <= 0 for unit in self.outer_defenders):
            self.phase = 'preparing'
            self._emit('breakpoint_preparation_started', {})

    def _process_command(self, command):
        route = COMMAND_ROUTES.get(command.kind)
        if route is None and (self.phase != 'preparing' or command.kind == 'forfeit_battle'):
            super()._process_command(command)
            return
        try:
            if route is None:
                raise ValueError('Devam etmek için bir geçiş seç.')
            if command.player_id != self.player_id:
                raise ValueError('Bu komut saldırı oyuncusuna ait.')
            self.choose_route(route)
        except ValueError as exc:
            self._emit('command_rejected', {'player_id': command.player_id, 'kind': command.kind, 'reason': str(exc)})

    def choose_route(self, route):
        if self.phase != 'preparing' or self.state.status != BattleStatus.RUNNING:
            raise ValueError('İkinci hatta geçmek için ilk hattı temizle.')
        if route not in ROUTE_FORMATIONS:
            raise ValueError('Geçerli bir savunma hattı seç.')
        self.phase = 'inner'
        self.route = route
        self.inner_core.position = self.board.core_position
        self.inner_core.status = ModuleStatus.ACTIVE
        self.inner_defenders = tuple(self._place(f'inner-{index}', definition, x, y)
                                     for index, (definition, x, y) in enumerate(ROUTE_FORMATIONS[route]))
        self._emit('breakpoint_inner_opened', {
            'route': route,
            'player_current': self.state.players[self.player_id].circuit_credits,
        })

    def view(self):
        targets = []
        if self.phase == 'outer':
            targets.extend((unit, 'defender') for unit in self.outer_defenders)
        elif self.phase == 'inner':
            targets.append((self.inner_core, 'core'))
            targets.extend((unit, 'shield' if unit.definition.id == 'shield' else 'defender')
                           for unit in self.inner_defenders)
        return {'phase': self.phase, 'route': self.route,
                'targets': [{'x': unit.position.x, 'y': unit.position.y, 'kind': kind}
                            for unit, kind in targets if unit.hp > 0],
                'outer_remaining': sum(unit.hp > 0 for unit in self.outer_defenders),
                'outer_total': len(self.outer_defenders), 'preview': not self.state.season_id}
