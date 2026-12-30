"""Expedition checkpoints and fixtures for the authoritative battle engine."""

from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from . import reward_entitlements as entitlements
from .arena_canon import reward_shards_for_rarity, unlocked_reward_module_ids
from .catalog_migration import award_module_shards
from .module_roster import MODULE_SPECS
from .reward_definitions import fingerprint, seal
from .weekly_event_calendar import current_period, in_window, open_now
from .game.board import CORE_POSITION
from .game.core_stats import CORE_BASE_HP
from .game.models import BattleStatus
from .game.pvp_session import PvPSessionError
from .game.pvp_setup import InitialModulePlacement, PvPSetupPayload


MATCH_TYPE = 'pve_expedition'
LEGACY_SEASON_ID = 'gridshard_2027_02_22'
SESSION_PREFIX = 'local-ai-expedition-'
CONTENT_REVISION = 2
ROUTE_REWARD_REVISION = 3
ROUTE_REWARD_SEASON = 8
PROTECTION_REVISION = 4
PROTECTION_SEASON = 10
S12_ROUTE_SEASON = 12
S12_ROUTE_REVISION = 5
ROUTE_REVISIONS = {ROUTE_REWARD_REVISION, S12_ROUTE_REVISION}
PILOT_OPENS = datetime(2027, 2, 22, tzinfo=timezone.utc)
PILOT_CLOSES = PILOT_OPENS + timedelta(days=7)
LEGACY_PLAYER_DECK = ('laser', 'shield_breaker', 'shield', 'armor', 'repair', 'amplifier')
PLAYER_DECK = ('laser', 'shield_breaker', 'pulse_cannon', 'armor', 'repair', 'shield')
REPAIR_HP = 90


@dataclass(frozen=True, slots=True)
class Encounter:
    id: str
    title_tr: str
    title_en: str
    objective_tr: str
    objective_en: str
    ai_style: str
    deck: tuple[str, ...]
    formation: tuple[tuple[str, int, int], ...]
    first_decision_ms: int = 0
    decision_interval_ms: int | None = None


LEGACY_ENCOUNTERS = (
    Encounter('outer_gate', 'Dış Hat', 'Outer Line',
              'Kalkanlı savunmayı aş ve rakip çekirdeğini yık.',
              'Break through the shielded line and destroy the enemy core.', 'defensive',
              ('laser', 'pulse_cannon', 'shield', 'barrier', 'repair', 'guardian_dome'),
              (('shield', 2, 0),)),
    Encounter('pressure_line', 'Baskı Hattı', 'Pressure Line',
              'Erken saldırıya dayan ve karşı hamleye geç.',
              'Hold against the opening assault and counterattack.', 'aggressive',
              ('laser', 'burst_cannon', 'pulse_cannon', 'missile_launcher', 'armor', 'speed_relay'),
              (('burst_cannon', 1, 0),)),
    Encounter('core_vault', 'Ana Kasa', 'Core Vault',
              'Koruyucu Kubbe ve Ray Topu hattını çöz.',
              'Break the line held by the Guardian Dome and Railgun.', 'balanced_control',
              ('laser', 'railgun', 'guardian_dome', 'emp', 'virus', 'cleanser'),
              (('guardian_dome', 2, 0), ('railgun', 3, 1))),
    Encounter('relay_cache', 'Yan Rota · Röle İkmali', 'Bonus Route · Relay Cache',
              'Ark Topu ateşi altında devreni kur ve ikmal çekirdeğini ele geçir.',
              'Build under Arc Cannon fire and take the supply core.', 'balanced_control',
              ('laser', 'arc_cannon', 'reflector', 'emp', 'repair', 'cleanser'),
              (('arc_cannon', 1, 0), ('reflector', 3, 0))),
)
ENCOUNTERS = (
    replace(LEGACY_ENCOUNTERS[0], deck=('laser', 'pulse_cannon', 'shield', 'armor', 'amplifier', 'speed_relay'),
            first_decision_ms=3_500, decision_interval_ms=6_600),
    replace(LEGACY_ENCOUNTERS[1], first_decision_ms=10_000, decision_interval_ms=7_300),
    replace(LEGACY_ENCOUNTERS[2], first_decision_ms=9_000, decision_interval_ms=6_500),
    replace(LEGACY_ENCOUNTERS[3], first_decision_ms=7_500, decision_interval_ms=6_000),
)
ROUTE_NODE_ID = ENCOUNTERS[1].id
FINAL_ID = ENCOUNTERS[-2].id
BONUS_ID = ENCOUNTERS[-1].id
PROTECTION_ENCOUNTERS = ENCOUNTERS[:-1]
REPEAT_ID = 'core_vault_repeat'
ROUTE_REWARD_ID = 'season_8_route_final'
PROTECTION_REWARD_ID = 'season_10_protection_final'
S12_ROUTE_REWARD_ID = 'season_12_route_final'
REWARD_NODES = (FINAL_ID, REPEAT_ID, BONUS_ID, ROUTE_REWARD_ID, PROTECTION_REWARD_ID, S12_ROUTE_REWARD_ID)
SHARDS_BY_RARITY = {'common': 30, 'rare': 15, 'epic': 6, 'legendary': 3}
FIXED_CREDITS = {REPEAT_ID: 30, BONUS_ID: 60}
ROUTES = ('repair', 'reinforcement')


class ExpeditionError(ValueError):
    pass


def _encounters(run):
    if run is None or run['revision'] in {CONTENT_REVISION, *ROUTE_REVISIONS}:
        return ENCOUNTERS
    if run['revision'] == PROTECTION_REVISION:
        return PROTECTION_ENCOUNTERS
    if run['revision'] == 1:
        return LEGACY_ENCOUNTERS
    raise ExpeditionError('Seferin kayıtlı kural sürümü kullanılamıyor.')


def _encounter(run):
    encounters = _encounters(run)
    completed = len(run['cleared'])
    return encounters[completed] if completed < len(encounters) else None


def view(profile, *, upcoming_period=None):
    run = profile.pve_expedition_state.get('run')
    cleared = run['cleared'] if run else {}
    preview_protection = run is None and (upcoming_period or {}).get('season_number') == PROTECTION_SEASON
    encounters = PROTECTION_ENCOUNTERS if preview_protection else _encounters(run)
    nodes = [dict(id=encounter.id, title_tr=encounter.title_tr, title_en=encounter.title_en,
                  objective_tr=encounter.objective_tr, objective_en=encounter.objective_en,
                  bonus=encounter.id == BONUS_ID, cleared=encounter.id in cleared)
             for encounter in encounters]
    rewards = [_reward_view(profile, node_id, item) for node_id in REWARD_NODES
               if (item := profile.pve_expedition_state.get('rewards', {}).get(node_id))]
    if run is None:
        return {'run': None, 'nodes': nodes, 'core_max_hp': CORE_BASE_HP, 'first_clears': {}, 'rewards': rewards}
    node = _encounter(run)
    choices = []
    route_options = []
    if node and node.id == ROUTE_NODE_ID and run['route'] is None:
        choices = list(ROUTES)
        if run['revision'] in ROUTE_REVISIONS:
            reward_node = S12_ROUTE_REWARD_ID if run['revision'] == S12_ROUTE_REVISION else ROUTE_REWARD_ID
            earned = reward_node in profile.pve_expedition_state.get('rewards', {})
            route_options = [{'id': route, 'contents': None if earned else _route_contents(profile, route, run['revision'])}
                             for route in choices]
        if run['revision'] == PROTECTION_REVISION:
            choices = ['protection']
    return {'run': deepcopy(run), 'nodes': nodes, 'next_node': node.id if node else None,
            'core_max_hp': CORE_BASE_HP, 'main_completed': FINAL_ID in cleared,
            'repair_hp': REPAIR_HP, 'rewards': rewards,
            'route_choices': choices, 'reward_routes': route_options,
            'first_clears': deepcopy(profile.pve_expedition_state.get('first_clears', {}))}


def _save(profile, state, persist):
    previous = profile.pve_expedition_state
    try:
        profile.pve_expedition_state = state
        persist()
    except BaseException:
        profile.pve_expedition_state = previous
        raise


def _reward_targets(profile):
    eligible = unlocked_reward_module_ids(profile.rating, profile.highest_rating,
                                          legacy_ids=profile.legacy_module_unlocks)
    preferred = (card for card in profile.preferred_battle_pool_ids if card in eligible)
    return list(dict.fromkeys((*preferred, *eligible)))


def _route_contents(profile, route, revision):
    if route == 'repair':
        return {'circuit_credits': 45 if revision == S12_ROUTE_REVISION else 40}
    module = _reward_targets(profile)[0]
    return {'module_definition_id': module,
            'module_shards': reward_shards_for_rarity(12 if revision == S12_ROUTE_REVISION else 10, MODULE_SPECS[module]['rarity'])}


def _reward_record(profile, node_id, completed_at, season_id, *, route_contents=None):
    if node_id == PROTECTION_REWARD_ID:
        module = _reward_targets(profile)[0]
        payload = {'options': [
            {'option_id': 'credits', 'contents': {'circuit_credits': 45}},
            {'option_id': module, 'contents': {'module_definition_id': module,
                'module_shards': reward_shards_for_rarity(12, MODULE_SPECS[module]['rarity'])}},
        ]}
        definition = seal(identity='s10.expedition.protection.' + fingerprint(payload), revision=1,
                          kind='choice', payload=payload, minimum_server_version='2.13.0')
        return entitlements.create(player_id=profile.player_id, source=MATCH_TYPE, period_id=season_id,
                                   node_id=node_id, definition_snapshot=definition, earned_at=completed_at)
    if node_id in {ROUTE_REWARD_ID, S12_ROUTE_REWARD_ID}:
        season, version = (12, '2.15.0') if node_id == S12_ROUTE_REWARD_ID else (8, '2.11.0')
        definition = seal(identity=f's{season}.expedition.route.{fingerprint(route_contents)}', revision=1,
                          kind='fixed', payload=route_contents, minimum_server_version=version)
        return entitlements.create(player_id=profile.player_id, source=MATCH_TYPE, period_id=season_id,
                                   node_id=node_id, definition_snapshot=definition, earned_at=completed_at)
    identity = f's4.expedition.{node_id}'
    if node_id == FINAL_ID:
        targets = _reward_targets(profile)[:3]
        payload = {'options': [dict(option_id=card, contents=dict(module_definition_id=card,
            module_shards=SHARDS_BY_RARITY[MODULE_SPECS[card]['rarity']])) for card in targets]}
        kind = 'choice'
        identity += '.' + fingerprint(payload)
    else:
        payload = {'circuit_credits': FIXED_CREDITS[node_id]}
        kind = 'fixed'
    definition = seal(identity=identity, revision=2, kind=kind,
                      payload=payload, minimum_server_version='2.7.0')
    return entitlements.create(player_id=profile.player_id, source=MATCH_TYPE, period_id=season_id,
                               node_id=node_id, definition_snapshot=definition, earned_at=completed_at)


def _inspect_reward(profile, node_id, item):
    record = entitlements.validate(item['record'], player_id=profile.player_id)
    origin = item.get('season_id', LEGACY_SEASON_ID)
    if (record['node_id'], record['source'], record['period_id']) != (node_id, MATCH_TYPE, origin):
        raise ExpeditionError('Bu hak Devre Seferi ödülüne ait değil.')
    receipt = item.get('receipt')
    if receipt is not None:
        receipt = entitlements.validate_receipt(record, receipt)
    return record, receipt


def _reward_view(profile, node_id, item):
    record, receipt = _inspect_reward(profile, node_id, item)
    definition = record['definition_snapshot']
    result = {'node_id': node_id, 'status': 'claimed' if receipt else 'pending', 'receipt': receipt}
    if definition['kind'] == 'fixed':
        return {**result, 'contents': definition['payload']}
    options = []
    for option in definition['payload']['options']:
        contents = option['contents']
        spec = MODULE_SPECS.get(contents.get('module_definition_id'), {})
        options.append({**option, 'name_tr': spec.get('name_tr', option['option_id']),
                        'name_en': spec.get('name_en', option['option_id'])})
    return {**result, 'options': options}


def claim_reward(profile, node_id, option_id, *, now, persist):
    state = deepcopy(profile.pve_expedition_state)
    item = state.get('rewards', {}).get(node_id)
    if node_id not in REWARD_NODES or not item:
        raise ExpeditionError('Bu ödül henüz kazanılmadı.')
    record, existing = _inspect_reward(profile, node_id, item)
    if existing:
        if existing['option_id'] != option_id:
            raise ExpeditionError('Ödül başka bir seçimle teslim edilmiş.')
        return existing
    receipt = entitlements.receipt(record, option_id=option_id, delivered_at=now)
    contents = receipt['rewards']
    previous = (profile.circuit_credits, profile.module_shards.copy(), profile.universal_module_shards)
    try:
        if contents.get('module_shards'):
            award_module_shards(profile, contents['module_definition_id'], contents['module_shards'])
        profile.circuit_credits += contents.get('circuit_credits', 0)
        item['receipt'] = receipt
        _save(profile, state, persist)
    except BaseException:
        profile.circuit_credits, profile.module_shards, profile.universal_module_shards = previous
        raise
    return deepcopy(receipt)


def available(moment, *, scheduled=False):
    return open_now(MATCH_TYPE, moment, local_window=None if scheduled else (PILOT_OPENS, PILOT_CLOSES))


def scheduled_window(moment, *, scheduled=False):
    return in_window(MATCH_TYPE, moment, local_window=None if scheduled else (PILOT_OPENS, PILOT_CLOSES))


def route_reward_period(moment, *, scheduled):
    period = current_period(MATCH_TYPE, moment) if scheduled else None
    return period if period and period['season_number'] in {ROUTE_REWARD_SEASON, PROTECTION_SEASON, S12_ROUTE_SEASON} else None


def can_switch_to_reward_period(run, period):
    return bool(run and period and run.get('season_id') != period['id'] and run['attempt'] is None)


def start(profile, *, now, persist, restart_from=None, scheduled=False):
    state = deepcopy(profile.pve_expedition_state)
    current = state.get('run')
    if current and restart_from != current['id']:
        return view(profile)
    moment = now.astimezone(timezone.utc)
    if not available(moment, scheduled=scheduled):
        raise ExpeditionError('Seferin yeni koşu penceresi kapalı.')
    reward_period = route_reward_period(moment, scheduled=scheduled)
    if current and (current['attempt'] is not None or (FINAL_ID not in current['cleared']
                    and not can_switch_to_reward_period(current, reward_period))):
        raise ExpeditionError('Önce seferi veya açık karşılaşmayı tamamla.')
    period = current_period(MATCH_TYPE, moment) if scheduled else None
    revision = {ROUTE_REWARD_SEASON: ROUTE_REWARD_REVISION, PROTECTION_SEASON: PROTECTION_REVISION,
                S12_ROUTE_SEASON: S12_ROUTE_REVISION}.get(
        (reward_period or {}).get('season_number'), CONTENT_REVISION)
    state['run'] = dict(id=uuid4().hex, revision=revision, started_at=moment.isoformat(),
                        season_id=period['id'] if period else LEGACY_SEASON_ID,
                        route=None, core_hp=CORE_BASE_HP, attempt=None, cleared={}, last_result=None)
    _save(profile, state, persist)
    return view(profile)


def _owned_run(profile, run_id):
    state = deepcopy(profile.pve_expedition_state)
    run = state.get('run')
    if not run or run['id'] != run_id:
        raise ExpeditionError('Bu oyuncuya ait sefer bulunamadı.')
    return state, run


def choose_route(profile, run_id, route, *, persist):
    state, run = _owned_run(profile, run_id)
    seasonal = run['revision'] in ROUTE_REVISIONS
    if route not in (('protection',) if run['revision'] == PROTECTION_REVISION else ROUTES):
        raise ExpeditionError('Geçerli bir sefer yolu seç.')
    if run['route'] == route:
        return view(profile)
    node = _encounter(run)
    if node is None or node.id != ROUTE_NODE_ID or run['route'] is not None:
        raise ExpeditionError('Bu durakta sefer yolu değiştirilemez.')
    run['route'] = route
    if seasonal:
        run['route_reward_contents'] = _route_contents(profile, route, run['revision'])
    if route == 'repair':
        run['core_hp'] = min(CORE_BASE_HP, run['core_hp'] + REPAIR_HP)
    _save(profile, state, persist)
    return view(profile)


def open_battle(profile, run_id, node_id, service, *, persist, new_battle_id=None):
    """Open after the caller has reconciled durable finished matches for this account."""
    state, run = _owned_run(profile, run_id)
    node = _encounter(run)
    if node is None or node.id != node_id:
        raise ExpeditionError('Sıradaki durak açık olmalı.')
    if node.id == ROUTE_NODE_ID and run['route'] is None:
        raise ExpeditionError('Devam etmek için bir sefer yolu seç.')
    if run['attempt']:
        try:
            return service.get_session(run['attempt']['battle_id'])
        except PvPSessionError:
            pass  # The service lost the live battle. Resume from the checkpoint.

    battle_id = new_battle_id or SESSION_PREFIX + uuid4().hex
    ai_id = battle_id + '-opponent'
    owner = profile.player_id
    base_deck = LEGACY_PLAYER_DECK if run['revision'] == 1 else PLAYER_DECK
    substitution = {'reinforcement': 'barrier', 'protection': 'impact_brace'}.get(run['route'], 'armor')
    deck = tuple(substitution if card == 'armor' else card for card in base_deck)
    session = service.create_session(battle_id, setup_required=True, match_type=MATCH_TYPE,
        season_id=run.get('season_id', LEGACY_SEASON_ID), ranked_eligible=False, normalized=True)
    try:
        for side, pool, name in ((owner, deck, profile.display_name), (ai_id, node.deck, node.title_tr)):
            service.join(battle_id, side, display_name=name)
            core = InitialModulePlacement(f'{side}-core', 'core', CORE_POSITION.x, CORE_POSITION.y)
            service.submit_setup(battle_id, side, PvPSetupPayload(pool, (core,)))
            service.set_ready(battle_id, side, True)
        service.mark_ai_player(battle_id, ai_id, archetype_id=node.ai_style, first_decision_at_ms=node.first_decision_ms)
        if node.decision_interval_ms is not None:
            session.ai_profile_options[ai_id] = {'decision_delay_ms': node.decision_interval_ms}
        for index, (definition, x, y) in enumerate(node.formation):
            unit = session.engine.grant_module(ai_id, f'{ai_id}-formation-{index}', definition)
            session.engine.set_initial_active_module(ai_id, unit.instance_id, x, y)
        service.start(battle_id)
        session.engine.state.players[owner].modules[f'{owner}-core'].hp = run['core_hp']
        run['attempt'] = {'battle_id': battle_id, 'node_id': node_id}
        _save(profile, state, persist)
    except BaseException:
        service.delete_session(battle_id)
        raise
    return session


def settle(profile, battle, *, persist, completed_at=None):
    state = deepcopy(profile.pve_expedition_state)
    run = state.get('run')
    attempt = run.get('attempt') if run else None
    owner = profile.player_id
    if (not attempt or attempt['battle_id'] != battle.battle_id or battle.match_type != MATCH_TYPE
            or battle.status != BattleStatus.FINISHED or battle.account_player_ids != (owner,)):
        return None

    node = _encounter(run)
    if node is None or node.id != attempt['node_id']:
        raise ExpeditionError('Karşılaşma ve kayıtlı durak uyuşmuyor.')
    won = not battle.is_draw and battle.winner_player_id == owner and battle.finish_reason == 'core_destroyed'
    result = {'battle_id': battle.battle_id, 'node_id': node.id, 'won': won}
    run.update(attempt=None, last_result=result)
    if won:
        core = next(unit for unit in battle.players[owner].modules.values() if unit.definition.id == 'core')
        if not 0 < core.hp <= CORE_BASE_HP:
            raise ExpeditionError('Galibiyetin çekirdek kaydı geçersiz.')
        run['core_hp'] = core.hp
        run['cleared'][node.id] = result
        if node.id in {FINAL_ID, BONUS_ID}:
            state.setdefault('first_clears', {}).setdefault(node.id, {'run_id': run['id'], **result})
            rewards = state.setdefault('rewards', {})
            reward_node = REPEAT_ID if node.id == FINAL_ID and FINAL_ID in rewards else node.id
            if run['revision'] in ROUTE_REVISIONS:
                reward_node = ((S12_ROUTE_REWARD_ID if run['revision'] == S12_ROUTE_REVISION else ROUTE_REWARD_ID)
                               if node.id == FINAL_ID else None)
            if run['revision'] == PROTECTION_REVISION:
                reward_node = PROTECTION_REWARD_ID if node.id == FINAL_ID and run['route'] == 'protection' else None
            if reward_node and reward_node not in rewards:
                origin = run.get('season_id', LEGACY_SEASON_ID)
                rewards[reward_node] = {
                    'season_id': origin,
                    'record': _reward_record(profile, reward_node, completed_at or run['started_at'], origin,
                                             route_contents=run.get('route_reward_contents')),
                    'receipt': None,
                }
                result['reward_node'] = reward_node
    _save(profile, state, persist)
    return deepcopy(result)
