"""Server-owned timed control zones for the Signal Line PvE battle."""
from .engine import BattleEngine, CommandRejected, TICK_MS
from .models import BattleState, BattleStatus, Position
from .operations import module_is_operational
from .result import core_hp


MATCH_TYPE = 'signal_line'
DEFENSE = 'signal-line-defense'
SEASON_ID = 'gridshard_2027_10_18'
TIME_LIMIT_MS = 110_000
FAST_LIMIT_MS = 35_000
HOLD_MS = 8_000
NEXT_ZONE_MS = 3_000
PLAYER_DECK = ('barrier', 'armor', 'laser', 'repair', 'shield', 'cleanser')
ZONES = {
    SEASON_ID: (((1, 0), (2, 0)), ((3, 1), (4, 1)), ((1, 2), (2, 2))),
    'gridshard_2027_11_22': (((2, 2), (3, 2)), ((0, 1), (1, 1)), ((2, 0), (3, 0))),
}
FORMATIONS = {
    SEASON_ID: (('laser', 2, 0), ('emp', 3, 0)),
    'gridshard_2027_11_22': (('laser', 1, 0), ('emp', 2, 2)),
}


class SignalLineBattle(BattleEngine):
    def __init__(self, *, battle_id, player_id, season_id):
        super().__init__(BattleState(battle_id=battle_id, match_type=MATCH_TYPE, season_id=season_id,
                                     ranked_eligible=False, account_player_ids=(player_id,)))
        self.player_id = player_id
        self.zones = tuple(tuple(Position(*cell) for cell in zone) for zone in ZONES[season_id])
        self.completed = 0
        self.hold_ms = 0
        self.next_at_ms = 0
        self.holding = False
        for side in (player_id, DEFENSE):
            self.add_player(side)
            self.grant_module(side, 'starting-core', 'core')
            core = self.board.core_position
            self.set_initial_active_module(side, 'starting-core', core.x, core.y)
        self.set_battle_pool(player_id, PLAYER_DECK)
        for index, (key, x, y) in enumerate(FORMATIONS[season_id]):
            self._place_defender(f'defender-{index}', key, x, y)
        self.start()

    def _place_defender(self, instance_id, key, x, y):
        self.grant_module(DEFENSE, instance_id, key)
        self.set_initial_active_module(DEFENSE, instance_id, x, y)

    def _command_payload_fields(self, kind):
        fields = super()._command_payload_fields(kind)
        return (*fields, 'zone_cell') if kind == 'deploy_module' else fields

    def _command_deployment_candidates(self, player_id, module, payload):
        if player_id != self.player_id or self.completed == len(self.zones):
            raise CommandRejected('Sinyal Hattı yerleştirmeye kapalı.')
        zone = self.zones[self.completed]
        candidates = self._deployment_candidates(player_id, module)
        if 'zone_cell' in payload:
            position = next((cell for cell in zone if f'{cell.x},{cell.y}' == payload['zone_cell']), None)
            if position not in candidates:
                raise CommandRejected('Etkin bölgedeki boş bir hücreyi seç.')
            return [position]
        for position in zone:
            if position in candidates:
                return [position]
        raise CommandRejected('Etkin bölgede boş hücre kalmadı.')

    def _cmd_use_core_power(self, player_id, payload):
        raise CommandRejected('Sinyal Hattı’nda çekirdek gücü kapalı.')

    def apply_damage(self, player_id, instance_id, amount, **kwargs):
        if player_id == DEFENSE and instance_id == 'starting-core':
            return 0
        return super().apply_damage(player_id, instance_id, amount, **kwargs)

    def _evaluate_battle_end(self):
        if self.state.status != BattleStatus.RUNNING:
            return
        if core_hp(self.state.players[self.player_id]) <= 0:
            self._finish_battle(DEFENSE, self.player_id, False, 'core_destroyed')
            return
        elapsed = self.state.elapsed_ms
        if elapsed == 27_000:
            self.deploy_scripted_module(DEFENSE, 'pulse_cannon')
        zone = self.zones[self.completed]
        self.holding = elapsed >= self.next_at_ms and any(
            module.position in zone and module_is_operational(module)
            for module in self.state.players[self.player_id].modules.values()
        )
        if self.holding:
            self.hold_ms += TICK_MS
            if self.hold_ms >= HOLD_MS:
                self.completed += 1
                if self.completed == len(self.zones):
                    self._finish_battle(self.player_id, DEFENSE, False, 'signal_line_complete')
                    return
                self.hold_ms = 0
                self.holding = False
                self.next_at_ms = elapsed + TICK_MS + NEXT_ZONE_MS
                self._emit('signal_line_zone_changed', {'index': self.completed, 'active_at_ms': self.next_at_ms})
        if elapsed + TICK_MS >= TIME_LIMIT_MS:
            self._finish_battle(DEFENSE, self.player_id, False, 'signal_line_timeout')

    def _finish_battle(self, winner_player_id, loser_player_id, is_draw, reason, *, at_tick_end=True):
        if self.state.status == BattleStatus.FINISHED:
            return
        super()._finish_battle(winner_player_id, loser_player_id, is_draw, reason, at_tick_end=at_tick_end)
        self.state.result_summary[self.player_id][MATCH_TYPE] = self.view()

    def view(self):
        elapsed = self.state.finished_at_ms if self.state.finished_at_ms is not None else self.state.elapsed_ms
        return {'zones': [[[position.x, position.y] for position in zone] for zone in self.zones],
                'completed': self.completed, 'hold_ms': self.hold_ms, 'hold_target_ms': HOLD_MS,
                'holding': self.holding, 'next_at_ms': self.next_at_ms,
                'remaining_ms': max(0, TIME_LIMIT_MS - elapsed)}
