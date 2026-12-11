"""A fixed-deck PvE challenge with a server-owned deployment budget."""

from .engine import BattleEngine, CommandRejected
from .models import BattleState, BattleStatus


MATCH_TYPE = 'eight_deployments'
DEFENSE = 'eight-deployments-defense'
DEPLOYMENT_LIMIT = 8
EFFICIENCY_LIMIT = 6
TIME_LIMIT_MS = 100_000
PLAYER_DECK = ('laser', 'pulse_cannon', 'shield_breaker', 'armor', 'repair', 'amplifier')
FORMATIONS = {
    'gridshard_2027_08_09': (
        ('shield', 2, 0), ('pulse_cannon', 3, 0), ('repair', 1, 0), ('shield', 2, 2), ('armor', 3, 1),
    ),
    'gridshard_2027_09_13': (
        ('armor', 1, 1), ('missile_launcher', 3, 1), ('repair', 1, 0), ('shield', 2, 2), ('armor', 2, 0),
    ),
}


class EightDeploymentsBattle(BattleEngine):
    def __init__(self, *, battle_id, player_id, season_id):
        formation = FORMATIONS[season_id]
        super().__init__(BattleState(battle_id=battle_id, match_type=MATCH_TYPE, season_id=season_id,
                                     ranked_eligible=False, account_player_ids=(player_id,)))
        self.player_id = player_id
        self.used = 0
        for side in (player_id, DEFENSE):
            self.add_player(side)
        self.set_battle_pool(player_id, PLAYER_DECK)
        core = self.board.core_position
        for side in (player_id, DEFENSE):
            self.grant_module(side, 'starting-core', 'core')
            self.set_initial_active_module(side, 'starting-core', core.x, core.y)
        for index, (definition, x, y) in enumerate(formation):
            instance = f'defender-{index}'
            self.grant_module(DEFENSE, instance, definition)
            self.set_initial_active_module(DEFENSE, instance, x, y)
        self.start()

    def _cmd_deploy_module(self, player_id, payload):
        if player_id != self.player_id or self.used >= DEPLOYMENT_LIMIT:
            raise CommandRejected('Yerleştirme hakkı kalmadı.')
        super()._cmd_deploy_module(player_id, payload)
        self.used += 1

    def _cmd_use_core_power(self, player_id, payload):
        raise CommandRejected('Sekiz Hamle’de çekirdek gücü kapalı.')

    def step(self):
        super().step()
        if self.state.status == BattleStatus.RUNNING and self.state.elapsed_ms >= TIME_LIMIT_MS:
            self._finish_battle(DEFENSE, self.player_id, False, 'eight_deployments_timeout', at_tick_end=False)

    def _finish_battle(self, winner_player_id, loser_player_id, is_draw, reason, *, at_tick_end=True):
        if self.state.status == BattleStatus.FINISHED:
            return
        super()._finish_battle(winner_player_id, loser_player_id, is_draw, reason, at_tick_end=at_tick_end)
        self.state.result_summary[self.player_id][MATCH_TYPE] = self.view()

    def view(self):
        elapsed = self.state.finished_at_ms if self.state.finished_at_ms is not None else self.state.elapsed_ms
        return {'used': self.used, 'remaining': DEPLOYMENT_LIMIT - self.used, 'limit': DEPLOYMENT_LIMIT,
                'remaining_ms': max(0, TIME_LIMIT_MS - elapsed)}
