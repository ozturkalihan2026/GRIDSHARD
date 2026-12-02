"""Canonical target order. Damage/effects are owned by battle_actions_v2."""
from .models import BattleModule, PlayerBattleState
from .operations import module_is_operational,module_is_present

TARGET_CATEGORY_PRIORITY = {
    "savunma": 0,
    "sabotaj": 1,
    "destek": 2,
    "enerji": 3,
    "saldırı": 4,
}


def is_attack_module(module: BattleModule) -> bool:
    return (
        module_is_operational(module)
        and module.definition.category in {"saldırı", "sabotaj"}
        and module.definition.base_damage > 0
        and module.definition.cooldown_ms > 0
    )


def has_living_attack_module(player: PlayerBattleState) -> bool:
    return any(
        is_attack_module(module)
        for module in player.modules.values()
    )


def _target_priority(module: BattleModule) -> tuple[int, int, str]:
    definition = module.definition
    if definition.id == "core":
        return len(TARGET_CATEGORY_PRIORITY) + 1, 0, module.instance_id
    return (
        TARGET_CATEGORY_PRIORITY.get(definition.category, len(TARGET_CATEGORY_PRIORITY)),
        0 if definition.id == "barrier" else 1,
        module.instance_id,
    )


def selectable_targets(player: PlayerBattleState) -> list[BattleModule]:
    targets = sorted(
        (module for module in player.modules.values() if module_is_present(module)),
        key=_target_priority,
    )
    # Multi-target abilities cannot reach the core through a living module.
    return [target for target in targets if target.definition.id != "core"] if (
        targets and targets[0].definition.id != "core"
    ) else targets


def select_target(player: PlayerBattleState) -> BattleModule | None:
    return min(
        (module for module in player.modules.values() if module_is_present(module)),
        key=_target_priority,
        default=None,
    )
