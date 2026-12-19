"""Author the Season 10 reward motifs and their finite draft placements."""
from hashlib import sha256
from pathlib import Path

from generate_season_cosmetics import path, rivet, svg
from prepare_liveops_calendar import ROOT, write_document
from prepare_s2_release import read_json
from app.cosmetic_releases import CosmeticReleaseRegistry


DIRECTORY = ROOT / 'client/assets/ui/cosmetics-season-v1'
CATALOG = ROOT / 'server/data/cosmetic_releases_v1.json'
SEASON = 'gridshard_2027_10_18'
TEAM_PERIOD = '2027-10-18'
BLUE = '#86c5ec'
COBALT = '#2764a0'
INK = '#142d4b'


def steel_bond_frame():
    return svg(path('M13 34 31 16H97L115 34V95L97 113H31L13 95Z M25 40V89L37 101H91L103 89V40L91 28H37Z', 'url(#slate)')
               + path('M7 39 20 25 36 30 31 43 21 47V81L31 85 36 98 20 103 7 89Z M121 39 108 25 92 30 97 43 107 47V81L97 85 92 98 108 103 121 89Z', 'url(#iron)')
               + path('M11 48H23V56H11Z M11 72H23V80H11Z M105 48H117V56H105Z M105 72H117V80H105Z', BLUE, width=2)
               + rivet(29, 29) + rivet(99, 99))


def steel_bond_background():
    return svg('<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
               + path('M0 31H61L96 66V170L68 210H0V186H52L66 166V77L48 57H0Z M640 31H579L544 66V170L572 210H640V186H588L574 166V77L592 57H640Z', 'url(#iron)', width=4)
               + path('M51 81H75V112H51Z M51 130H75V161H51Z M565 81H589V112H565Z M565 130H589V161H565Z', COBALT, width=3)
               + path('M0 230H128L146 238H494L512 230H640', 'none', BLUE, 4), True)


def brace_crown_frame():
    return svg(path('M9 40 24 20 39 23 49 7 64 18 79 7 89 23 104 20 119 40 105 45 94 34H34L23 45Z', 'url(#iron)')
               + path('M9 48H23V88L43 106H85L105 88V48H119V94L90 119H38L9 94Z', 'url(#slate)')
               + path('M22 88 53 112H40L15 94Z M106 88 75 112H88L113 94Z', BLUE, width=2)
               + path('M31 26H42L52 12 61 24H67L76 12 86 26H97L92 32H36Z', '#e4eef9', width=2)
               + rivet(64, 111))


def brace_crown_background():
    return svg('<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
               + path('M0 0H187L147 50H0Z M640 0H453L493 50H640Z', 'url(#slate)')
               + path('M20 17H50L118 83 83 89Z M67 13H95L151 77 126 80Z M104 12H131L182 69 158 72Z M620 17H590L522 83 557 89Z M573 13H545L489 77 514 80Z M536 12H509L458 69 482 72Z', 'url(#iron)')
               + path('M0 202H74L112 225H528L566 202H640V240H0Z', 'url(#slate)'), True)


def bulwark_line_frame():
    return svg(path('M12 26V91L33 112H95L116 91V26L100 15H28Z M23 32V86L38 101H90L105 86V32L96 26H32Z', 'url(#slate)')
               + path('M5 17 20 7H108L123 17V33H5Z M9 85H28L42 103H86L100 85H119V98L98 121H30L9 98Z', 'url(#iron)')
               + path('M16 23H112M20 90H27L41 111H87L101 90H108', 'none', BLUE, 4)
               + path('M48 13H80L76 22H52Z', COBALT, width=2))


def bulwark_line_background():
    return svg('<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
               + path('M0 22H111L149 47H491L529 22H640V47H529L495 73H145L111 47H0Z', 'url(#iron)', width=4)
               + path('M0 179H93L139 202H501L547 179H640V225H547L509 240H131L93 225H0Z', 'url(#slate)')
               + path('M0 208H88L136 229H504L552 208H640', 'none', BLUE, 4), True)


ART = {render.__name__: render for render in (
    steel_bond_frame, steel_bond_background, brace_crown_frame, brace_crown_background,
    bulwark_line_frame, bulwark_line_background,
)}


def add_items_and_placements(document):
    if any(row['id'] == 'steel_bond' for row in document['themes']):
        raise ValueError('Season 10 stock already exists')
    pairs = (
        ('steel_bond', 'Çelik Bağ', 'Steel Bond', 'season_road', SEASON),
        ('brace_crown', 'Payanda Tacı', 'Brace Crown', 'season_leaderboard', SEASON),
        ('bulwark_line', 'Siper Çizgisi', 'Bulwark Line', 'weekly_tournament', '2027-W45'),
    )
    for theme, tr, en, source, period in pairs:
        document['themes'].append(dict(id=theme, name_tr=tr, name_en=en))
        contents = {}
        for suffix, field, tr_type, en_type in (
            ('frame', 'avatar_frame_id', 'Çerçevesi', 'Frame'),
            ('background', 'profile_background_id', 'Profil Zemini', 'Profile Background'),
        ):
            identity = f'{theme}_{suffix}'
            art = ART[identity]().encode()
            (DIRECTORY / f'{identity}.svg').write_bytes(art)
            item = make_item(identity, field, f'{tr} {tr_type}', f'{en} {en_type}', theme, source, period,
                             dict(color=BLUE, accent=INK, pattern=identity,
                                  asset=dict(path=f'assets/ui/cosmetics-season-v1/{identity}.svg',
                                             sha256=sha256(art).hexdigest())))
            document['items'].append(item)
            contents[field] = identity
        placements = [{'slot': 40 if source == 'season_road' else 1, 'cosmetics': contents}]
        if source == 'season_road':
            placements.insert(0, {'slot': 20, 'cosmetics': {}, 'currency_bonus': {'circuit_credits': 120}})
        document['releases'].append(make_release(theme, source, period, placements))

    theme = 'linked_shields'
    document['themes'].append(dict(id=theme, name_tr='Bağlı Kalkanlar', name_en='Linked Shields'))
    contents = {}
    emblem = ('M2 5L6 2H10L14 5V9H11V7L9 5H7L5 7V10L7 13H9V16H6L2 12Z '
              'M22 19L18 22H14L10 19V15H13V17L15 19H17L19 17V14L17 11H15V8H18L22 12Z M9 10H15V14H9Z')
    for suffix, field, tr, en, color, accent in (
        ('sigil', 'team_emblem_id', 'Arması', 'Emblem', '#a5d7f0', '#204872'),
        ('team_frame', 'team_frame_id', 'Takım Çerçevesi', 'Team Frame', '#6fadd6', '#244966'),
        ('team_name', 'team_name_color_id', 'İsim Rengi', 'Name Color', '#c1d6e9', '#395473'),
    ):
        identity = f'{theme}_{suffix}'
        look = dict(color=color, accent=accent, pattern=theme)
        if suffix == 'sigil':
            look['path'] = emblem
        document['items'].append(make_item(identity, field, f'Bağlı Kalkanlar {tr}', f'Linked Shields {en}',
                                           theme, 'team_tournament', TEAM_PERIOD, look))
        contents[field] = identity
    document['releases'].append(make_release(theme, 'team_tournament', TEAM_PERIOD, [{'slot': 1, 'cosmetics': contents}]))

    for index, module in enumerate(('laser', 'shield', 'pulse_cannon'), 1):
        placements = [dict(slot=place, cosmetics={}, resources=dict(circuit_credits=credits, flux_shards=flux,
                      module_definition_id=module, module_shards=shards))
                      for place, (credits, flux, shards) in enumerate(((1140, 84, 36), (710, 51, 24), (410, 27, 18)), 1)]
        release = make_release(f'week-{index}', 'weekly_tournament', f'2027-W{41 + index}', placements)
        document['releases'].append({**release, 'reward_kind': 'resource_only'})


def make_item(identity, field, tr, en, theme, source, period, look):
    return dict(id=identity, field=field, name_tr=tr, name_en=en, theme=theme, design_id=identity + '_v1',
                status='approved', planned_period=[source, period], inventory_pool='competition', look=look)


def make_release(identity, source, period, placements):
    return dict(id='s10-' + identity.replace('_', '-'), source=source, period_id=period,
                status='draft', placements=placements)


if __name__ == '__main__':
    catalog = read_json(CATALOG)
    add_items_and_placements(catalog)
    CosmeticReleaseRegistry(catalog)
    write_document(CATALOG, catalog)
