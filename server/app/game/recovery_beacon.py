"""A spent ally becomes one capped repair pulse for its circuit."""
from .models import ModuleDefinition
from .operations import module_is_operational, module_is_present

IDENTITY = "recovery_beacon"
REPAIR = 44
REPAIR_LIMIT = 48
COOLDOWN_MS = 4_000


def definition():
    return ModuleDefinition(id=IDENTITY, name_tr="Toparlanma Feneri", category="destek", combat_class="taktik",
        current_cost=4, rarity="rare", max_hp=240, cooldown_ms=COOLDOWN_MS,
        description_tr="Düşman bir dost modülü yıktığında en ağır yaralı dost modüle en fazla 48 CAN onarımı verir.",
        strategic_role="Dost kaybından sonra devreyi onarır",
        signature_mechanic="İkmal darbesi", telegraph_tr="Yıkıldığı hücreden yaralı modüle tek yeşil darbe.",
        counterplay_tr="Dost kaybı olmadığında işlemez. Feneri işlevsiz bırak veya kalan modüllere odaklan.",
        runtime_parameters={"repair": REPAIR})


def after_loss(engine, side, destroyed, position, source_side):
    if source_side not in engine.state.players or source_side == side or destroyed.definition.id in {"core", IDENTITY}:
        return
    player = engine.state.players[side]
    now = engine.state.elapsed_ms
    if now < player.recovery_beacon_ready_at_ms:
        return
    living = tuple(module for module in player.modules.values() if module_is_present(module))
    beacon = min((module for module in living if module.definition.id == IDENTITY and module_is_operational(module)),
                 default=None, key=lambda module: module.instance_id)
    target = min((module for module in living if module.definition.id != "core" and module.hp < module.definition.max_hp),
                 default=None, key=lambda module: (module.hp / module.definition.max_hp, module.instance_id))
    if beacon is None or target is None:
        return
    from .battle_actions_v2 import emit_effect, heal, params
    amount = min(REPAIR_LIMIT, params(beacon).get("repair", REPAIR))
    actual = heal(engine, side, beacon, target, amount, budget_cap=amount)
    if actual > 0:
        player.recovery_beacon_ready_at_ms = now + beacon.definition.cooldown_ms
        emit_effect(engine, side, beacon, (side, target), "repair", actual)
        engine._emit("recovery_beacon_pulse", {
            "player_id": side, "source_module_id": beacon.instance_id, "target_module_id": target.instance_id,
            "x": position.x if position else None, "y": position.y if position else None, "repair": actual,
        })
