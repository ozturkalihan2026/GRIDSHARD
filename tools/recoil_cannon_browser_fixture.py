"""Owned loopback QA only: future admitted card through the actual app/battle.

Production never imports this module. No source catalog/season dates/approval
files are changed. All profiles, matches and publication copies are disposable.
"""
import os
import json
from pathlib import Path
from copy import deepcopy
from dataclasses import replace


def install():
    if (os.environ.get('GRIDSHARD_E2E_RECOIL_CANNON') != '1'
            or os.environ.get('GRIDSHARD_RUNTIME_MODE') != 'development'):
        raise RuntimeError('Recoil QA requires the isolated loopback runner')
    from fastapi import HTTPException, Request
    from app import main as gateway, arena_canon as arena, meta_progression as meta
    from app.game import catalog, battle_pool, catalog_view
    from app.game.models import ModuleStatus, TimedModuleEffect, BattlePool
    from app.game.board import get_default_board
    from app.game.recoil_cannon import definition
    from app.module_roster import MODULE_SPECS
    from app.season_module_releases import MANIFEST, published_module_progression

    d = definition()
    baseline = set(MODULE_SPECS)
    spec = dict(id=d.id, name_tr=d.name_tr, category=d.combat_class, rarity=d.rarity,
        current_cost=d.current_cost, max_hp=d.max_hp, base_damage=d.base_damage, cooldown_ms=d.cooldown_ms,
        legacy_target_category='saldırı', one_job=d.description_tr, candidate_effect='50 hasar / 3 sn; 16 kendi CAN',
        rarity_signature=d.signature_mechanic, visible_feedback=d.telegraph_tr, counterplay=d.counterplay_tr,
        parameters=dict(recoil_hp=16))
    document = deepcopy(MANIFEST)
    release = document['roadmap'][0]
    release.update(status='published', season_number=2, season_id='qa-only-recoil-s2')
    release['modules'][0]['release_checks'] = {key:True for key in document['policy']['release_requires']}
    additions = published_module_progression(baseline, {**MODULE_SPECS,d.id:spec},
        arena.ARENA_MINIMUM_RATING_BY_INDEX, document=document)
    MODULE_SPECS[d.id] = spec
    arena.MODULES.update(additions)
    catalog.BASIC_MODULE_DEFINITIONS[d.id] = d
    battle_pool.PLAYER_SELECTABLE_MODULE_IDS = (*battle_pool.PLAYER_SELECTABLE_MODULE_IDS,d.id)
    public = next(m for m in catalog_view.build_module_catalog_view()['modules'] if m['id']==d.id)
    meta.MODULE_RARITY[d.id] = 'rare'
    meta.MODULE_CATALOG_VIEW[d.id] = public
    meta.MODULE_EFFECT_LINES[d.id] = public['effect_lines']

    def authorize(request, page=False):
        if request.client.host not in {'127.0.0.1','::1'} or not page and request.headers.get('x-gridshard-e2e') != 'recoil-local-only':
            raise HTTPException(status_code=403)

    @gateway.app.get('/__e2e/recoil/phone')
    async def phone_page(request: Request):
        from fastapi.responses import HTMLResponse
        authorize(request,page=True)
        root = Path(__file__).resolve().parents[1]/'client'
        html = (root/'index.html').read_text(encoding='utf-8')
        html = html.replace('<head>','<head><base href="/">',1)
        html = html.replace('./src/canon-data.js','/__e2e/recoil/canon-data.js')
        return HTMLResponse(html,headers={'Cache-Control':'no-store'})

    @gateway.app.get('/__e2e/recoil/canon-data.js')
    async def phone_canon(request: Request):
        from fastapi.responses import Response
        authorize(request,page=True)
        source = (Path(__file__).resolve().parents[1]/'client/src/canon-data.js').read_text(encoding='utf-8')
        row = {**spec,'unlock_arena':3,'unlock_trophies':600}
        source += '\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'+json.dumps(row,ensure_ascii=False)+']);\n'
        return Response(source,media_type='text/javascript',headers={'Cache-Control':'no-store'})

    def dense_board(session, kind):
        """Artificial durability/population only; real engine actions and events.

        This is a rendering load fixture, never evidence of normal balance.
        Both sides retain six-card pools and at most 14 non-core modules.
        """
        engine = session.engine
        # A stationary observer intentionally sends no deploy commands. Disable
        # only this owned fixture's cap-idle forfeit, never the game's rule.
        engine.inactivity_forfeit_ms = None
        from app.game.battle_actions_v2 import apply_damage
        for ai in session.ai_player_ids:
            session.ai_next_decision_at_ms[ai] = 10**12
        deck = ('recoil_cannon','laser','pulse_cannon','repair','shield','emp')
        order = ('recoil_cannon',)*6 + ('laser',)*3 + ('pulse_cannon','repair','shield','emp','repair')
        for side, player in engine.state.players.items():
            for identity, unit in list(player.modules.items()):
                if unit.definition.id == 'core':
                    unit.definition = replace(unit.definition,max_hp=100000)
                    unit.hp = 100000
                else:
                    if unit.status == ModuleStatus.ACTIVE:
                        apply_damage(engine,side,identity,unit.hp)
            player.cell_debris_until_ms.clear()
            player.battle_pool = BattlePool(deck)
            if kind == 'dense-clear':
                continue
            occupied = {u.position for u in player.modules.values() if u.status==ModuleStatus.ACTIVE}
            cells = [p for p in get_default_board().placeable_positions if p not in occupied]
            for index, (key, position) in enumerate(zip(order,cells)):
                unit = engine.grant_module(side,f'qa-dense-{engine.state.elapsed_ms}-{side}-{index}',key)
                unit.definition = replace(unit.definition,max_hp=10000)
                unit.hp = 10000
                unit.position = position
                unit.status = ModuleStatus.ACTIVE
                engine._emit('module_placed',engine._module_event_data(side,unit))
        return dict(fixture=True,kind=kind,production_changed=False,
                    modules_per_board=1 if kind=='dense-clear' else 15)

    @gateway.app.get('/__e2e/recoil/catalog')
    async def compiled_catalog(request: Request):
        authorize(request)
        return {**spec,'unlock_arena':3,'unlock_trophies':600}

    @gateway.app.post('/__e2e/recoil/{player_id}/prepare')
    async def prepare(player_id: str, request: Request):
        authorize(request)
        payload = await request.json() if await request.body() else {}
        profile = gateway.player_profile_service.get_or_create(player_id)
        profile.highest_rating = int(payload.get('peak',600))
        profile.rating = int(payload.get('rating',profile.highest_rating))
        profile.preferred_battle_pool_ids = (('recoil_cannon','laser','shield','armor','repair','amplifier')
            if max(profile.rating,profile.highest_rating)>=600
            else ('laser','pulse_cannon','shield','armor','repair','amplifier'))
        profile.module_upgrade_levels['recoil_cannon'] = int(payload.get('level',1))-1
        profile.module_talents['recoil_cannon'] = dict(payload.get('talents',{}))
        profile.circuit_credits = profile.flux_shards = profile.universal_module_shards = 0
        profile.module_shards['recoil_cannon'] = 0
        gateway.persist_player_data(player_id)
        return dict(fixture=True,production_changed=False,compiled_card=public)

    @gateway.app.post('/__e2e/recoil/{player_id}/scenario')
    async def scenario(player_id: str, request: Request):
        authorize(request)
        payload = await request.json()
        session = next((s for s in gateway.pvp_service._sessions.values() if player_id in s.slots and s.engine.state.status.value=='running'),None)
        if session is None:
            raise HTTPException(status_code=409,detail='No running QA match')
        if payload.get('kind') in {'dense','dense-clear'}:
            return dense_board(session,payload['kind'])
        engine = session.engine
        engine.inactivity_forfeit_ms = None
        enemy = next(p for p in engine.state.players if p != player_id)
        # Preserve AI identity/connection lifecycle; suspend only decisions.
        # Clearing the IDs makes the bot look like a disconnected human.
        for ai in session.ai_player_ids:
            session.ai_next_decision_at_ms[ai] = 10**12
        for side in (player_id,enemy):
            for identity,module in list(engine.state.players[side].modules.items()):
                if module.definition.id=='core':
                    module.definition=replace(module.definition,max_hp=10000)
                    module.hp=10000
                elif side==enemy:
                    del engine.state.players[side].modules[identity]
        opponent = engine.state.players[enemy]
        opponent.battle_pool=BattlePool(('laser','pulse_cannon','shield','armor','repair','amplifier'))
        target=engine.grant_module(enemy,f'qa-recoil-target-{engine.state.elapsed_ms}','repair')
        target.definition=replace(target.definition,max_hp=10000,cooldown_ms=1000000)
        target.hp=10000
        target.status=ModuleStatus.ACTIVE
        used={m.position for m in opponent.modules.values() if m.status==ModuleStatus.ACTIVE}
        target.position=next(p for p in get_default_board().placeable_positions if p not in used)
        gun=next((m for m in engine.state.players[player_id].modules.values() if m.definition.id=='recoil_cannon' and m.status==ModuleStatus.ACTIVE),None)
        kind=payload.get('kind','normal')
        if gun and kind=='emp':
            gun.debuffs['emp_disabled']=TimedModuleEffect('emp_disabled','EMP',engine.state.elapsed_ms+5000,{})
        elif kind=='phase':
            target.definition=replace(catalog.get_module_definition('phase_armor'),max_hp=10000,
                runtime_parameters={'phase_ms':1000000})
        elif gun and kind=='low-hp':
            gun.hp=5
        elif gun and kind=='counter-laser':
            gun.hp=1
            target.definition=replace(catalog.get_module_definition('laser'),max_hp=10000)
        elif kind in {'aim-left','aim-right'}:
            # Separate real target identities and a fixed source socket make
            # the heading acceptance independent of random initial deployment.
            source_position=next(p for p in get_default_board().placeable_positions if p.x==2 and p.y==0)
            if gun and gun.position != source_position:
                from app.game.battle_actions_v2 import apply_damage
                apply_damage(engine,player_id,gun.instance_id,gun.hp)
                gun=engine.grant_module(player_id,f'qa-aim-cannon-{engine.state.elapsed_ms}','recoil_cannon')
                gun.position=source_position;gun.status=ModuleStatus.ACTIVE
                engine._emit('module_placed',engine._module_event_data(player_id,gun))
            x=0 if kind=='aim-left' else 4
            target.position=next(p for p in get_default_board().placeable_positions if p.x==x and p.y==2)
        return dict(fixture=True,kind=kind,elapsed_ms=engine.state.elapsed_ms,
                    gun_hp=gun.hp if gun else None,target_id=target.instance_id)

    # These owned QA routes must precede the static-file catch-all.
    for _ in range(5):
        route=gateway.app.router.routes.pop()
        gateway.app.router.routes.insert(0,route)
