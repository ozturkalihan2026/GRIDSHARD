"""Visible values derived from the same parameter source as the main battle."""
from ..module_roster import MODULE_SPECS

LABELS={
 'windup_ms':('Hazırlık','Windup','seconds'),
 'lock_aim_ms':('Kilit nişanı','Lock aim','seconds'),
 'brace_bond_ms':('Koruma bağı','Protection bond','seconds'),
 'kept_reduction':('Savunmayı delme','Defense penetration','percent'),
 'every_hits':('Güçlü isabet','Charged hit','count'),
 'charged_damage':('Güçlü atış hasarı','Charged shot damage','damage'),
 'shots':('Serideki mermi','Shots in burst','count'),
 'spacing_ms':('Seri aralığı','Burst spacing','seconds'),
 'block_ratio':('Engellenen hasar','Damage blocked','percent'),
 'reduction':('Hasar azaltma','Damage reduction','percent'),
 'reflect_ratio':('Yansıtılan hasar','Damage reflected','percent'),
 'guard_ratio':('Dost koruması','Ally protection','percent'),
 'phase_ms':('Faz süresi','Phase duration','seconds'),
 'shield_hp':('CAN kalkanı','Shield HP','hp'),
 'core_shield_hp':('Çekirdek kalkanı','Core shield','hp'),
 'duration_ms':('Etki süresi','Effect duration','seconds'),
 'heal':('Onarım','Repair','hp'),
 'repair':('İkmal darbesi','Supply pulse','hp'),
 'threshold_shield_hp':('Eşik kalkanı','Threshold shield','hp'),
 'shot_bonus':('Atış güçlendirme','Shot bonus','percent'),
 'interval_penalty':('Yavaşlatma','Slow','percent'),
 'next_interval_reduction':('Bekleme kısaltma','Cooldown reduction','percent'),
 'recovery_ms':('Kesinti koruması','Control recovery','seconds'),
 'healing_received_multiplier':('Alınan onarım','Received repair','percent'),
 'followup_ratio':('Takip hasarı','Follow-up damage','percent'),
 'followup_delay_ms':('Takip gecikmesi','Follow-up delay','seconds'),
 'dot_per_tick_ratio':('İz / saniye','DOT per second','percent'),
 'dot_ticks':('İz darbesi','DOT ticks','count'),
 'dot_step_ms':('İz darbe aralığı','DOT interval','seconds'),
 'ember_tick_damage':('Yanma tik hasarı','Burn damage per tick','damage'),
 'ember_ticks':('Yanma tik sayısı','Burn ticks','count'),
 'ember_step_ms':('Yanma aralığı','Burn tick interval','seconds'),
 'echo_per_target_ratio':('Yankı / hedef sınırı','Echo per-target cap','percent'),
 'echo_total_ratio':('Toplam yankı havuzu','Total echo budget','percent'),
 'shield_strip_ratio':('Ek kalkan silme','Extra shield removal','percent'),
 'absorb_ratio':('İsabette emilim','Per-hit absorption','percent'),
 'heal_conversion_ratio':('Emilimden onarım','Absorption to repair','percent'),
 'ally_shield_total':('Toplam dost kalkanı','Total allied shield','hp'),
 'ally_shield_duration_ms':('Dost kalkanı süresi','Allied shield duration','seconds'),
 'healing_received_penalty':('Onarım baskısı','Repair penalty','percent'),
 'cleanse_control_guard_ms':('Arındırma koruması','Cleanse ward duration','seconds'),
 'cleanse_control_duration_reduction':('Kontrol süresi','Control duration','percent'),
}


def cycle_label(definition):
    if definition.cooldown_ms<=0:return ('','')
    return ('ATIŞ','FIRING') if definition.category=='saldırı' else ('DOLUM','RECHARGE')


def module_specials(definition,stats):
    spec=MODULE_SPECS.get(definition.id)
    if not spec:return []
    result=[]
    for key,value in stats.get('parameters',spec['parameters']).items():
        if key=='secondary_ratios':
            result.extend({'key':f'secondary_{i+1}','label_tr':f'Ek hedef {i+1}','label_en':f'Extra target {i+1}',
                           'value':round(ratio*100,2),'unit':'percent'} for i,ratio in enumerate(value))
            continue
        if key not in LABELS:continue
        tr,en,unit=LABELS[key]
        if key=='kept_reduction':value=1-value
        if key=='healing_received_multiplier':value-=1
        if unit=='percent':value=round(value*100,2)
        elif unit=='seconds':value=value/1000
        elif key=='repair':
            from .recovery_beacon import REPAIR_LIMIT
            value=min(REPAIR_LIMIT,round(value,2))
        elif key=='threshold_shield_hp':
            from .threshold_shield import SHIELD_LIMIT
            value=min(SHIELD_LIMIT,int(value))
        elif unit in {'hp','damage'}:value=round(value*stats['effect_multiplier'],2)
        result.append({'key':key,'label_tr':tr,'label_en':en,'value':value,'unit':unit})
    if definition.id == 'lock_cannon':
        from .lock_cannon import CHARGE_MS, LOCK_DAMAGE

        result.extend((
            dict(key='lock_charge_ms', label_tr='Kilit dolumu', label_en='Lock charge', value=CHARGE_MS / 1000, unit='seconds'),
            dict(key='lock_damage', label_tr='Kilit Atışı hasarı', label_en='Lock Shot damage', value=LOCK_DAMAGE, unit='damage'),
        ))
    if definition.id == 'impact_brace':
        from .impact_brace import TRANSFER_LIMIT, TRANSFER_PERCENT

        result.extend((
            dict(key='brace_transfer_percent', label_tr='Hasar aktarımı', label_en='Damage transfer', value=TRANSFER_PERCENT, unit='percent'),
            dict(key='brace_transfer_limit', label_tr='Bağ başına tavan', label_en='Limit per bond', value=TRANSFER_LIMIT, unit='hp'),
        ))
    if definition.id == 'countershot_cannon':
        from .countershot_cannon import READY_MS, RECOVERY_MS

        result.extend((
            dict(key='countershot_ready_ms', label_tr='Hazır kalma', label_en='Ready window',
                 value=stats['parameters'].get('countershot_ready_ms', READY_MS) / 1000, unit='seconds'),
            dict(key='countershot_recovery_ms', label_tr='Bekleme', label_en='Recovery',
                 value=RECOVERY_MS / 1000, unit='seconds'),
        ))
    return result
