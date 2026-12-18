"""Authoritative combat rules for the Season 9 Lock Cannon."""
from .models import ModuleDefinition
from .operations import module_is_present


IDENTITY = 'lock_cannon'
SIGNATURE = 'lock_shot'
CHARGE_MS = 6_000
AIM_MS = 1_200
LOCK_DAMAGE = 76
QUICK_AIM_MS = 1_100
BASE_HP = 155
REINFORCED_HP = 167
_CHARGE_READY_AT = 'lock_cannon_charge_ready_at_ms'
_AIM = 'lock_cannon_aim'


def definition(talent=None):
    if talent not in (None, 'quick_aim', 'reinforced_frame'):
        raise ValueError('Bilinmeyen Kilit Topu yeteneği.')
    return ModuleDefinition(
        id=IDENTITY, name_tr='Kilit Topu', category='saldırı', combat_class='saldırı',
        rarity='legendary', current_cost=4, max_hp=REINFORCED_HP if talent == 'reinforced_frame' else BASE_HP,
        base_damage=27, cooldown_ms=2_100,
        runtime_parameters={'lock_aim_ms': QUICK_AIM_MS if talent == 'quick_aim' else AIM_MS},
        strategic_role='Kısa nişandan sonra tek güçlü atış.',
        description_tr='Dolduğunda 1,2 saniye nişan alır ve 76 ham hasarlı bir Kilit Atışı yapar.',
        signature_mechanic='Kilit Atışı',
        telegraph_tr='Devrenin altında üç çizgi kısalır ve hedef hücrede kesik çerçeve görünür.',
        counterplay_tr='EMP veya Faz kilidi bozar. Kalkan ve zırh isabeti karşılar.',
    )


def begin_charge(gun, now):
    gun.mechanic_state.setdefault(_CHARGE_READY_AT, now + CHARGE_MS)


def is_aiming(gun):
    return _AIM in gun.mechanic_state


def aim_view(gun):
    return gun.mechanic_state.get(_AIM, {}).copy()


def try_start_aim(engine, side, gun, enemy, target):
    now = engine.state.elapsed_ms
    if now < gun.mechanic_state[_CHARGE_READY_AT]:
        return False
    duration = (gun.definition.runtime_parameters or {}).get('lock_aim_ms', AIM_MS)
    aim = {'target_player_id': enemy, 'target_module_id': target.instance_id,
           'ready_at_ms': now + duration, 'windup_ms': duration}
    gun.mechanic_state[_AIM] = aim
    engine._emit('lock_cannon_aim_started', {
        'player_id': side, 'module_id': gun.instance_id, **aim,
    })
    return True


def finish_aim(gun, now):
    gun.mechanic_state.pop(_AIM)
    gun.mechanic_state[_CHARGE_READY_AT] = now + CHARGE_MS


def cancel_aim(engine, side, gun, reason):
    aim = gun.mechanic_state.get(_AIM)
    if aim is None:
        return
    finish_aim(gun, engine.state.elapsed_ms)
    engine._emit('lock_cannon_aim_cancelled', {
        'player_id': side, 'module_id': gun.instance_id,
        'target_module_id': aim['target_module_id'], 'reason': reason,
    })


def aim_ready(engine, side, gun, opponent, target, phased):
    aim = gun.mechanic_state[_AIM]
    locked = opponent.modules.get(aim['target_module_id'])
    if locked is None or not module_is_present(locked):
        cancel_aim(engine, side, gun, 'target_lost')
    elif locked is not target:
        cancel_aim(engine, side, gun, 'target_changed')
    elif phased:
        cancel_aim(engine, side, gun, 'target_phased')
    else:
        return engine.state.elapsed_ms >= aim['ready_at_ms']
    return False
