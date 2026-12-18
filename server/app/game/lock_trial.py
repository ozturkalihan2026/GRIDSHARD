"""Season 9's fixed-deck introduction to a successful Lock Cannon hit."""
from . import lock_cannon
from .engine import BattleEngine, CommandRejected
from .models import BattlePool, BattleState, BattleStatus


MATCH_TYPE = 'lock_trial'
SEASON_ID = 'gridshard_2027_09_13'
PLAYER_DECK = (lock_cannon.IDENTITY, 'laser', 'pulse_cannon', 'shield', 'repair', 'amplifier')
DEFENSE = 'lock-trial-defense'
FORMATION = (('armor', 2, 0), ('pulse_cannon', 3, 1))


class LockTrialBattle(BattleEngine):
    def __init__(self, *, battle_id, player_id, season_id):
        if season_id != SEASON_ID:
            raise ValueError('Bilinmeyen Kilit Denemesi dönemi.')
        super().__init__(BattleState(battle_id=battle_id, match_type=MATCH_TYPE, season_id=season_id,
                                     ranked_eligible=False, account_player_ids=(player_id,)))
        self.player_id = player_id
        self.lock_hit = False
        for side in (player_id, DEFENSE):
            self.add_player(side)
            self.grant_module(side, 'starting-core', 'core')
            core = self.board.core_position
            self.set_initial_active_module(side, 'starting-core', core.x, core.y)
        # The private event deck grants a loan. It cannot modify the account roster.
        self.state.players[player_id].battle_pool = BattlePool(PLAYER_DECK)
        for index, (definition_id, x, y) in enumerate(FORMATION):
            instance = f'defender-{index}'
            self.grant_module(DEFENSE, instance, definition_id)
            self.set_initial_active_module(DEFENSE, instance, x, y)
        self.start()

    def _module_definition(self, definition_id):
        if definition_id == lock_cannon.IDENTITY:
            return lock_cannon.definition()
        return super()._module_definition(definition_id)

    def _cmd_use_core_power(self, player_id, payload):
        raise CommandRejected('Kilit Denemesi’nde çekirdek gücü kapalı.')

    def _emit(self, event_type, data):
        super()._emit(event_type, data)
        if (event_type == 'attack_performed' and data.get('signature') == lock_cannon.SIGNATURE
                and data['attacker_player_id'] == self.player_id and data['damage'] > 0):
            self.lock_hit = True

    def _finish_battle(self, winner_player_id, loser_player_id, is_draw, reason, *, at_tick_end=True):
        if self.state.status == BattleStatus.FINISHED:
            return
        super()._finish_battle(winner_player_id, loser_player_id, is_draw, reason, at_tick_end=at_tick_end)
        self.state.result_summary[self.player_id][MATCH_TYPE] = self.view()

    def view(self):
        return {'lock_hit': self.lock_hit}
