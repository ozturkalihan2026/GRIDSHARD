"""Darbe Muhafızı charges on discrete hostile HP hits."""

from .models import ModuleDefinition

IDENTITY = 'impact_guard'
CHARGE = 'impact_guard_charge'
HITS_TO_CHARGE = 4
BLOCK_RATIO = 0.55
BLOCK_LIMIT = 44


def definition():
    return ModuleDefinition(id=IDENTITY, name_tr='Darbe Muhafızı', category='savunma', combat_class='savunma',
        current_cost=3, rarity='rare', max_hp=350, strategic_role='Darbelerden tek kullanımlık koruma',
        description_tr='CAN azaltan dört düşman isabeti korumayı kurar. Sonraki uygun vuruşun %55’ini, en fazla 44 CAN, engeller.',
        signature_mechanic='Darbe yükü', telegraph_tr='Dört dilimli yük halkası ve koruma parlaması.',
        counterplay_tr='Seyrek ağır vuruşlar korumayı geç doldurur. Delici vuruşlar yükü tetiklemez; EMP korumayı askıya alır.',
        runtime_parameters={'impact_guard_ratio': BLOCK_RATIO})


def charge(module):
    return module.mechanic_state.get(CHARGE, 0)


def consume_protection(module, damage):
    if charge(module) < HITS_TO_CHARGE:
        return 0
    ratio = module.definition.runtime_parameters.get('impact_guard_ratio', BLOCK_RATIO)
    blocked = min(BLOCK_LIMIT, damage * round(ratio * 10_000) // 10_000)
    if blocked:
        module.mechanic_state[CHARGE] = 0
    return blocked


def record_hit(module):
    previous = charge(module)
    if previous < HITS_TO_CHARGE:
        module.mechanic_state[CHARGE] = previous + 1
    return previous < HITS_TO_CHARGE == charge(module)
