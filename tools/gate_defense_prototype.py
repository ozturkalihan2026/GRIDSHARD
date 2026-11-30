"""Local rules prototype for Kapı Savunması, using the canonical battle engine."""

from collections import deque
from dataclasses import replace

from app.game.battle_pool import BATTLE_POOL_SIZE
from app.game.catalog import get_module_definition
from app.game.engine import BattleEngine
from app.game.economy import CircuitCreditConfig
from app.game.models import BattleState, BattleStatus, ModuleStatus, Position


PLAYER = 'player'
DEFENSE = 'local-ai-gate-defense'
# The enemy half uses its center socket as a lane tile. The fifteenth cell is the gate.
LANE = tuple(Position(x, y) for x, y in (
    (4, 2), (3, 2), (2, 2), (1, 2), (0, 2),
    (0, 1), (1, 1), (2, 1), (3, 1), (4, 1),
    (4, 0), (3, 0), (2, 0), (1, 0), (0, 0),
))
BREACH_DAMAGE = 75
BREACH_LIMIT = 3
DEFENSE_STARTING_HP = 64
MOVE_INTERVAL_MS = 1_000
CURRENT_INTERVAL_MS = 1_000
KILLS_PER_LEVEL = 5
BOOSTS = ('charge_core', 'extra_current', 'weaken_line')
MAX_MERGE_LEVEL = 15
MERGE_COSTS = {level: 3 + (level - 1) // 5 for level in range(1, MAX_MERGE_LEVEL)}
ATTACK_STAT_GAIN_PER_LEVEL = 0.60


def merge_level(module) -> int:
    return module.mechanic_state.get('gate_merge_level', 1)


class GateDefensePrototype(BattleEngine):
    def __init__(self, deck: tuple[str, ...], *, owned: set[str],
                 battle_id: str = 'gate-defense-prototype', player_id: str = PLAYER):
        selected = set(deck)
        if (len(deck) != BATTLE_POOL_SIZE or len(selected) != BATTLE_POOL_SIZE or not selected <= owned
                or any(get_module_definition(card).combat_class != 'saldırı' for card in deck)):
            raise ValueError('Kilitleri açık altı farklı saldırı modülü gerekli.')

        super().__init__(BattleState(
            battle_id=battle_id, match_type='gate_defense_prototype',
            ranked_eligible=False,
        ), circuit_credit_config=CircuitCreditConfig(current_regen_interval_ms=CURRENT_INTERVAL_MS))
        self.player = self.add_player(player_id)
        self.defense = self.add_player(DEFENSE)
        self.set_battle_pool(player_id, deck)
        self.core = self.grant_module(player_id, 'core-1', 'core')
        center = self.board.core_position
        self.set_initial_active_module(player_id, self.core.instance_id, center.x, center.y)
        # Keep the engine's second core in reserve so it cannot be targeted.
        self.grant_module(DEFENSE, 'reserve-core', 'core')
        self.kills = 0
        self.breaches = 0
        self.level = 1
        self.boost_levels: deque[int] = deque()
        self.defenders_spawned = 0
        self.next_wave_at_ms = MOVE_INTERVAL_MS
        self.replacement_cell: Position | None = None
        self.start()
        self._spawn()

    @property
    def boost_level(self) -> int | None:
        return self.boost_levels[0] if self.boost_levels else None

    @property
    def offers(self) -> tuple[str, ...]:
        if self.boost_level is None:
            return ()
        offset = (self.boost_level - 2) % len(BOOSTS)
        return (BOOSTS[offset], BOOSTS[(offset + 1) % len(BOOSTS)])

    @property
    def deployment_level(self) -> int:
        return min(MAX_MERGE_LEVEL - 1, max(1, self.level - 1))

    def _set_defense_level(self, module):
        maximum = DEFENSE_STARTING_HP + 12 * (self.level - 1)
        module.hp = max(1, round(maximum * module.hp / module.definition.max_hp))
        module.definition = replace(module.definition, max_hp=maximum)
        module.mechanic_state['gate_merge_level'] = self.level

    def _spawn(self):
        self.defenders_spawned += 1
        target = self.grant_module(DEFENSE, f'defense-{self.defenders_spawned:08d}', 'armor')
        self._set_defense_level(target)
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
                self.boost_levels.clear()
                self._finish_battle(DEFENSE, player_id, False, 'gate_breach_limit')
                return
        self._spawn()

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
            self.boost_levels.extend(range(self.level + 1, level + 1))
            self.level = level
            for target in defenders:
                self._set_defense_level(target)

        if state.elapsed_ms >= self.next_wave_at_ms:
            self.next_wave_at_ms += MOVE_INTERVAL_MS
            self._advance_wave(defenders)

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
        self.boost_levels.popleft()

    def remove_module(self, instance_id: str):
        module = self.player.modules.get(instance_id)
        if (self.offers or self.state.status != BattleStatus.RUNNING or module is None
                or module.status != ModuleStatus.ACTIVE or module.definition.id == 'core'
                or module.position is None):
            raise ValueError('Bu modül şu anda sökülemez.')
        self.replacement_cell = module.position
        del self.player.modules[instance_id]
        self._emit('gate_module_removed', self._module_event_data(self.player.player_id, module))

    def merge_modules(self, first_id: str, second_id: str, *, expected_level: int):
        first = self.player.modules.get(first_id)
        second = self.player.modules.get(second_id)
        if (self.offers or self.state.status != BattleStatus.RUNNING or first_id == second_id
                or any(unit is None or unit.status != ModuleStatus.ACTIVE or unit.hp <= 0
                       or unit.position is None or unit.definition.combat_class != 'saldırı'
                       for unit in (first, second))):
            raise ValueError('Birleştirmek için kendi devrenden iki aktif saldırı modülü seç.')
        level = merge_level(first)
        if first.definition.id != second.definition.id or level != merge_level(second):
            raise ValueError('İki modülün türü ve seviyesi aynı olmalı.')
        if type(expected_level) is not int or expected_level != level:
            raise ValueError('Birleştirme önizlemesi güncel değil.')
        if level not in MERGE_COSTS:
            raise ValueError('Bu modül birleştirme seviye sınırında.')

        player_id = self.player.player_id
        self._spend_circuit_credits(player_id, MERGE_COSTS[level], reason='gate_merge')
        hp_ratio = (first.hp + second.hp) / (first.definition.max_hp + second.definition.max_hp)
        self._set_attack_level(first, level + 1, hp_ratio)
        for key, ready_at in second.cooldowns_ready_at_ms.items():
            first.cooldowns_ready_at_ms[key] = max(first.cooldowns_ready_at_ms.get(key, 0), ready_at)
        del self.player.modules[second_id]
        self._emit('gate_modules_merged', {**self._module_event_data(player_id, first),
                                          'consumed_module_id': second_id, 'level': level + 1})
        return first

    def _set_attack_level(self, module, level: int, hp_ratio: float = 1):
        base = get_module_definition(module.definition.id)
        factor = 1 + ATTACK_STAT_GAIN_PER_LEVEL * (level - 1)
        maximum = round(base.max_hp * factor)
        module.definition = replace(module.definition, max_hp=maximum, base_damage=round(base.base_damage * factor, 2),
                                    effect_multiplier=factor)
        module.hp = max(1, round(maximum * hp_ratio))
        module.mechanic_state['gate_merge_level'] = level

    def grant_module(self, player_id, instance_id, definition_id):
        module = super().grant_module(player_id, instance_id, definition_id)
        if player_id == self.player.player_id and definition_id != 'core' and self.deployment_level > 1:
            self._set_attack_level(module, self.deployment_level)
        return module

    def _deployment_candidates(self, player_id, module):
        candidates = super()._deployment_candidates(player_id, module)
        if player_id == self.player.player_id and self.replacement_cell in candidates:
            return [self.replacement_cell]
        return candidates

    def _cmd_deploy_module(self, player_id, payload):
        super()._cmd_deploy_module(player_id, payload)
        if player_id == self.player.player_id:
            self.replacement_cell = None

    def view(self) -> dict:
        return {
            'kills': self.kills,
            'breaches': self.breaches,
            'breach_limit': BREACH_LIMIT,
            'level': self.level,
            'next_threshold': self.level * KILLS_PER_LEVEL,
            'offers': list(self.offers),
            'boost_level': self.boost_level,
            'deployment_level': self.deployment_level,
            'merge_costs': MERGE_COSTS.copy(),
            'route': [[cell.x, cell.y] for cell in LANE],
            'replacement_cell': ([self.replacement_cell.x, self.replacement_cell.y]
                                 if self.replacement_cell is not None else None),
        }
