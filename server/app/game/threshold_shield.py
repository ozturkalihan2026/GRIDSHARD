"""A defensive module with a single shield charge at half HP."""
from .models import ModuleDefinition
from .operations import module_is_operational


IDENTITY = 'threshold_shield'
SHIELD_HP = 54
SHIELD_LIMIT = 62
SHIELD_DURATION_MS = 4_000


def definition():
    return ModuleDefinition(
        id=IDENTITY, name_tr='Eşik Siperi', category='savunma', combat_class='savunma',
        current_cost=3, rarity='rare', max_hp=270,
        strategic_role='İlk CAN eşiği geçişinde kendini korur',
        description_tr='Düşman hasarı CAN’ı ilk kez yarıya indirdiğinde, hayattaysa dört saniyelik bir CAN kalkanı açar.',
        signature_mechanic='Eşik kalkanı', telegraph_tr='Sarı plakalar kapanır ve kısa bir kalkan halkası belirir.',
        counterplay_tr='Eşiği geçiren vuruşu EMP ile birleştir veya tek vuruşta kalan CAN’ı tüket.',
        runtime_parameters={'threshold_shield_hp': SHIELD_HP, 'duration_ms': SHIELD_DURATION_MS},
    )


def after_enemy_damage(engine, side, module, applied):
    if (not 0 < 2 * module.hp <= module.definition.max_hp < 2 * (module.hp + applied)
            or module.mechanic_state.get('threshold_shield_used') or not module_is_operational(module)):
        return
    from .battle_actions_v2 import params, shield

    module.mechanic_state['threshold_shield_used'] = True
    amount = min(SHIELD_LIMIT, params(module).get('threshold_shield_hp', SHIELD_HP))
    shield(engine, side, module, module, amount, duration=SHIELD_DURATION_MS, kind='threshold')
