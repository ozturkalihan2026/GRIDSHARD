"""Kor Fırlatıcı candidate. The S3 release manifest owns catalog admission."""
from .models import ModuleDefinition

IDENTITY = 'ember_launcher'
BURN = 'ember_burn'
PARAMETERS = {'ember_tick_damage': 6, 'ember_ticks': 3, 'ember_step_ms': 1000}


def definition():
    return ModuleDefinition(id=IDENTITY, name_tr='Kor Fırlatıcı', category='saldırı', combat_class='saldırı',
        current_cost=4, rarity='rare', max_hp=135, base_damage=16, cooldown_ms=3600,
        runtime_parameters=dict(PARAMETERS), strategic_role='Doğrudan atış ve kısa yanma',
        description_tr='CAN’a isabet eden atış, üç saniyelik yanma bırakır. Yeni isabet süreyi yeniler.',
        signature_mechanic='Kor yanması', telegraph_tr='Kehribar kor izi ve kalan yanma tikleri.',
        counterplay_tr='Arındırıcı yanmayı siler. Kalkan ve Faz ilk CAN isabetini önleyebilir, Onarım kaybı telafi eder.')
