"""Kapı Savunması rules on the canonical battle engine."""

from dataclasses import replace
from random import Random

from .battle_pool import BATTLE_POOL_SIZE
from .board import automatic_deployment_position
from .catalog import get_module_definition
from .engine import BattleEngine
from .economy import CircuitCreditConfig
from .models import BattleState, BattleStatus, ModuleStatus, Position


PLAYER = 'player'
DEFENSE = 'local-ai-gate-defense'
MATCH_TYPE = 'gate_defense'
# The enemy half uses its center socket as a lane tile. The fifteenth cell is the gate.
LANE = tuple(Position(x, y) for x, y in (
    (4, 2), (3, 2), (2, 2), (1, 2), (0, 2),
    (0, 1), (1, 1), (2, 1), (3, 1), (4, 1),
    (4, 0), (3, 0), (2, 0), (1, 0), (0, 0),
))
BREACH_DAMAGE = 75
BREACH_LIMIT = 3
DEFENSE_STARTING_HP = 64
WAVE_INTERVAL_MS = 2_000
CURRENT_INTERVAL_MS = 1_000
KILLS_PER_LEVEL = 5
BOOST_INTERVAL_MS = 20_000
BOOSTS = ('charge_core', 'extra_current', 'weaken_line')
MAX_MERGE_LEVEL = 15
ATTACK_STAT_GAIN_PER_LEVEL = 0.60


def merge_level(module) -> int:
    return module.mechanic_state.get('gate_merge_level', 1)


class GateDefenseBattle(BattleEngine):
    def __init__(self, available_module_ids: tuple[str, ...], *,
                 battle_id: str = 'gate-defense', player_id: str = PLAYER, season_id: str = '',
                 daily_day: str | None = None, moment=None):
        available = [get_module_definition(module_id) for module_id in dict.fromkeys(available_module_ids)]
        attacks = [module.id for module in available if module.combat_class == 'saldırı']
        self.defense_pool = tuple(module.id for module in available if module.combat_class == 'savunma')
        if len(attacks) < BATTLE_POOL_SIZE or not self.defense_pool:
            raise ValueError('Altı farklı saldırı modülü ve en az bir savunma modülü gerekli.')
        self.daily_day = daily_day
        self.rng = Random(f'gate-defense-daily:{daily_day}' if daily_day else battle_id)

        super().__init__(BattleState(
            battle_id=battle_id, match_type=MATCH_TYPE, season_id=season_id, account_player_ids=(player_id,),
            ranked_eligible=False,
        ), circuit_credit_config=CircuitCreditConfig(current_regen_interval_ms=CURRENT_INTERVAL_MS))
        self.player = self.add_player(player_id)
        self.defense = self.add_player(DEFENSE)
        self.set_battle_pool(player_id, tuple(self.rng.sample(attacks, BATTLE_POOL_SIZE)), moment=moment)
        self.core = self.grant_module(player_id, 'core-1', 'core')
        center = self.board.core_position
        self.set_initial_active_module(player_id, self.core.instance_id, center.x, center.y)
        # Keep the engine's second core in reserve so it cannot be targeted.
        self.grant_module(DEFENSE, 'reserve-core', 'core')
        self.kills = 0
        self.breaches = 0
        self.level = 1
        self.boost_level: int | None = None
        self.next_boost_at_ms = BOOST_INTERVAL_MS
        self.defenders_spawned = 0
        self.next_wave_at_ms = WAVE_INTERVAL_MS
        self.replacement_cell: Position | None = None
        self.start()
        self._spawn()

    @property
    def offers(self) -> tuple[str, ...]:
        if self.boost_level is None:
            return ()
        offset = (self.boost_level - 1) % len(BOOSTS)
        return (BOOSTS[offset], BOOSTS[(offset + 1) % len(BOOSTS)])

    def _set_defense_level(self, module, level):
        maximum = DEFENSE_STARTING_HP + 12 * (level - 1)
        module.hp = max(1, round(maximum * module.hp / module.definition.max_hp))
        module.definition = replace(module.definition, max_hp=maximum)
        module.mechanic_state['gate_merge_level'] = level

    def _spawn(self):
        self.defenders_spawned += 1
        target = self.grant_module(DEFENSE, f'defense-{self.defenders_spawned:08d}', self.rng.choice(self.defense_pool))
        self._set_defense_level(target, self.level)
        target.status = ModuleStatus.ACTIVE
        target.position = LANE[0]

    def _advance_wave(self, defenders):
        for target in defenders:
            next_cell = LANE[LANE.index(target.position) + 1]
            if next_cell != LANE[-1]:
                target.position = next_cell
                continue

            self.breaches += 1
            player_id = self.player.player_id
            self.apply_damage(player_id, self.core.instance_id, BREACH_DAMAGE,
                              source_player_id=DEFENSE, source_module_id=target.instance_id)
            del self.defense.modules[target.instance_id]
            if self.breaches == BREACH_LIMIT:
                self.boost_level = None
                self._finish_battle(DEFENSE, player_id, False, 'gate_breach_limit', at_tick_end=False)
                return

    def step(self):
        state = self.state
        if self.offers or state.status != BattleStatus.RUNNING:
            return

        super().step()
        if state.status != BattleStatus.RUNNING:
            return

        defenders = []
        for target in list(self.defense.modules.values()):
            if target.status == ModuleStatus.DESTROYED:
                self.kills += 1
                del self.defense.modules[target.instance_id]
            elif target.status == ModuleStatus.ACTIVE:
                defenders.append(target)

        level = 1 + self.kills // KILLS_PER_LEVEL
        if level > self.level:
            self.level = level
            for target in defenders:
                self._set_defense_level(target, level)

        if state.elapsed_ms >= self.next_wave_at_ms:
            self.next_wave_at_ms += WAVE_INTERVAL_MS
            self._advance_wave(defenders)
            if state.status == BattleStatus.RUNNING:
                self._spawn()

        if state.status == BattleStatus.RUNNING and state.elapsed_ms >= self.next_boost_at_ms:
            self.boost_level = self.next_boost_at_ms // BOOST_INTERVAL_MS
            self.next_boost_at_ms += BOOST_INTERVAL_MS

    def _finish_battle(self, winner_player_id, loser_player_id, is_draw, reason, *, at_tick_end=True):
        if self.state.status == BattleStatus.FINISHED:
            return
        self.boost_level = None
        super()._finish_battle(winner_player_id, loser_player_id, is_draw, reason, at_tick_end=at_tick_end)
        self.state.result_summary[self.player.player_id]['gate_defense'] = {
            'kills': self.kills, 'breaches': self.breaches, 'level': self.level, 'elapsed_ms': self.state.finished_at_ms,
        }

    def choose_boost(self, boost: str):
        if boost not in self.offers:
            raise ValueError('Bu güçlendirme şu anda seçilemez.')
        if boost == 'charge_core':
            self.player.core_power_charge = 100
        elif boost == 'extra_current':
            space = self.circuit_credit_config.maximum_current - self.player.circuit_credits
            amount = min(2, space)
            self.player.circuit_credits += amount
            self.player.total_circuit_credits_earned += amount
        else:
            for target in self.defense.modules.values():
                if target.status == ModuleStatus.ACTIVE and target.hp > 1:
                    self.apply_damage(DEFENSE, target.instance_id, min(target.hp - 1, round(target.definition.max_hp * 0.20)))
        self.boost_level = None

    def remove_module(self, instance_id: str):
        module = self.player.modules.get(instance_id)
        if (self.offers or self.state.status != BattleStatus.RUNNING or module is None
                or module.status != ModuleStatus.ACTIVE or module.definition.id == 'core'
                or module.position is None):
            raise ValueError('Bu modül şu anda sökülemez.')
        self.replacement_cell = module.position
        del self.player.modules[instance_id]
        self._emit('gate_module_removed', self._module_event_data(self.player.player_id, module))

    def _active_attack(self, instance_id: str):
        unit = self.player.modules.get(instance_id)
        if (self.offers or self.state.status != BattleStatus.RUNNING or unit is None
                or unit.status != ModuleStatus.ACTIVE or unit.hp <= 0
                or unit.position is None or unit.definition.combat_class != 'saldırı'):
            raise ValueError('Birleştirmek için kendi devrenden aktif bir saldırı modülü seç.')
        return unit

    def merge_modules(self, first_id: str, second_id: str, *, expected_level: int):
        target = self._active_attack(first_id)
        source = self._active_attack(second_id)
        if target is source or target.definition.id != source.definition.id or merge_level(target) != merge_level(source):
            raise ValueError('İki modülün türü ve seviyesi aynı olmalı.')
        return self._upgrade_attack(target, expected_level, source=source)

    def merge_from_shelf(self, target_id: str, definition_id: str, *, expected_level: int):
        target = self._active_attack(target_id)
        if (not self.player.battle_pool.contains(definition_id)
                or target.definition.id != definition_id or merge_level(target) != 1):
            raise ValueError('Raftaki kart ile modülün türü ve seviyesi aynı olmalı.')
        return self._upgrade_attack(target, expected_level)

    def _upgrade_attack(self, target, expected_level: int, *, source=None):
        level = merge_level(target)
        if type(expected_level) is not int or expected_level != level:
            raise ValueError('Birleştirme seviyesi güncel değil.')
        if level >= MAX_MERGE_LEVEL:
            raise ValueError('Bu modül birleştirme seviye sınırında.')

        player_id = self.player.player_id
        self._spend_circuit_credits(player_id, target.definition.current_cost, reason='gate_merge')
        if source is None:
            hp_ratio = target.hp / target.definition.max_hp
            event_extra = {}
        else:
            hp_ratio = (target.hp + source.hp) / (target.definition.max_hp + source.definition.max_hp)
            for key, ready_at in source.cooldowns_ready_at_ms.items():
                target.cooldowns_ready_at_ms[key] = max(target.cooldowns_ready_at_ms.get(key, 0), ready_at)
            del self.player.modules[source.instance_id]
            event_extra = {'consumed_module_id': source.instance_id}
        self._set_attack_level(target, level + 1, hp_ratio)
        self._emit('gate_modules_merged', {**self._module_event_data(player_id, target),
                                          **event_extra, 'level': level + 1})
        return target

    def _set_attack_level(self, module, level: int, hp_ratio: float = 1):
        base = get_module_definition(module.definition.id)
        factor = 1 + ATTACK_STAT_GAIN_PER_LEVEL * (level - 1)
        maximum = round(base.max_hp * factor)
        module.definition = replace(module.definition, max_hp=maximum, base_damage=round(base.base_damage * factor, 2),
                                    effect_multiplier=factor)
        module.hp = max(1, round(maximum * hp_ratio))
        module.mechanic_state['gate_merge_level'] = level

    def _deployment_candidates(self, player_id, module):
        candidates = super()._deployment_candidates(player_id, module)
        if player_id == self.player.player_id and self.replacement_cell in candidates:
            return [self.replacement_cell]
        return candidates

    def _deployment_position(self, player_id, module, candidates):
        if not self.daily_day:
            return super()._deployment_position(player_id, module, candidates)
        return automatic_deployment_position(
            battle_id=f'gate-defense-daily:{self.daily_day}', player_id=PLAYER,
            definition_id=module.definition.id, instance_id=module.instance_id.removeprefix(f'{player_id}-'),
            tick=0, candidates=candidates,
        )

    def _cmd_deploy_module(self, player_id, payload):
        super()._cmd_deploy_module(player_id, payload)
        if player_id == self.player.player_id:
            self.replacement_cell = None

    def view(self) -> dict:
        return {
            'daily_day': self.daily_day,
            'kills': self.kills,
            'breaches': self.breaches,
            'breach_limit': BREACH_LIMIT,
            'level': self.level,
            'next_threshold': self.level * KILLS_PER_LEVEL,
            'offers': list(self.offers),
            'boost_level': self.boost_level,
            'max_merge_level': MAX_MERGE_LEVEL,
            'route': [[cell.x, cell.y] for cell in LANE],
            'replacement_cell': ([self.replacement_cell.x, self.replacement_cell.y]
                                 if self.replacement_cell is not None else None),
        }
