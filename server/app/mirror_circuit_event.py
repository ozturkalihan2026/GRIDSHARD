"""A free, normalized match and one frozen role choice per event period."""
from uuid import UUID

from . import reward_entitlements as entitlements
from .arena_canon import reward_shards_for_rarity, unlocked_reward_module_ids
from .catalog_migration import award_module_shards
from .game.models import BattleStatus
from .liveops_control import paused
from .module_roster import MODULE_SPECS
from .reward_choices import OPTIONS, public
from .reward_definitions import fingerprint, seal
from .weekly_event_calendar import current_period


MATCH_TYPE = 'mirror_circuit'
SESSION_PREFIX = 'local-ai-mirror-'
STATE_KEY = 'mirror_circuit_rewards'
NODE = 'first_win'


def open_period(moment):
    period = current_period(MATCH_TYPE, moment)
    return period['id'] if period and not paused(MATCH_TYPE) else None


def admitted_period(battle_id):
    if not battle_id.startswith(SESSION_PREFIX):
        return None
    period, _, token = battle_id[len(SESSION_PREFIX):].rpartition('_')
    try:
        if period and str(UUID(token)) == token:
            return period
    except ValueError:
        pass
    return None


def _items(profile):
    return profile.daily_challenge_state.get(STATE_KEY, {})


def _view(profile, period, item):
    record = entitlements.validate(item['record'], player_id=profile.player_id)
    if (record['source'], record['period_id'], record['node_id']) != (MATCH_TYPE, period, NODE):
        raise entitlements.RewardEntitlementError('Bu hak Ayna Devre ödülüne ait değil.')
    receipt = item.get('receipt')
    if receipt is not None:
        receipt = entitlements.validate_receipt(record, receipt)
    return {**public(item), 'receipt': receipt}


def status(profile, moment, *, preview=False):
    period = open_period(moment)
    items = _items(profile)
    pending = [_view(profile, key, item) for key, item in sorted(items.items()) if not item.get('receipt')]
    if not (period or pending or preview):
        return None
    current = _view(profile, period, items[period]) if period in items else None
    return {'can_start': bool(period or preview), 'preview': preview and not period,
            'current': current, 'pending': pending}


def _save(profile, items, persist):
    previous = profile.daily_challenge_state
    profile.daily_challenge_state = {**previous, STATE_KEY: items}
    try:
        persist()
    except BaseException:
        profile.daily_challenge_state = previous
        raise


def settle(profile, state, now, persist):
    if (state.match_type != MATCH_TYPE or state.status != BattleStatus.FINISHED
            or tuple(state.account_player_ids) != (profile.player_id,) or state.winner_player_id != profile.player_id
            or state.is_draw or state.finish_reason != 'core_destroyed'):
        return None
    period = admitted_period(state.battle_id)
    if period is None or period != state.season_id:
        return None
    items = _items(profile)
    if period in items:
        return reward_for_battle(profile, state.battle_id)
    eligible = unlocked_reward_module_ids(profile.rating, profile.highest_rating,
                                          legacy_ids=profile.legacy_module_unlocks)
    preferred = (card for card in profile.preferred_battle_pool_ids if card in eligible)
    pool = tuple(dict.fromkeys((*preferred, *eligible)))
    options = []
    for role, category, *_ in OPTIONS:
        target = next(card for card in pool if MODULE_SPECS[card]['category'] == category)
        amount = reward_shards_for_rarity(15, MODULE_SPECS[target]['rarity'])
        options.append({'option_id': role, 'contents': {'module_definition_id': target, 'module_shards': amount}})
    payload = {'options': options}
    definition = seal(identity='mirror_circuit.first_win.' + fingerprint(payload), revision=2,
                      kind='choice', payload=payload, minimum_server_version='2.9.0')
    record = entitlements.create(player_id=profile.player_id, source=MATCH_TYPE, period_id=period,
                                 node_id=NODE, definition_snapshot=definition, earned_at=now)
    item = {'battle_id': state.battle_id, 'record': record}
    _save(profile, {**items, period: item}, persist)
    return _view(profile, period, item)


def reward_for_battle(profile, battle_id):
    period = admitted_period(battle_id)
    if period is None:
        return None
    item = _items(profile).get(period)
    return _view(profile, period, item) if item and item['battle_id'] == battle_id else None


def claim(profile, period, option, now, persist):
    items = _items(profile)
    item = items.get(period)
    if not item:
        raise ValueError('Bu Ayna Devre ödülü henüz kazanılmadı.')
    previous = _view(profile, period, item)['receipt']
    if previous:
        if previous['option_id'] != option:
            raise ValueError('Ödül başka bir seçimle teslim edilmiş.')
        return previous
    receipt = entitlements.receipt(item['record'], option_id=option, delivered_at=now)
    contents = receipt['rewards']
    balance = profile.module_shards.copy(), profile.universal_module_shards
    try:
        award_module_shards(profile, contents['module_definition_id'], contents['module_shards'])
        _save(profile, {**items, period: {**item, 'receipt': receipt}}, persist)
    except BaseException:
        profile.module_shards, profile.universal_module_shards = balance
        raise
    return receipt
