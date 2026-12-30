"""Public catalog: exactly the three player-facing classes and no energy/heat."""
from .catalog import BASIC_MODULE_DEFINITIONS
from .module_sheet import module_specials
from ..module_roster import MODULE_SPECS
from ..season_module_releases import module_available
from .recoil_cannon_copy import DESCRIPTION_EN, ROLE_EN, catalog_copy as recoil_catalog_copy

CATEGORY_ORDER=('saldırı','savunma','taktik')
CATEGORY_LABELS={'saldırı':'Saldırı','savunma':'Savunma','taktik':'Taktik','çekirdek':'Çekirdek'}
CATEGORY_LABELS_EN={'saldırı':'Attack','savunma':'Defense','taktik':'Tactics','çekirdek':'Core'}
MODULE_COPY_EN={
 'laser':('Steady fire','Fires steadily at its target.'),
 'pulse_cannon':('Heavy pulse','Shows its preparation and fires one heavy shot.'),
 'railgun':('Armor penetration','Fires a shot that bypasses part of armor reduction.'),
 'missile_launcher':('Locked missile','Locks on visibly before firing a heavy missile.'),
 'drone_bay':('Distributed drones','Sends small drone attacks to two targets.'),
 'arc_cannon':('Chained arc','Jumps electricity to the next priority target.'),
 'plasma_mortar':('Plasma spread','After a long windup, spreads plasma to three targets.'),
 'quantum_repeater':('Fourth hit','Every fourth hit on the same target is stronger.'),
 'burst_cannon':('Triple burst','Fires three small rounds at the same target.'),
 'shield_breaker':('Block penetration','Fires a shot that bypasses periodic single-hit blocks.'),
 'shield':('Personal block','Blocks part of one incoming hit and recharges.'),
 'armor':('Personal armor','Continuously reduces its own incoming damage.'),
 'barrier':('Priority tank','Uses the established target priority to draw enemy fire.'),
 'reflector':('Return hit','Returns part of one incoming hit to its attacker.'),
 'guardian_dome':('Ally guard','Blocks part of one hit aimed at another ally.'),
 'phase_armor':('Phase window','Periodically becomes untouchable for a short time.'),
 'buffer_shield':('Temporary shield','Gives temporary shield HP to the ally under fire.'),
 'last_bastion':('Core safeguard','When destroyed, tops up the core shield.'),
 'repair':('Regeneration','Repairs a wounded ally over 3 seconds; regeneration does not stack on one target.'),
 'amplifier':('Shot charge','Charges one allied weapon for a stronger next shot.'),
 'emp':('Short interruption','Briefly pauses one enemy using its established target preference.'),
 'virus':('Slowing virus','Briefly lengthens one enemy module action interval.'),
 'cleanser':('Cleanse','Removes one negative effect from one ally.'),
 'speed_relay':('Reload charge','Shortens the cooldown after one allied weapon next shot.'),
 'recoil_cannon':(ROLE_EN,DESCRIPTION_EN),
 'ember_launcher':('Direct fire and short burn','An HP hit applies a three-second burn. The next hit refreshes it.'),
 'impact_guard':('Hit-charged protection','Four hostile HP hits arm a guard that blocks 55% of the next eligible hit, up to 44 HP.'),
 'recovery_beacon':('Loss-triggered repair','When an enemy destroys an ally module, restores HP to one wounded allied module. Caps at 48 HP per pulse.'),
 'threshold_shield':('Half-HP shield','After surviving a hostile hit that first takes it to half HP, gains a personal shield for four seconds.'),
 'lock_cannon':('Charged precision shot','When charged, aims for 1.2 seconds before firing one Lock Shot for 76 raw damage.'),
 'countershot_cannon':('Builds charge from incoming hits','Take three direct hits that deal HP damage in four seconds to double the next shot.'),
 'impact_brace':('Protects a wounded ally','Every 9 seconds, bonds with an ally for 3 seconds and takes 35% of eligible damage, up to 60 HP per bond.'),
}


def build_module_catalog_view(*, include_scheduled=False):
    modules=[]
    for key,m in MODULE_SPECS.items():
        if not include_scheduled and not module_available(key):
            continue
        d=BASIC_MODULE_DEFINITIONS[key];en=MODULE_COPY_EN[key]
        modules.append({'id':key,'name_tr':d.name_tr,'category':d.combat_class,
            'category_label':CATEGORY_LABELS[d.combat_class],'category_label_en':CATEGORY_LABELS_EN[d.combat_class],
            'max_hp':d.max_hp,'current_cost':d.current_cost,'base_damage':d.base_damage,'cooldown_ms':d.cooldown_ms,
            'strategic_role':d.strategic_role,'strategic_role_en':en[0],'description_tr':d.description_tr,'description_en':en[1],
            'strong_against':[],'weak_against':[],'synergy_with':[],
            'effect_lines':[m['one_job'],m['candidate_effect']], 'effect_lines_en':[en[1]],
            'rarity':d.rarity,'signature_mechanic':d.signature_mechanic,'telegraph_tr':d.telegraph_tr,
            'counterplay_tr':d.counterplay_tr})
        if key == 'recoil_cannon':
            modules[-1].update(recoil_catalog_copy())
        if key == 'lock_cannon':
            modules[-1].update(signature_mechanic_en='Lock Shot',
                telegraph_en='Three bars shrink below the board and a dashed outline marks the target cell.',
                counterplay_en='EMP or Phase breaks the lock. Shields and armor mitigate the hit.')
        if key == 'countershot_cannon':
            modules[-1].update(signature_mechanic_en='Countershot',
                telegraph_en='Three copper indicators fill and the piston opens when the shot is ready.',
                counterplay_en='EMP clears the charge. Fewer, heavier hits make it harder to charge.')
        if key == 'impact_brace':
            modules[-1].update(signature_mechanic_en='Protection Bond',
                telegraph_en='A timed blue cable connects the brace to the protected cell.',
                counterplay_en='EMP severs the bond. Heavy hits use up its transfer limit.')
    return {'ruleset':'akim_24_v2','category_order':list(CATEGORY_ORDER),'category_labels':CATEGORY_LABELS,
            'category_labels_en':CATEGORY_LABELS_EN,'modules':modules,
            'battle_rules':{'energy':False,'heat':False,'copy_limit':None,'class_limit':None,'target_selection':'preserved',
                'damage_current':{'threshold':100,'defense_hp_threshold':50,'condition':'both','bonus':1,'min_interval_ms':0,'passive_interval_ms':3000,'starting':7,'cap':12,'passive_regen_preserved':True,'healing_farm':False,'reflection_income':False}}}
