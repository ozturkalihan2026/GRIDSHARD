"""Talents for the active roster: improve the existing job, never add a quota.

The former rarity thresholds and dual-currency costs are imported unchanged.
Parameters returned here are shared by collection previews and live combat.
"""
from copy import deepcopy
from .talents import TALENT_LEVELS, talent_cost
from .impact_brace import EXTENDED_BOND_MS, IDENTITY as IMPACT_BRACE, REINFORCED_HP as BRACE_REINFORCED_HP
from ..module_roster import MODULE_SPECS
import json
from pathlib import Path
V7=json.loads((Path(__file__).resolve().parents[2]/'data/module_talents_v7.json').read_text(encoding='utf8'))

CHOICES=('power','resilience')
# A future admitted Recoil Cannon owns its nonlinear recoil tradeoff in one
# source. Listing the adapter does not register that candidate in the roster.
EXTERNAL_TALENT_MODULE_IDS=frozenset({'recoil_cannon'})


def option(tr,en,description,en_description,**changes):
    return {'name_tr':tr,'name_en':en,'description_tr':description,'description_en':en_description,'changes':changes}


PRIMARY={
 'shield':('block_ratio','Blok gücü','Block strength'), 'armor':('reduction','Zırh etkisi','Armor effect'),
 'barrier':('healing_received_multiplier','Alınan onarım','Received repair'),
 'reflector':('reflect_ratio','Yansıma','Reflection'), 'guardian_dome':('guard_ratio','Dost koruması','Ally guard'),
 'phase_armor':('phase_ms','Faz süresi','Phase duration'), 'buffer_shield':('shield_hp','Kalkan CAN','Shield HP'),
 'last_bastion':('core_shield_hp','Çekirdek kalkanı','Core shield'), 'repair':('heal','Onarım','Repair'),
 'impact_guard':('impact_guard_ratio','Darbe koruması','Impact protection'),
 'recovery_beacon':('repair','İkmal onarımı','Supply repair'),
 'threshold_shield':('threshold_shield_hp','Eşik kalkanı','Threshold shield'),
 'impact_brace':('brace_bond_ms','Bağ süresi','Bond duration'),
 'amplifier':('shot_bonus','Atış bonusu','Shot bonus'), 'emp':('duration_ms','Kesinti süresi','Interruption duration'),
 'virus':('interval_penalty','Yavaşlatma','Slow'), 'speed_relay':('next_interval_reduction','Hız yükü','Haste charge'),
}

# Keep import/API/paid-choice IDs stable while the authoritative definitions
# move to V7. These are runtime data, never imported from the design documents.
SPECIALIZATIONS={key:tuple(deepcopy(value['specializations'])) for key,value in V7['modules'].items()}
if 'ember_launcher' in MODULE_SPECS:
    SPECIALIZATIONS['ember_launcher'] = (
        option('Yoğun Kor', 'Dense Embers', 'Yanma tik hasarı 8 olur ve atış aralığı %10 uzar.',
               'Burn ticks deal 8 damage and the firing interval increases by 10%.',
               set={'ember_tick_damage':8}, multiply={'period_ms':1.10}),
        option('Seramik Gövde', 'Ceramic Housing', 'Azami CAN %18 artar.', 'Maximum HP increases by 18%.',
               multiply={'hp':1.18}),
    )
if 'impact_guard' in MODULE_SPECS:
    SPECIALIZATIONS['impact_guard'] = (
        option('Seramik Kilit', 'Ceramic Lock', 'Yüklü koruma %65 engeller. Azami CAN %8 azalır.',
               'Charged protection blocks 65%. Maximum HP is reduced by 8%.',
               set={'impact_guard_ratio':.65}, multiply={'hp':.92}),
        option('Takviyeli İskelet', 'Reinforced Chassis', 'Azami CAN %12 artar.',
               'Maximum HP increases by 12%.', multiply={'hp':1.12}),
    )


if 'recovery_beacon' in MODULE_SPECS:
    SPECIALIZATIONS['recovery_beacon'] = (
        option('Yoğun Işık', 'Focused Light', 'Darbe 48 CAN’a çıkar. Azami CAN %8 azalır.',
               'Pulse repairs up to 48 HP. Maximum HP is reduced by 8%.', set={'repair':48}, multiply={'hp':.92}),
        option('Koruyucu Kafes', 'Protective Cage', 'Azami CAN %12 artar.',
               'Maximum HP increases by 12%.', multiply={'hp':1.12}),
    )


if 'threshold_shield' in MODULE_SPECS:
    SPECIALIZATIONS['threshold_shield'] = (
        option('Yoğun Plaka', 'Dense Plate', 'Kalkan 62 CAN olur. Azami CAN %8 azalır.',
               'The shield gains 62 HP. Maximum HP is reduced by 8%.',
               set={'threshold_shield_hp': 62}, multiply={'hp': .92}),
        option('Bölmeli İskelet', 'Segmented Chassis', 'Azami CAN %12 artar.',
               'Maximum HP increases by 12%.', multiply={'hp': 1.12}),
    )


if 'lock_cannon' in MODULE_SPECS:
    from .lock_cannon import QUICK_AIM_MS, REINFORCED_HP

    SPECIALIZATIONS['lock_cannon'] = (
        option('Hızlı Nişan', 'Quick Aim', 'Kilit Atışı 1,1 saniyede nişan alır.',
               'Lock Shot aims in 1.1 seconds.', set={'lock_aim_ms': QUICK_AIM_MS}),
        option('Takviyeli Gövde', 'Reinforced Frame', 'Taban azami CAN 167 olur.',
               'Base maximum HP becomes 167.', set={'hp': REINFORCED_HP}),
    )


if 'countershot_cannon' in MODULE_SPECS:
    SPECIALIZATIONS['countershot_cannon'] = (
        option('Geniş Pencere', 'Extended Charge', 'Hazır karşı atış 4,5 saniye saklanır.',
               'A ready countershot lasts 4.5 seconds.', set={'countershot_ready_ms': 4500}),
        option('Perçinli Gövde', 'Riveted Chassis', 'Taban azami CAN 205 olur.',
               'Base maximum HP becomes 205.', set={'hp': 205}),
    )


SPECIALIZATIONS[IMPACT_BRACE] = (
    option('Uzun Bağ', 'Extended Bond', 'Koruma bağı 3,3 saniye sürer.',
           'Protection Bond lasts 3.3 seconds.', set={'brace_bond_ms': EXTENDED_BOND_MS}),
    option('Takviyeli Gövde', 'Reinforced Frame', 'Taban azami CAN 335 olur.',
           'Base maximum HP becomes 335.', set={'hp': BRACE_REINFORCED_HP}),
)


def primary_copy(module_id,percent):
    spec=MODULE_SPECS[module_id]
    if spec['category']=='saldırı':tr,en='Hasar','Damage'
    elif module_id=='cleanser':
        return option(f'Dolum −%{percent}',f'Recharge −{percent}%',f'Arındırma aralığını %{percent} kısaltır.',f'Reduces cleanse interval by {percent}%.')
    else:_,tr,en=PRIMARY[module_id]
    return option(f'{tr} +%{percent}',f'{en} +{percent}%',f'{tr} değerini %{percent} artırır.',f'Increases {en.lower()} by {percent}%.')


def tree(module_id):
    if module_id in EXTERNAL_TALENT_MODULE_IDS and module_id in MODULE_SPECS:
        from .recoil_cannon import tree as recoil_tree
        return recoil_tree()
    spec=MODULE_SPECS[module_id];rarity=spec['rarity']
    hp=lambda n:option(f'CAN +%{n}',f'HP +{n}%',f'Azami CAN’ı %{n} artırır.',f'Increases maximum HP by {n}%.')
    tuning=option('Dolum −%4','Recharge −4%','Atış veya eylem çevrimini %4 kısaltır.','Reduces firing or action interval by 4%.') if spec['cooldown_ms'] else primary_copy(module_id,4)
    pairs=((primary_copy(module_id,3),hp(5)),SPECIALIZATIONS[module_id],(tuning,hp(5)),(primary_copy(module_id,6),hp(8)))
    kinds=('basic','signature','tuning','mastery')
    return tuple({'tier':str(i),'level':level,'kind':kinds[i],**talent_cost(rarity,i),
                  'choices':[{'id':choice,**{k:v for k,v in deepcopy(item).items() if k!='changes'}} for choice,item in zip(CHOICES,pairs[i])]}
                 for i,level in enumerate(TALENT_LEVELS[rarity]))


def effective_stats(module_id,stats,selections):
    if module_id not in MODULE_SPECS:return stats
    if module_id in EXTERNAL_TALENT_MODULE_IDS:
        from .recoil_cannon import stats as recoil_stats
        result={**stats,**recoil_stats(int(stats['level'])-1,selections)}
        result['parameters']={'recoil_hp':result.pop('recoil_hp')}
        return result
    result=dict(stats);parameters=deepcopy(MODULE_SPECS[module_id]['parameters']);picks=dict(selections or {})
    def power(percent):
        factor=1+percent/100
        if MODULE_SPECS[module_id]['category']=='saldırı':
            result['base_damage']*=factor
            if 'charged_damage' in parameters:parameters['charged_damage']*=factor
        elif module_id=='cleanser':result['cooldown_ms']*=1-percent/100
        else:
            key=PRIMARY[module_id][0];parameters[key]=parameters.get(key,1.0)*factor
    if picks.get('1') in CHOICES:
        changes=SPECIALIZATIONS[module_id][CHOICES.index(picks['1'])]['changes']
        aliases={'damage':'base_damage','hp':'max_hp','period_ms':'cooldown_ms'}
        for key,value in changes.get('set',{}).items():
            if key in aliases:result[aliases[key]]=value*(result['effect_multiplier'] if key in {'damage','hp'} else 1)
            else:parameters[key]=deepcopy(value)
        for key,value in changes.get('multiply',{}).items():
            if key in aliases:result[aliases[key]]*=value
            else:parameters[key]=parameters.get(key,1)*value
    for tier,percent in (('0',3),('3',6)):
        if picks.get(tier)=='power':power(percent)
    if picks.get('0')=='resilience':result['max_hp']*=1.05
    if picks.get('3')=='resilience':result['max_hp']*=1.08
    if picks.get('2')=='power':
        if result['cooldown_ms']:result['cooldown_ms']*=.96
        else:power(4)
    if picks.get('2')=='resilience':result['max_hp']*=1.05
    if module_id=='last_bastion':
        factor=1
        for tier,percent in (('0',3),('2',4),('3',6)):
            if picks.get(tier)=='power':factor*=1+percent/100
        parameters['ally_shield_total']*=factor
    cap_fields={'reduction':'ordinary_armor_reduction','block_ratio':'periodic_block_ratio','guard_ratio':'dome_guard_ratio',
        'reflect_ratio':'reflection_ratio','phase_ms':'phase_duration_ms','interval_penalty':'virus_interval_penalty',
        'healing_received_penalty':'virus_heal_penalty','shot_bonus':'amplifier_bonus','next_interval_reduction':'speed_reduction'}
    for field,cap in cap_fields.items():
        if field in parameters:parameters[field]=min(parameters[field],V7['caps'][cap])
    if module_id=='emp':parameters['duration_ms']=min(parameters['duration_ms'],V7['caps']['emp_duration_ms'])
    if module_id=='phase_armor':parameters['phase_ms']=min(parameters['phase_ms'],result['cooldown_ms']*V7['caps']['phase_max_duty_ratio'])
    result['max_hp']=round(result['max_hp']);result['base_damage']=round(result['base_damage'],2)
    result['cooldown_ms']=max(0,round(result['cooldown_ms']))
    result['parameters']=parameters
    return result


if set(SPECIALIZATIONS)!=(set(MODULE_SPECS)-EXTERNAL_TALENT_MODULE_IDS) | {IMPACT_BRACE}:
    raise ValueError('Her aktif modülün iki uzmanlığı tanımlanmalı.')
