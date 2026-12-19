"""Atomic fixed rewards earned once per event window and threshold."""
from .reward_delivery import apply_fixed_contents


def receipts(profile, key, period):
    return profile.daily_challenge_state.get(key, {}).get(period, {})


def for_battle(records, battle_id):
    contents = {}
    for receipt in records.values():
        if receipt['battle_id'] == battle_id:
            for key, value in receipt['contents'].items():
                contents[key] = contents.get(key, 0) + value if isinstance(value, int) else value
    return {'battle_id': battle_id, 'contents': contents} if contents else None


def grant(profile, key, period, battle_id, eligible_contents, persist):
    existing = receipts(profile, key, period)
    new = {tier: {'battle_id': battle_id, 'contents': contents}
           for tier, contents in eligible_contents.items() if tier not in existing}
    if not new:
        return for_battle(existing, battle_id)
    before = profile.daily_challenge_state
    balance = (profile.circuit_credits, profile.flux_shards, profile.module_shards.copy(),
               profile.universal_module_shards)
    try:
        for receipt in new.values():
            apply_fixed_contents(profile, receipt['contents'])
        profile.daily_challenge_state = {**before, key: {**before.get(key, {}), period: {**existing, **new}}}
        persist()
    except BaseException:
        profile.daily_challenge_state = before
        profile.circuit_credits, profile.flux_shards, profile.module_shards, profile.universal_module_shards = balance
        raise
    return for_battle(new | existing, battle_id)
