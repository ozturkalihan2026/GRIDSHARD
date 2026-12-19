"""Local art/ownership acceptance only; never imported by production."""
from hashlib import sha256
import os


def install(pool='shop'):
    if pool not in {'shop', 'competition'}:
        raise RuntimeError('Unknown owned art fixture')
    season = pool == 'competition'
    flag = 'GRIDSHARD_E2E_SEASON_COSMETICS' if season else 'GRIDSHARD_E2E_SHOP_COSMETICS'
    slug = 'season-cosmetics' if season else 'shop-cosmetics'
    header = 'season-art-local-only' if season else 'shop-art-local-only'
    if (os.environ.get(flag) != '1'
            or os.environ.get('GRIDSHARD_RUNTIME_MODE') != 'development'):
        raise RuntimeError('Shop cosmetic fixture requires isolated loopback runner')
    from fastapi import HTTPException, Request
    from app import main as gateway
    from app.cosmetic_releases import S3_ART_THEMES, S6_ART_THEMES, S7_ART_THEMES, S8_ART_THEMES, S9_ART_THEMES, S10_ART_THEMES

    @gateway.app.post('/__e2e/' + slug + '/{player_id}/prepare')
    async def prepare(player_id: str, request: Request):
        if (request.client.host not in {'127.0.0.1', '::1'}
                or request.headers.get('x-gridshard-e2e') != header):
            raise HTTPException(status_code=403)
        state = await request.json()
        pairs = ({key:(key+'_frame',key+'_background') for key in ('magnetic_bridge','copper_weave','broken_ring', *S3_ART_THEMES, *S6_ART_THEMES, *S7_ART_THEMES, *S8_ART_THEMES, *S9_ART_THEMES, *S10_ART_THEMES)}
                 if season else {'dockyard':('dockyard_latch_frame','dockyard_deck_background'),
                                 'workshop':('workshop_shelf_frame','workshop_bay_background')})
        frames = tuple(pair[0] for pair in pairs.values())
        backgrounds = tuple(pair[1] for pair in pairs.values())
        profile = gateway.player_profile_service.get_or_create(player_id)
        if state.get('owned'):
            profile.unlocked_avatar_frame_ids = tuple(dict.fromkeys((*profile.unlocked_avatar_frame_ids, *frames)))
            profile.unlocked_profile_background_ids = tuple(dict.fromkeys((*profile.unlocked_profile_background_ids, *backgrounds)))
            gateway.persist_player_data(player_id)
        token = sha256(player_id.encode()).hexdigest()[:12]
        visitor = gateway.player_profile_service.get_or_create('cos03-visit-' + token)
        visitor.display_name = 'Tersane' + token[:8]
        visitor.unlocked_avatar_frame_ids += tuple(f for f in frames if f not in visitor.unlocked_avatar_frame_ids)
        visitor.unlocked_profile_background_ids += tuple(b for b in backgrounds if b not in visitor.unlocked_profile_background_ids)
        theme = state.get('theme') or next(iter(pairs))
        if theme not in pairs:
            raise HTTPException(status_code=400, detail='Unknown art theme')
        frame, background = pairs[theme]
        gateway.player_profile_service.set_cosmetics(visitor.player_id,
            avatar_frame_id=frame, profile_background_id=background)
        gateway.persist_player_data(visitor.player_id)
        return dict(visitor_id=visitor.player_id, visitor_name=visitor.display_name,
                    fixture=True, production_changed=False)
    route = gateway.app.router.routes.pop()
    gateway.app.router.routes.insert(0, route)
