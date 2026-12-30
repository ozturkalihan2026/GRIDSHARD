"""Season 12 loan battles with isolated decks and server-owned objectives."""
from . import countershot_cannon
from .engine import BattleEngine, CommandRejected, TICK_MS
from .models import BattlePool, BattleState, BattleStatus
from .result import core_hp


SEASON_ID = 'gridshard_2027_12_27'
TRIAL = 'countershot_trial'
RELAY = 'deck_relay'
DEFENSE = 'season12-defense'
RELAY_LIMIT_MS = 55_000
MINIMUM_CORE_PERCENT = 50
TRIAL_DECK = (countershot_cannon.IDENTITY, 'laser', 'pulse_cannon', 'shield', 'repair', 'amplifier')
RELAY_DECKS = {
    'raid': ('laser', 'pulse_cannon', 'arc_cannon', 'shield_breaker', 'amplifier', 'armor'),
    'cover': ('barrier', 'shield', 'repair', 'armor', 'pulse_cannon', 'missile_launcher'),
    'balanced': ('laser', 'pulse_cannon', 'shield', 'armor', 'repair', 'amplifier'),
}


class Season12Battle(BattleEngine):
    def __init__(self, *, battle_id, player_id, season_id, match_type, deck, formation):
        if season_id != SEASON_ID:
            raise ValueError('Bilinmeyen Sezon 12 etkinlik dönemi.')
        super().__init__(BattleState(battle_id=battle_id, match_type=match_type, season_id=season_id,
                                     ranked_eligible=False, account_player_ids=(player_id,)))
        self.player_id = player_id
        for side in (player_id, DEFENSE):
            self.add_player(side)
            self.place_initial(side, 'starting-core', 'core', self.board.core_position.x, self.board.core_position.y)
        self.state.players[player_id].battle_pool = BattlePool(deck)
        for index, (card, x, y) in enumerate(formation):
            self.place_initial(DEFENSE, f'defender-{index}', card, x, y)
        self.start()

    def place_initial(self, side, key, card, x, y):
        self.grant_module(side, key, card)
        self.set_initial_active_module(side, key, x, y)

    def _cmd_use_core_power(self, player_id, payload):
        raise CommandRejected('Bu etkinlikte çekirdek gücü kapalı.')

    def _finish_battle(self, winner_player_id, loser_player_id, is_draw, reason, *, at_tick_end=True):
        if self.state.status == BattleStatus.FINISHED:
            return
        super()._finish_battle(winner_player_id, loser_player_id, is_draw, reason, at_tick_end=at_tick_end)
        self.state.result_summary[self.player_id][self.state.match_type] = self.view()


class CountershotTrial(Season12Battle):
    def __init__(self, *, battle_id, player_id, season_id):
        self.countershots = 0
        super().__init__(battle_id=battle_id, player_id=player_id, season_id=season_id,
                         match_type=TRIAL, deck=TRIAL_DECK,
                         formation=(('laser', 1, 0), ('laser', 2, 0), ('pulse_cannon', 3, 0)))

    def _module_definition(self, definition_id):
        if definition_id == countershot_cannon.IDENTITY:
            return countershot_cannon.definition()
        return super()._module_definition(definition_id)

    def _emit(self, event_type, data):
        super()._emit(event_type, data)
        if (event_type == 'attack_performed' and data.get('signature') == countershot_cannon.SIGNATURE
                and data['attacker_player_id'] == self.player_id):
            self.countershots += 1

    def view(self):
        return {'countershots': self.countershots}


class DeckRelayBattle(Season12Battle):
    def __init__(self, *, battle_id, player_id, season_id, deck_id, stage, first_won=None, first_battle_id=None):
        self.deck_id = deck_id
        self.stage = stage
        self.first_won = first_won
        self.first_battle_id = first_battle_id
        formation = (('armor', 2, 0),) if stage == 1 else (
            ('laser', 1, 0), ('pulse_cannon', 2, 0), ('missile_launcher', 3, 0))
        super().__init__(battle_id=battle_id, player_id=player_id, season_id=season_id,
                         match_type=RELAY, deck=RELAY_DECKS[deck_id], formation=formation)

    def apply_damage(self, player_id, instance_id, amount, **kwargs):
        # The defense objective always runs for the full interval.
        if self.stage == 2 and player_id == DEFENSE and instance_id == 'starting-core':
            return 0
        return super().apply_damage(player_id, instance_id, amount, **kwargs)

    def _evaluate_battle_end(self):
        super()._evaluate_battle_end()
        if self.state.status != BattleStatus.RUNNING:
            return
        elapsed = self.state.elapsed_ms + TICK_MS
        if self.stage == 2 and elapsed in (18_000, 36_000):
            self.deploy_scripted_module(DEFENSE, 'pulse_cannon')
        if elapsed >= RELAY_LIMIT_MS:
            player = self.state.players[self.player_id]
            maximum = player.modules['starting-core'].definition.max_hp
            won = self.stage == 2 and core_hp(player) * 100 >= maximum * MINIMUM_CORE_PERCENT
            winner, loser = (self.player_id, DEFENSE) if won else (DEFENSE, self.player_id)
            self._finish_battle(winner, loser, False, 'deck_relay_time')

    def view(self):
        elapsed = self.state.finished_at_ms if self.state.finished_at_ms is not None else self.state.elapsed_ms
        return {'deck_id': self.deck_id, 'stage': self.stage, 'first_won': self.first_won, 'first_battle_id': self.first_battle_id,
                'remaining_ms': max(0, RELAY_LIMIT_MS - elapsed),
                'won': self.state.winner_player_id == self.player_id if self.state.status == BattleStatus.FINISHED else None}
