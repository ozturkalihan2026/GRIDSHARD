"""Seven finite Daily Circuit Challenges resolved by the existing battle motor."""
from dataclasses import dataclass
from datetime import date, timedelta

from .game.battle_actions_v2 import shield
from .game.catalog import get_module_definition
from .game.economy import CircuitCreditConfig
from .game.engine import BattleEngine
from .game.module_effects_v7 import delayed
from .game.models import BattleCommand, BattleState, BattleStatus

PILOT_DAY = date(2027, 1, 25)
PROBLEM_ID = 'shield-window'
RULE_REVISION = 1
PLACEMENT_SEED = 'shield-window-v1'
TIME_LIMIT_MS = 12_000
TARGET_ID = 'opponent-shield'
SHIELD_WINDOW_STRENGTH = 24
SHIELD_WINDOW_EFFECT = 'v2_shield_guard'
PLAYER_DECK = ('shield_breaker', 'laser', 'shield', 'armor', 'repair', 'amplifier')
FIRST_REWARD = {'circuit_credits': 20, 'flux_shards': 2}


@dataclass(frozen=True)
class Problem:
    id: str
    title_tr: str
    title_en: str
    objective_tr: str
    objective_en: str
    deck: tuple

    @property
    def seed(self):
        return f'{self.id}-v1'


PROBLEMS = (
    Problem(PROBLEM_ID, 'Kalkan Açığı', 'Shield Window', 'Geçici kalkanı yar ve aynı atışta CAN hasarı ver.',
            'Strip the temporary shield and deal HP damage in the same shot.', PLAYER_DECK),
    Problem('repair-window', 'Onarım Zamanı', 'Repair Window', 'Darbe alan dost Zırha 6 CAN onarım ulaştır.',
            'Restore at least 6 HP to the allied Armor after the strike.',
            ('armor', 'repair', 'laser', 'shield', 'cleanser', 'amplifier')),
    Problem('cleanse-window', 'Plazma İzini Sil', 'Clear the Plasma Mark', 'Dost Lazerin üzerindeki Plazma İzini ilk tikten önce arındır.',
            'Cleanse the Plasma Mark from the allied Laser before its first damage tick.',
            ('laser', 'shield', 'repair', 'cleanser', 'emp', 'amplifier')),
    Problem('current-window', 'Akımı Bekle', 'Wait for Current', 'Pasif yenilenmeyle 3 Akıma ulaştığında Lazer yerleştir ve hasar ver.',
            'Wait for passive regeneration to reach 3 Current, then deploy Laser and deal damage.',
            ('laser', 'pulse_cannon', 'repair', 'armor', 'shield', 'amplifier')),
    Problem('target-priority', 'Atışı Üstlen', 'Draw the Shot', 'Dost Lazer yerine rakip atışını Bariyere yönlendir.',
            'Redirect enemy fire from the allied Laser to Barrier.',
            ('laser', 'barrier', 'armor', 'shield', 'repair', 'amplifier')),
    Problem('chain-window', 'İki Hedef, Tek Atış', 'Two Targets, One Shot', 'Bir Ark Topu atışıyla iki rakip modüle hasar ver.',
            'Damage two enemy modules with one Arc Cannon shot.',
            ('arc_cannon', 'laser', 'shield', 'armor', 'repair', 'amplifier')),
    Problem('combined-counter', 'Fazı Kes', 'Break the Phase', 'Faz Zırhına EMP uygula ve kesinti sırasında dost Lazerle vur.',
            'Disable Phase Armor with EMP and hit it with the allied Laser during the interruption.',
            ('laser', 'pulse_cannon', 'emp', 'shield', 'repair', 'amplifier')),
)
WEEK = {PILOT_DAY + timedelta(days=index): problem for index, problem in enumerate(PROBLEMS)}
BY_ID = {problem.id: problem for problem in PROBLEMS}


def shield_window_scene():
    return {'shield_hp': SHIELD_WINDOW_STRENGTH, 'target_hp': get_module_definition('shield').max_hp}


def _place(engine, side, name, definition, x=2, y=0):
    unit = engine.grant_module(side, name, definition)
    engine.set_initial_active_module(side, name, x, y)
    return unit


def play(problem, opening_card, *, deploy_at_ms=0):
    """Resolve one opening on a fixed level-one board using authoritative ticks."""
    config = CircuitCreditConfig(starting_credits=1 if problem.id == 'current-window' else 7)
    engine = BattleEngine(BattleState(battle_id=problem.seed, match_type='daily_challenge', ranked_eligible=False),
                          circuit_credit_config=config)
    core_position = engine.board.core_position
    for side in ('player', 'opponent'):
        engine.add_player(side)
        core = engine.grant_module(side, f'{side}-core', 'core')
        engine.set_initial_active_module(side, core.instance_id, core_position.x, core_position.y)
    engine.set_battle_pool('player', problem.deck)
    shield_target = None
    if problem.id == PROBLEM_ID:
        shield_target = _place(engine, 'opponent', TARGET_ID, 'shield')
        shield(engine, 'opponent', shield_target, shield_target, amount=SHIELD_WINDOW_STRENGTH, duration=TIME_LIMIT_MS)
    elif problem.id == 'repair-window':
        _place(engine, 'player', 'wounded-armor', 'armor')
    elif problem.id == 'cleanse-window':
        laser = _place(engine, 'player', 'ally-laser', 'laser')
        source = _place(engine, 'opponent', 'plasma-source', 'plasma_mortar')
        delayed(engine, 'opponent', source, 'player', laser, 'plasma_dot', 24, 3, 1800)
    elif problem.id == 'target-priority':
        _place(engine, 'player', 'ally-laser', 'laser')
        _place(engine, 'opponent', 'enemy-laser', 'laser')
    elif problem.id == 'chain-window':
        _place(engine, 'opponent', 'chain-one', 'armor')
        _place(engine, 'opponent', 'chain-two', 'armor', x=3)
    elif problem.id == 'combined-counter':
        _place(engine, 'player', 'ally-laser', 'laser')
        _place(engine, 'opponent', 'phase-target', 'phase_armor')
    engine.start()

    before = len(engine.state.events)
    repaired = 0
    emp_until = 0
    while engine.state.status == BattleStatus.RUNNING and engine.state.elapsed_ms < TIME_LIMIT_MS:
        if problem.id == 'repair-window' and engine.state.elapsed_ms == 2000:
            engine.apply_damage('player', 'wounded-armor', 35)
        if opening_card and engine.state.elapsed_ms == deploy_at_ms:
            engine.enqueue_command(BattleCommand('player', 'deploy_module', {'definition_id': opening_card}))
        if shield_target is not None:
            shield_before = shield_target.persistent_effects[SHIELD_WINDOW_EFFECT].data['shield_hp']
        engine.step()
        events = engine.state.events[before:]
        before += len(events)
        stripped_by = {}
        arc_targets = set()
        for event in events:
            data = event.data
            if (problem.id == PROBLEM_ID and event.type == 'module_contribution'
                    and data['player_id'] == 'player' and data['target_module_id'] == TARGET_ID):
                if data['contribution_kind'] == 'shield_removed' and data['value'] > 0:
                    stripped_by[data['source_module_id']] = int(data['value'])
            if problem.id == 'repair-window' and event.type == 'module_repaired' and data['module_id'] == 'wounded-armor':
                repaired += data['repair']
                if repaired >= 6 and event.at_ms <= 5000:
                    return {'solved': True, 'at_ms': event.at_ms, 'repaired_hp': repaired}
            if (problem.id == 'cleanse-window' and event.type == 'module_debuff_removed'
                    and data['target_module_id'] == 'ally-laser' and data['effect_id'] == 'plasma_dot' and event.at_ms < 1800):
                return {'solved': True, 'at_ms': event.at_ms}
            if (problem.id == 'combined-counter' and event.type == 'sabotage_applied'
                    and data['attacker_player_id'] == 'player' and data['target_module_id'] == 'phase-target'
                    and data['effect_id'] == 'emp_disabled'):
                emp_until = event.at_ms + data['duration_ms']
            if event.type != 'attack_performed':
                continue
            source = engine.state.players[data['attacker_player_id']].modules[data['attacker_module_id']]
            if (shield_target is not None and data['attacker_player_id'] == 'player'
                    and source.definition.id == opening_card and data['target_module_id'] == TARGET_ID):
                effect = shield_target.persistent_effects.get(SHIELD_WINDOW_EFFECT)
                shield_after = effect.data['shield_hp'] if effect is not None else 0
                stripped = stripped_by.get(source.instance_id, 0)
                return {'solved': shield_before > 0 and shield_after == 0 and data['damage'] > 0,
                        'at_ms': event.at_ms, 'hp_damage': data['damage'],
                        'shot': {'shield_before': shield_before, 'shield_after': shield_after,
                                 'hp_before': shield_target.hp + data['damage'], 'hp_after': shield_target.hp,
                                 'shield_stripped': stripped,
                                 'shield_absorbed': max(0, shield_before - shield_after - stripped),
                                 'damage_blocked': data['reduced_damage']}}
            if data['damage'] <= 0:
                continue
            if problem.id == 'current-window' and source.definition.id == 'laser' and event.at_ms >= 2 * config.current_regen_interval_ms:
                return {'solved': True, 'at_ms': event.at_ms}
            if problem.id == 'target-priority' and source.instance_id == 'enemy-laser':
                target = engine.state.players['player'].modules[data['target_module_id']]
                if target.definition.id == 'barrier':
                    return {'solved': True, 'at_ms': event.at_ms}
            if problem.id == 'chain-window' and source.definition.id == 'arc_cannon':
                arc_targets.add(data['target_module_id'])
                if len(arc_targets) == 2:
                    return {'solved': True, 'at_ms': event.at_ms, 'targets': len(arc_targets)}
            if (problem.id == 'combined-counter' and source.instance_id == 'ally-laser'
                    and data['target_module_id'] == 'phase-target' and event.at_ms < emp_until):
                return {'solved': True, 'at_ms': event.at_ms}
    return {'solved': False}


def play_shield_window(opening_card, *, deploy_at_ms=0):
    return play(PROBLEMS[0], opening_card, deploy_at_ms=deploy_at_ms)
