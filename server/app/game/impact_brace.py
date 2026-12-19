"""Authoritative protection bond for the Season 10 Impact Brace."""

from .models import ModuleDefinition
from .operations import module_is_operational, module_is_present
from .pressure_current import mark_hp_loss_without_income


IDENTITY = 'impact_brace'
CYCLE_MS = 9_000
BOND_MS = 3_000
TRANSFER_PERCENT = 35
TRANSFER_LIMIT = 60
BASE_HP = 310
EXTENDED_BOND_MS = 3_300
REINFORCED_HP = 335

_NEXT_PULSE = 'impact_brace_next_pulse_ms'
_BOND = 'impact_brace_bond'
_PROTECTOR = 'impact_brace_protector_id'


def definition() -> ModuleDefinition:
    return ModuleDefinition(
        id=IDENTITY,
        name_tr='Darbe Payandası',
        category='savunma',
        combat_class='savunma',
        rarity='legendary',
        current_cost=4,
        max_hp=BASE_HP,
        cooldown_ms=CYCLE_MS,
        runtime_parameters={'brace_bond_ms': BOND_MS},
        strategic_role='En yaralı dostun doğrudan hasarının bir kısmını üstlenir.',
        description_tr='Her 9 saniyede bir dosta 3 saniyeliğine bağlanır. Uygun darbelerin %35’ini, toplam en fazla 60 CAN, üstlenir.',
        signature_mechanic='Koruma Bağı',
        telegraph_tr='Payanda ile korunan hücre arasında süreli mavi kablo görünür.',
        counterplay_tr='EMP bağı keser. Yoğun darbeler aktarım sınırını doldurur.',
    )


def _end_reason(source, target, bond, now):
    if not module_is_present(source):
        return 'source_lost'
    if target is None or not module_is_present(target):
        return 'target_lost'
    if not module_is_operational(source) or not module_is_operational(target):
        return 'emp'
    if source.hp <= 1:
        return 'source_hp_limit'
    if now >= bond['ends_at_ms']:
        return 'expired'
    return None


def _end_bond(engine, player, source, reason):
    bond = source.mechanic_state.pop(_BOND)
    target = player.modules.get(bond['target_module_id'])
    if target is not None and target.mechanic_state.get(_PROTECTOR) == source.instance_id:
        target.mechanic_state.pop(_PROTECTOR)
    engine._emit('impact_brace_bond_ended', {
        'player_id': player.player_id, 'source_module_id': source.instance_id,
        'target_module_id': bond['target_module_id'], 'reason': reason,
    })


def end_bond_on_loss(engine, side, module):
    if _BOND in module.mechanic_state:
        _end_bond(engine, engine.state.players[side], module, 'source_lost')
    elif protector_id := module.mechanic_state.get(_PROTECTOR):
        player = engine.state.players[side]
        protector = player.modules.get(protector_id)
        if protector is not None and _BOND in protector.mechanic_state:
            _end_bond(engine, player, protector, 'target_lost')
        else:
            module.mechanic_state.pop(_PROTECTOR)


def tick_bonds(engine, player):
    now = engine.state.elapsed_ms
    sources = sorted(
        (unit for unit in player.modules.values()
         if unit.definition.id == IDENTITY and module_is_present(unit)),
        key=lambda unit: unit.instance_id,
    )
    for source in sources:
        if bond := source.mechanic_state.get(_BOND):
            target = player.modules.get(bond['target_module_id'])
            if reason := _end_reason(source, target, bond, now):
                _end_bond(engine, player, source, reason)

    for source in sources:
        cycle_ms = source.definition.cooldown_ms
        due = source.mechanic_state.setdefault(_NEXT_PULSE, now + cycle_ms)
        if now < due:
            continue
        source.mechanic_state[_NEXT_PULSE] = due + ((now - due) // cycle_ms + 1) * cycle_ms
        if not module_is_operational(source) or source.hp <= 1:
            continue
        target = min(
            (unit for unit in player.modules.values()
             if unit.definition.id not in ('core', IDENTITY) and module_is_operational(unit)),
            key=lambda unit: (unit.hp / unit.definition.max_hp, unit.instance_id),
            default=None,
        )
        if target is None or _PROTECTOR in target.mechanic_state:
            continue
        duration_ms = round((source.definition.runtime_parameters or {}).get('brace_bond_ms', BOND_MS))
        bond = {
            'target_module_id': target.instance_id,
            'ends_at_ms': now + duration_ms,
            'duration_ms': duration_ms,
            'remaining_hp': TRANSFER_LIMIT,
        }
        source.mechanic_state[_BOND] = bond
        target.mechanic_state[_PROTECTOR] = source.instance_id
        engine._emit('impact_brace_bond_started', {
            'player_id': player.player_id, 'source_module_id': source.instance_id, **bond,
        })


def bond_view(player, source, now):
    bond = source.mechanic_state.get(_BOND)
    if bond and not _end_reason(source, player.modules.get(bond['target_module_id']), bond, now):
        return bond.copy()
    return None


def redirect_damage(engine, side, target, hp_loss, attacker_side, attacker_id):
    protector_id = target.mechanic_state.get(_PROTECTOR)
    if protector_id is None:
        return 0
    player = engine.state.players[side]
    source = player.modules.get(protector_id)
    bond = source.mechanic_state.get(_BOND) if source is not None else None
    if not bond or bond['target_module_id'] != target.instance_id:
        target.mechanic_state.pop(_PROTECTOR)
        return 0
    if reason := _end_reason(source, target, bond, engine.state.elapsed_ms):
        _end_bond(engine, player, source, reason)
        return 0

    redirected = min(hp_loss * TRANSFER_PERCENT // 100, bond['remaining_hp'], source.hp - 1)
    if redirected <= 0:
        return 0
    source.hp -= redirected
    bond['remaining_hp'] -= redirected
    # Record the real HP loss once, without treating it as another incoming attack.
    mark_hp_loss_without_income(source)
    engine._emit('module_damaged', {
        'player_id': side, 'module_id': protector_id, 'damage': redirected,
        'attempted_damage': redirected, 'hp': source.hp, 'source_player_id': attacker_side,
        'source_module_id': attacker_id, 'damage_kind': 'impact_brace_transfer',
    })
    attacker = engine.state.players[attacker_side].modules.get(attacker_id)
    if attacker is not None and attacker.definition.id == 'core':
        from .core_impact import record
        record(engine, attacker_side, 'direct_damage', redirected, side, protector_id)
    engine._emit('module_contribution', {
        'player_id': side, 'source_player_id': side, 'source_module_id': protector_id,
        'target_player_id': side, 'target_module_id': target.instance_id, 'category': 'savunma',
        'contribution_kind': 'damage_redirected', 'value': redirected, 'unit': 'hp',
    })
    engine._emit('impact_brace_damage_redirected', {
        'player_id': side, 'source_module_id': protector_id, 'target_module_id': target.instance_id,
        'damage': redirected, 'remaining_hp': bond['remaining_hp'],
    })
    if source.hp == 1 or bond['remaining_hp'] == 0:
        _end_bond(engine, player, source, 'source_hp_limit' if source.hp == 1 else 'transfer_limit')
    return redirected
