"""Combat rules for the Countershot Cannon."""
from .models import ModuleDefinition
from .operations import module_is_operational


IDENTITY = 'countershot_cannon'
SIGNATURE = 'countershot'
WINDOW_MS = 4_000
READY_MS = 4_000
RECOVERY_MS = 7_000
HITS_REQUIRED = 3
STATE_KEY = 'countershot_charge'


def definition():
    return ModuleDefinition(
        id=IDENTITY, name_tr='Karşı Atış Topu', category='saldırı', combat_class='saldırı',
        rarity='legendary', current_cost=4, max_hp=190, base_damage=29, cooldown_ms=2_400,
        runtime_parameters={'countershot_ready_ms': READY_MS},
        strategic_role='Rakibin hızlı isabetlerinden yük toplar.',
        description_tr='4 saniyede CAN azaltan 3 doğrudan isabet alırsa bir sonraki normal atışı iki kat vurur.',
        signature_mechanic='Karşı Atış',
        telegraph_tr='Hücrenin kenarındaki üç ışık dolunca piston açılır.',
        counterplay_tr='EMP hazırlığı keser. Seyrek ağır isabetler yükün dolmasını zorlaştırır.',
    )


def status(unit, now):
    charge = unit.mechanic_state.get(STATE_KEY)
    if charge is None or charge['until_ms'] <= now:
        return None
    if charge['phase'] != 'recovery' and not module_is_operational(unit):
        return None
    return charge


def clear_expired(unit, now):
    if not status(unit, now):
        unit.mechanic_state.pop(STATE_KEY, None)


def record_hit(unit, now):
    if not module_is_operational(unit):
        return
    charge = status(unit, now)
    if charge and charge['phase'] != 'charging':
        return
    hits = charge['hits'] + 1 if charge else 1
    until = charge['until_ms'] if charge else now + WINDOW_MS
    phase = 'charging'
    if hits == HITS_REQUIRED:
        phase = 'ready'
        until = now + unit.definition.runtime_parameters.get('countershot_ready_ms', READY_MS)
    charge = {'phase': phase, 'hits': hits, 'until_ms': until}
    unit.mechanic_state[STATE_KEY] = charge
    return charge


def is_ready(unit, now):
    return (status(unit, now) or {}).get('phase') == 'ready'


def consume(unit, now):
    unit.mechanic_state[STATE_KEY] = {'phase': 'recovery', 'hits': 0, 'until_ms': now + RECOVERY_MS}
