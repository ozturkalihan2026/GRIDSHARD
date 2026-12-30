"""Render the low twin-rail Countershot chassis and its four mechanical cues."""
from math import cos, pi, sin
from pathlib import Path
import struct
import wave

from PIL import Image, ImageDraw

from combat_sfx_theme_v21 import RATE, finish, grain, pulse, sweep
from pack_recovery_beacon_atlas import ROOT, pack


CELL = 512
MESH = []


def bevel(x, y, z, length, width, height, color, edge=.09):
    """Chamfered Armor plates with an inset top and visible fastening edges."""
    lx, ly = length / 2, width / 2
    chamfer = min(lx * .45, ly * .45, edge)
    corners = ((-lx+chamfer,-ly),(lx-chamfer,-ly),(lx,-ly+chamfer),(lx,ly-chamfer),
               (lx-chamfer,ly),(-lx+chamfer,ly),(-lx,ly-chamfer),(-lx,-ly+chamfer))
    lower = [(x+a,y+b,z) for a,b in corners]
    rim = [(x+a,y+b,z+height*.73) for a,b in corners]
    top = [(x+a*.92,y+b*.86,z+height) for a,b in corners]
    def shade(scale):
        return tuple(min(255, round(c*scale)) for c in color)
    for index in range(len(corners)):
        following = (index + 1) % len(corners)
        tint = (.72, .62, .52, .55, .81, .92, .97, .87)[index]
        MESH.append(([lower[index], lower[following], rim[following], rim[index]], shade(tint)))
        MESH.append(([rim[index], rim[following], top[following], top[index]], shade(tint * 1.24)))
    MESH.append((top, shade(1.06)))


def chassis():
    bevel(0,0,0,2.03,1.98,.20,(51,63,77),.28)
    bevel(-.09,0,.20,1.81,1.60,.22,(89,103,116),.24)
    bevel(-.28,0,.41,1.31,1.43,.44,(135,65,57),.22)
    bevel(-.48,0,.83,1.05,1.09,.18,(186,83,67),.24)
    for y in (-.43,.43):
        bevel(.18,y,.68,1.76,.33,.25,(79,86,96),.09)
        bevel(.48,y,.76,1.13,.25,.14,(191,193,183),.06)
        bevel(.94,y,.64,.31,.37,.33,(59,67,78),.07)
    bevel(1.115,0,.65,.16,.91,.36,(49,55,66))
    bevel(1.204,0,.73,.025,.42,.17,(25,27,33),.025)
    for x in (-.69,-.40,-.11):
        for y in (-.61,.61):
            bevel(x,y,.845,.19,.12,.066,(220,155,97),.035)
    for x in (-.75,.70):
        for y in (-.79,.79):
            bevel(x,y,.39,.17,.12,.064,(177,183,182),.035)
    bevel(-.97,0,.47,.16,.58,.29,(66,78,94))


def render():
    chassis()
    atlas = Image.new('RGBA', (CELL * 4, CELL * 4))
    ready_atlas = Image.new('RGBA', atlas.size)
    chassis_faces = MESH.copy()
    MESH.clear()
    bevel(.18,0,.70,1.07,.22,.19,(146,87,55))
    bevel(.18,0,.89,.56,.13,.06,(232,176,116),.025)
    resting_piston = MESH.copy()
    MESH.clear()
    bevel(.16,0,.72,.89,.27,.23,(193,112,67))
    bevel(.45,0,.935,.55,.18,.07,(255,211,135),.025)
    extended_piston = MESH.copy()
    MESH.clear()
    emitters = []
    for index in range(16):
        angle = index * pi / 8
        c, s = cos(angle), sin(angle)
        def axes(point):
            x, y, z = point
            return x*c-y*s, x*s+y*c, z
        def project(point):
            x,y,z = axes(point)
            return 256+170*x, 329+109*y-163*z
        for sheet, piston in ((atlas, resting_piston), (ready_atlas, extended_piston)):
            faces = []
            for vertices, color in (*chassis_faces, *piston):
                points = list(map(project, vertices))
                area = sum(a*d-b*c for (a,b),(c,d) in zip(points, points[1:] + points[:1]))
                if area <= 0:
                    continue
                depth = sum(axes(point)[1]*.83+point[2]*.56 for point in vertices)/len(vertices)
                faces.append((depth, points, color))
            tile = Image.new('RGBA', (CELL, CELL))
            draw = ImageDraw.Draw(tile)
            for _, points, color in sorted(faces, key=lambda face: face[0]):
                draw.polygon(points, fill=(*color,255), outline=(38,43,52,255), width=2)
            sheet.paste(tile, (index % 4 * CELL, index // 4 * CELL))
        emitters.append(tuple(value / CELL for value in project((1.22,0,.82))))
    source = ROOT / 'native-assets/module-atlases/countershot-cannon.png'
    atlas.save(source, optimize=True)
    pack(source, module_id='countershot_cannon', muzzle_points=emitters, icon_heading='y01', ready_art=ready_atlas,
         asset_folder='countershot-cannon', trial=True, frame_size=384,
         socket_fit={'left': .01, 'top': .055, 'size': .98},
         generator=Path(__file__).name)


def audio():
    directory = ROOT / 'client/assets/audio'
    for cue, duration, frequency in (
        ('charge-1', .13, 750), ('charge-2', .13, 910), ('ready', .22, 1050),
        ('normal', .20, 530), ('release', .31, 350),
    ):
        shot = cue in {'normal', 'release'}
        samples = []
        for index, (low, air) in enumerate(grain(f'countershot-{cue}', round(RATE * duration))):
            t = index / RATE
            impact = .78*sweep(t, 0, duration, frequency, frequency*.35) + .34*air + (.56 if shot else .18)*low
            value = impact * pulse(t, 0, duration, .003, 4)
            if cue in {'ready', 'release'}:
                value += .44*sweep(t,.052,.13,frequency*1.4,frequency*.66)*pulse(t,.052,.13,.003,4)
            samples.append(value)
        samples = finish(samples, rms=.14 if shot else .10, peak=.69 if cue == 'release' else .54)
        stem = f'countershot_cannon-{cue}'
        path = directory / 'candidates-v1' / f'{stem}.wav'
        with wave.open(str(path), 'wb') as stream:
            stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            stream.writeframes(struct.pack(f'<{len(samples)}h', *(round(sample * 32767) for sample in samples)))


if __name__ == '__main__':
    render()
    audio()
