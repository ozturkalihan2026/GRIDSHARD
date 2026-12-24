"""Produce reviewed source art and draft placements for Season 11."""
from hashlib import sha256

from generate_season_cosmetics import path, svg
from prepare_liveops_calendar import write_document
from prepare_s2_release import read_json
from prepare_s10_cosmetics import CATALOG, DIRECTORY, make_item
from app.cosmetic_releases import CosmeticReleaseRegistry


SEASON = 'gridshard_2027_11_22'
TEAM_PERIOD = '2027-11-22'
VIOLET = '#bdb0f4'
BLUE = '#a4c7ef'
SILVER = '#dbe2ec'
INK = '#182b46'
BASE = '<rect width="640" height="240" rx="20" fill="url(#ground)"/>'


def ring_frame():
    ring = path('M64 6a58 58 0 1 1 0 116 58 58 0 1 1 0-116z M64 19a45 45 0 1 0 0 90 45 45 0 1 0 0-90z', 'url(#iron)')
    marks = path('M64 8v8M64 112v8M8 64h8M112 64h8M24 24l5 5M104 24l-5 5M24 104l5-5M104 104l-5-5', 'none', BLUE, 3)
    return svg(ring + marks)


def ring_background():
    return svg(BASE + path('M14 25a95 95 0 0 1 0 190M626 25a95 95 0 0 0 0 190', 'none', '#496c97', 11)
               + path('M15 47h18M15 80h33M15 120h40M15 160h33M15 193h18M625 47h-18M625 80h-33M625 120h-40M625 160h-33M625 193h-18', 'none', BLUE, 3), True)


def crown_frame():
    return svg(path('M9 49L21 18 26 38 41 33 50 9 62 34 66 34 78 9 87 33 102 38 107 18 119 49 103 53 88 42H40L25 53Z', 'url(#iron)')
               + path('M9 57h13v27l21 25h42l21-25V57h13v32l-28 31H37L9 89Z', 'url(#slate)')
               + path('M21 45l29-7 14 8 14-8 29 7M22 91l21 24h42l21-24', 'none', VIOLET, 4))


def crown_background():
    return svg(BASE + path('M0 12h60l33 29 25-17 42 55-43-21-24 18L51 34H0Z M640 12h-60l-33 29-25-17-42 55 43-21 24 18 42-42h51Z', 'url(#iron)')
               + path('M0 215h107l36 12h354l36-12h107', 'none', VIOLET, 4), True)


def impact_frame():
    return svg(path('M9 27 29 8h70l20 19v68l-23 25H32L9 95z M24 35v54l15 16h50l15-16V35L92 23H36z', 'url(#slate)')
               + path('M64 110l8-13 15-5-7 11 18-2-11 9-23 8-23-8-11-9 18 2-7-11 15 5z', 'url(#iron)')
               + path('M10 32l16-9M118 32l-16-9M64 105v8', 'none', SILVER, 3))


def impact_background():
    return svg(BASE + path('M320 185L225 225 0 240 205 207z M320 185l95 40 225 15-205-33z M320 185l-40 40-48 15 34-25z M320 185l40 40 48 15-34-25z', 'url(#iron)')
               + path('M0 213l173-15 147-13 147 13 173 15', 'none', '#7e9dc0', 2), True)


def release(key, source, period, placements, **extra):
    return dict(id='s11-' + key, source=source, period_id=period, status='draft', placements=placements, **extra)


def build(document):
    pairs = (
        ('resonance_ring', 'Rezonans Halkası', 'Resonance Ring', 'season_road', SEASON, ring_frame, ring_background),
        ('vibration_crown', 'Titreşim Tacı', 'Vibration Crown', 'season_leaderboard', SEASON, crown_frame, crown_background),
        ('final_strike', 'Son Vuruş', 'Final Strike', 'weekly_tournament', '2027-W50', impact_frame, impact_background),
    )
    for theme, tr, en, source, period, frame, background in pairs:
        document['themes'].append(dict(id=theme, name_tr=tr, name_en=en))
        contents = {}
        for suffix, field, tr_type, en_type, render in (
            ('frame', 'avatar_frame_id', 'Çerçevesi', 'Frame', frame),
            ('background', 'profile_background_id', 'Profil Zemini', 'Profile Background', background),
        ):
            identity = f'{theme}_{suffix}'
            art = render().encode()
            (DIRECTORY / f'{identity}.svg').write_bytes(art)
            look = dict(color=VIOLET, accent=INK, pattern=identity, asset=dict(
                path=f'assets/ui/cosmetics-season-v1/{identity}.svg', sha256=sha256(art).hexdigest()))
            document['items'].append(make_item(identity, field, f'{tr} {tr_type}', f'{en} {en_type}', theme, source, period, look))
            contents[field] = identity
        placements = [dict(slot=40 if source == 'season_road' else 1, cosmetics=contents)]
        if source == 'season_road':
            placements.insert(0, dict(slot=20, cosmetics={}, currency_bonus={'flux_shards': 12}))
        document['releases'].append(release(theme.replace('_', '-'), source, period, placements))

    team = 'resonance_union'
    emblem = f'{team}_sigil'
    document['themes'].append(dict(id=team, name_tr='Rezonans Birliği', name_en='Resonance Union'))
    look = dict(color=SILVER, accent=INK, pattern='interlock', path='M12 2L22 8V16L12 22L2 16V8Z M12 6L6 9V15L12 18L18 15V9Z M10 9H14V15H10Z')
    document['items'].append(make_item(emblem, 'team_emblem_id', 'Rezonans Birliği Arması', 'Resonance Union Emblem',
                                       team, 'team_tournament', TEAM_PERIOD, look))
    document['releases'].append(release('resonance-union', 'team_tournament', TEAM_PERIOD,
                                        [dict(slot=1, cosmetics={'team_emblem_id': emblem})]))

    for week, module in enumerate(('laser', 'shield', 'pulse_cannon'), 47):
        prizes = [dict(slot=position, cosmetics={}, resources=dict(circuit_credits=credits, flux_shards=flux,
                       module_definition_id=module, module_shards=shards))
                  for position, (credits, flux, shards) in enumerate(((1140, 84, 36), (710, 51, 24), (410, 27, 18)), 1)]
        document['releases'].append(release(f'week-{week}', 'weekly_tournament', f'2027-W{week}', prizes, reward_kind='resource_only'))
    CosmeticReleaseRegistry(document)
    return document


if __name__ == '__main__':
    catalog = read_json(CATALOG)
    if any(theme['id'] == 'resonance_ring' for theme in catalog['themes']):
        raise SystemExit('Season 11 art is already registered')
    write_document(CATALOG, build(catalog))
