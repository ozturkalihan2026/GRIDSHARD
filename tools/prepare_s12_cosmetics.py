"""Author and register Season 12 cosmetic rewards as draft stock."""
from hashlib import sha256

from generate_season_cosmetics import path, svg
from prepare_liveops_calendar import write_document
from prepare_s2_release import read_json
from prepare_s10_cosmetics import CATALOG, DIRECTORY, make_item
from app.cosmetic_releases import CosmeticReleaseRegistry
from app.game.season12_events import SEASON_ID
from app.liveops_calendar import expected_sources, utc


ICE, RED, IVORY, AMBER, INK = '#a9e4ff', '#c54945', '#f9e5c9', '#ffcb75', '#20324b'
BASE = '<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
FRAME = 'M8 39 34 9h60l26 30v50l-26 30H34L8 89z M23 44v40l18 20h46l18-20V44L87 24H41Z'
THEMES = (
    ('reverse_current', 'Ters Akım', 'Reverse Current', 'season_road', ICE,
     path('M37 113H83l21-21M91 15H45L24 36M91 87h13v13M37 41H24V28', 'none', ICE, 4),
     path('M18 168h71l41-90h88m-16-15 16 15-16 15M622 78h-71l-41 90h-88m16-15-16 15 16 15',
          'none', ICE, 5)),
    ('counter_impact', 'Karşı Darbe', 'Counter Impact', 'season_leaderboard', IVORY,
     path('M9 81Q1 44 31 22l10 1-9 15Q17 61 27 90l-5 9Z M119 47q8 37-22 59l-10-1 9-15q15-23 5-52l5-9Z', RED)
     + path('M20 82l5 9m83-45-5-9', 'none', IVORY, 4),
     path('M0 42q72 4 117 51l-18 15Q62 62 0 64z M640 198q-72-4-117-51l18-15q37 46 99 44z', RED)
     + path('M30 52q43 12 68 37m512 99q-43-12-68-37', 'none', IVORY, 4)),
    ('winter_workshop', 'Kış Atölyesi', 'Winter Workshop', 'weekly_tournament', ICE,
     path('M12 34l24-22h56l24 22H92l-7-6H43l-7 6z M12 94h22l9 10h42l9-10h22l-24 24H36Z', ICE)
     + path('M61 94h6l4 13-5 8h-4l-5-8z', AMBER),
     path('M0 20h103l30 30v128l-30 43H0z M640 20H537l-30 30v128l30 43h103z', 'url(#iron)')
     + path('M12 39h83l14 17M628 39h-83l-14 17M11 200h78m462 0h78', 'none', ICE, 3)
     + path('M560 82h22l6 24-10 16h-14l-10-16z', AMBER)),
)


def release(key, source, period, placements, **extra):
    return dict(id='s12-' + key, source=source, period_id=period, status='draft', placements=placements, **extra)


def build(document):
    periods = expected_sources(utc('2027-12-27T00:00:00Z'))
    weekly = [period for source, period in periods if source == 'weekly_tournament']
    team_period, = (period for source, period in periods if source == 'team_tournament')
    for theme, tr, en, source, color, frame, background in THEMES:
        period = weekly[-1] if source == 'weekly_tournament' else SEASON_ID
        document['themes'].append(dict(id=theme, name_tr=tr, name_en=en))
        contents = {}
        for suffix, field, tr_type, en_type, image in (
            ('frame', 'avatar_frame_id', 'Çerçevesi', 'Frame', svg(path(FRAME, 'url(#iron)') + frame)),
            ('background', 'profile_background_id', 'Profil Zemini', 'Profile Background', svg(BASE + background, True)),
        ):
            identity = f'{theme}_{suffix}'
            art = image.encode()
            (DIRECTORY / f'{identity}.svg').write_bytes(art)
            look = dict(color=color, accent=INK, pattern=identity, asset=dict(
                path=f'assets/ui/cosmetics-season-v1/{identity}.svg', sha256=sha256(art).hexdigest()))
            document['items'].append(make_item(identity, field, f'{tr} {tr_type}', f'{en} {en_type}', theme, source, period, look))
            contents[field] = identity
        placements = [dict(slot=40 if source == 'season_road' else 1, cosmetics=contents)]
        if source == 'season_road':
            placements.insert(0, dict(slot=20, cosmetics={}, module_shard_bonus_ope=15))
        document['releases'].append(release(theme.replace('_', '-'), source, period, placements))

    theme = 'polar_circuit'
    source = 'team_tournament'
    document['themes'].append(dict(id=theme, name_tr='Kutup Devresi', name_en='Polar Circuit'))
    contents = {}
    for suffix, field, tr, en, color in (
        ('sigil', 'team_emblem_id', 'Arması', 'Emblem', ICE),
        ('team_frame', 'team_frame_id', 'Takım Çerçevesi', 'Team Frame', '#6d819a'),
        ('team_name', 'team_name_color_id', 'İsim Rengi', 'Name Color', '#b4e7f8'),
    ):
        identity = f'{theme}_{suffix}'
        look = dict(color=color, accent=INK, pattern=theme)
        if field == 'team_emblem_id':
            look['path'] = 'M12 1l10 5v12l-10 5-10-5V6z M12 5 6 8v8l6 3 6-3V8z M12 8l4 2v4l-4 2-4-2v-4z'
        document['items'].append(make_item(identity, field, f'Kutup Devresi {tr}', f'Polar Circuit {en}', theme,
                                           source, team_period, look))
        contents[field] = identity
    document['releases'].append(release('polar-circuit', source, team_period, [dict(slot=1, cosmetics=contents)]))
    for period, module in zip(weekly[:3], ('laser', 'shield', 'pulse_cannon')):
        prizes = [dict(slot=position, cosmetics={}, resources=dict(circuit_credits=credits, flux_shards=flux,
                       module_definition_id=module, module_shards=shards))
                  for position, (credits, flux, shards) in enumerate(((1140, 84, 36), (710, 51, 24), (410, 27, 18)), 1)]
        document['releases'].append(release(period.lower(), 'weekly_tournament', period, prizes, reward_kind='resource_only'))
    CosmeticReleaseRegistry(document)
    return document


if __name__ == '__main__':
    catalog = read_json(CATALOG)
    if any(theme['id'] == 'reverse_current' for theme in catalog['themes']):
        raise SystemExit('Season 12 art is already registered')
    write_document(CATALOG, build(catalog))
