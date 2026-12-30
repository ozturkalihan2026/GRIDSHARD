"""The approved 24-card, Current-only game. Retired cards have no live definition."""
from ..module_roster import MODULE_SPECS
from .models import ModuleDefinition
from .core_stats import CORE_BASE_HP
from .recoil_cannon import IDENTITY as RECOIL_CANNON_ID, definition as recoil_cannon_definition
from .impact_guard import IDENTITY as IMPACT_GUARD_ID, definition as impact_guard_definition
from .recovery_beacon import IDENTITY as RECOVERY_BEACON_ID, definition as recovery_beacon_definition
from .threshold_shield import IDENTITY as THRESHOLD_SHIELD_ID, definition as threshold_shield_definition
from .lock_cannon import IDENTITY as LOCK_CANNON_ID, definition as lock_cannon_definition
from .impact_brace import IDENTITY as IMPACT_BRACE_ID, definition as impact_brace_definition
from .countershot_cannon import IDENTITY as COUNTERSHOT_ID, definition as countershot_definition

BASIC_MODULE_DEFINITIONS={'core':ModuleDefinition(id='core',name_tr='Çekirdek',category='çekirdek',
    combat_class='çekirdek',max_hp=CORE_BASE_HP,strategic_role='Devrenin merkezi',description_tr='Koruman gereken devre merkezi.')}
for key,m in MODULE_SPECS.items():
    if key == RECOIL_CANNON_ID:
        BASIC_MODULE_DEFINITIONS[key] = recoil_cannon_definition()
        continue
    if key == IMPACT_GUARD_ID:
        BASIC_MODULE_DEFINITIONS[key] = impact_guard_definition()
        continue
    if key == RECOVERY_BEACON_ID:
        BASIC_MODULE_DEFINITIONS[key] = recovery_beacon_definition()
        continue
    if key == THRESHOLD_SHIELD_ID:
        BASIC_MODULE_DEFINITIONS[key] = threshold_shield_definition()
        continue
    if key == LOCK_CANNON_ID:
        BASIC_MODULE_DEFINITIONS[key] = lock_cannon_definition()
        continue
    if key == IMPACT_BRACE_ID:
        BASIC_MODULE_DEFINITIONS[key] = impact_brace_definition()
        continue
    if key == COUNTERSHOT_ID:
        BASIC_MODULE_DEFINITIONS[key] = countershot_definition()
        continue
    BASIC_MODULE_DEFINITIONS[key]=ModuleDefinition(
        id=key,name_tr=m['name_tr'],category=m['legacy_target_category'],combat_class=m['category'],
        max_hp=m['max_hp'],rarity=m['rarity'],current_cost=m['current_cost'],
        strategic_role=m['one_job'],description_tr=m['one_job'],base_damage=m['base_damage'],
        cooldown_ms=m['cooldown_ms'],signature_mechanic=m['rarity_signature'],
        telegraph_tr=m['visible_feedback'],counterplay_tr=m['counterplay'],
        strong_against=('shield','reflector') if key=='emp' else (),
    )

PLAYER_SELECTABLE_MODULE_IDS=tuple(MODULE_SPECS)
CARD_COPY={key:(m['one_job'],m['one_job']) for key,m in MODULE_SPECS.items()}
SIGNATURE_MECHANICS={key:m['rarity_signature'] for key,m in MODULE_SPECS.items()}
COUNTERPLAY_TR={key:m['counterplay'] for key,m in MODULE_SPECS.items()}
CANON_MECHANICS={key:key for key in MODULE_SPECS}
def get_module_definition(definition_id):
    try:return BASIC_MODULE_DEFINITIONS[definition_id]
    except KeyError as exc:raise ValueError(f'Bilinmeyen modül tanımı: {definition_id}') from exc


def get_module_definitions_by_category(category):
    return tuple(d for d in BASIC_MODULE_DEFINITIONS.values() if d.combat_class==category)


def get_counter_summary(definition_id):
    d=get_module_definition(definition_id)
    return {'strong_against':d.strong_against,'weak_against':d.weak_against,'synergy_with':d.synergy_with}
