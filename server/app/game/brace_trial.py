"""Season 10 loan battle that teaches a real Protection Bond transfer."""
from . import impact_brace
from .engine import BattleEngine, CommandRejected
from .models import BattlePool, BattleState, BattleStatus


MATCH_TYPE = 'brace_trial'
SEASON_ID = 'gridshard_2027_10_18'
PLAYER_DECK = (impact_brace.IDENTITY, 'laser', 'pulse_cannon', 'repair', 'shield', 'amplifier')
DEFENSE = 'brace-trial-defense'


class BraceTrialBattle(BattleEngine):
    def __init__(self, *, battle_id, player_id, season_id):
        if season_id != SEASON_ID:
            raise ValueError('Bilinmeyen Payanda Denemesi dönemi.')
        super().__init__(BattleState(battle_id=battle_id, match_type=MATCH_TYPE, season_id=season_id,
                                     ranked_eligible=False, account_player_ids=(player_id,)))
        self.player_id = player_id
        self.redirected_hp = 0
        core = self.board.core_position
        for side in (player_id, DEFENSE):
            self.add_player(side)
            self.grant_module(side, 'starting-core', 'core')
            self.set_initial_active_module(side, 'starting-core', core.x, core.y)
        self.grant_module(player_id, 'trial-barrier', 'barrier')
        self.set_initial_active_module(player_id, 'trial-barrier', 2, 0)
        self.state.players[player_id].battle_pool = BattlePool(PLAYER_DECK)
        for index, card_id in enumerate(('laser', 'pulse_cannon')):
            module_id = f'defender-{index}'
            self.grant_module(DEFENSE, module_id, card_id)
            self.set_initial_active_module(DEFENSE, module_id, index + 2, 0)
        self.start()

    def _module_definition(self, definition_id):
        if definition_id == impact_brace.IDENTITY:
            return impact_brace.definition()
        return super()._module_definition(definition_id)

    def _cmd_use_core_power(self, player_id, payload):
        raise CommandRejected('Payanda Denemesi’nde çekirdek gücü kapalı.')

    def _emit(self, event_type, data):
        super()._emit(event_type, data)
        if event_type == 'impact_brace_damage_redirected' and data['player_id'] == self.player_id:
            self.redirected_hp += data['damage']

    def _finish_battle(self, winner_player_id, loser_player_id, is_draw, reason, *, at_tick_end=True):
        if self.state.status == BattleStatus.FINISHED:
            return
        super()._finish_battle(winner_player_id, loser_player_id, is_draw, reason, at_tick_end=at_tick_end)
        self.state.result_summary[self.player_id][MATCH_TYPE] = self.view()

    def view(self):
        return {'redirected_hp': self.redirected_hp}
