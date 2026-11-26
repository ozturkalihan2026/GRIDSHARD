"""Authored season SVGs in GRIDSHARD's beveled metal and enamel style."""
from pathlib import Path
import argparse
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT/'client/assets/ui/cosmetics-season-v1'


def path(d, fill, stroke='#071a28', width=3):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>'


def rivet(x, y, r=3):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="#f8e2b3" stroke="#694737" stroke-width="2"/>'


def svg(body, background=False):
    w,h = (640,240) if background else (128,128)
    defs = '<defs>'
    for name,colors in dict(iron=('#e1eee4','#85b1b1','#34566b'),
                            copper=('#ffe0b5','#c88760','#693b39'),
                            gold=('#fff0bc','#d7ac62','#826144'),
                            enamel=('#a3e2d2','#439b98','#1c555f'),
                            slate=('#47627a','#253e58','#11273b'),
                            ground=('#1e4257','#102c43','#081a2c')).items():
        defs += f'<linearGradient id="{name}" x1="0" y1="0" x2="0.7" y2="1">'
        defs += ''.join(f'<stop offset="{offset}%" stop-color="{color}"/>' for offset,color in zip((0,42,100),colors))
        defs += '</linearGradient>'
    defs += '</defs>'
    fit = ' preserveAspectRatio="none"' if background else ''
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{fit}>\n{defs}\n{body}\n</svg>\n'


def magnetic_bridge_frame():
    body = path('M12 111V40L28 14H48L37 32H30L25 46V104H40V117H19Z','url(#iron)')
    body += path('M116 111V40L100 14H80L91 32H98L103 46V104H88V117H109Z','url(#iron)')
    body += path('M28 14 38 7H90L100 14 92 29H36Z','url(#slate)')
    body += path('M41 9H87L82 17H46Z','url(#gold)',width=2)
    body += path('M50 17H78L74 34H54Z','url(#enamel)')
    body += path('M55 19H72L69 25H57Z','#d2ffe2',width=0)
    body += path('M20 45H30V88H20Z','url(#enamel)',width=2)
    body += path('M98 45H108V88H98Z','url(#enamel)',width=2)
    body += path('M32 108H48L53 115H75L80 108H96L91 122H37Z','url(#gold)')
    body += path('M15 49V100M111 49V100','#ffffff00','#c8e5d9',2)
    return svg(body+rivet(21,34)+rivet(107,34))


def magnetic_bridge_background():
    body = '<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
    body += path('M0 20H68L102 63V215H68V77L39 49H0Z','url(#iron)',width=5)
    body += path('M640 20H572L538 63V215H572V77L601 49H640Z','url(#iron)',width=5)
    body += path('M0 162 68 105V139L0 197Z','url(#enamel)',width=5)
    body += path('M640 162 572 105V139L640 197Z','url(#enamel)',width=5)
    body += path('M0 208H146L172 226H468L494 208H640V240H0Z','url(#slate)',width=5)
    body += path('M0 208H133L143 215H0Z','url(#gold)',width=2)
    body += path('M640 208H507L497 215H640Z','url(#gold)',width=2)
    body += path('M74 82H93V164H74Z','url(#enamel)',width=3)
    body += path('M547 82H566V164H547Z','url(#enamel)',width=3)
    return svg(body+rivet(52,49,6)+rivet(588,49,6), True)


def copper_weave_frame():
    body = path('M15 29 29 15H99L113 29V99L99 113H29L15 99Z M31 38V90L38 97H90L97 90V38L90 31H38Z','url(#slate)')
    # Four different over/under joints, with broad flat bands and open portrait.
    body += path('M8 24 24 8H51V21H31L21 31V51H8Z','url(#copper)')
    body += path('M77 8H104L120 24V51H107V31L97 21H77Z','url(#gold)')
    body += path('M120 77V104L104 120H77V107H97L107 97V77Z','url(#copper)')
    body += path('M51 120H24L8 104V77H21V97L31 107H51Z','url(#gold)')
    body += path('M17 34 34 17H42L25 34V42H17Z','url(#gold)',width=2)
    body += path('M94 17 111 34V42H103V34L86 17Z','url(#copper)',width=2)
    body += path('M111 94 94 111H86L103 94V86H111Z','url(#gold)',width=2)
    body += path('M34 111 17 94V86H25V94L42 111Z','url(#copper)',width=2)
    body += path('M48 13H80V23H48Z','url(#copper)',width=2)
    body += path('M48 105H80V115H48Z','url(#copper)',width=2)
    return svg(body+rivet(20,20)+rivet(108,108))


def copper_weave_background():
    body = '<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
    body += path('M0 0H92L139 49V82L69 30H0Z','url(#copper)',width=5)
    body += path('M0 68H45L139 153V193L29 100H0Z','url(#gold)',width=5)
    body += path('M0 173 102 73V28L0 126Z','url(#iron)',width=5)
    body += path('M0 240H63L147 158V120L47 211H0Z','url(#copper)',width=5)
    body += path('M640 0H548L501 49V82L571 30H640Z','url(#gold)',width=5)
    body += path('M640 68H595L501 153V193L611 100H640Z','url(#copper)',width=5)
    body += path('M640 173 538 73V28L640 126Z','url(#iron)',width=5)
    body += path('M640 240H577L493 158V120L593 211H640Z','url(#gold)',width=5)
    body += path('M115 0H139V40H115Z','url(#slate)',width=3)
    body += path('M501 200H525V240H501Z','url(#slate)',width=3)
    return svg(body+rivet(65,92,6)+rivet(575,92,6), True)


def broken_ring_frame():
    body = path('M65 5A59 59 0 0 1 113 30L98 42A40 40 0 0 0 66 24L55 17Z','url(#gold)')
    body += path('M123 61A59 59 0 0 1 79 121L73 102A40 40 0 0 0 104 65L114 56Z','url(#iron)')
    body += path('M49 122A59 59 0 0 1 14 29L30 41A40 40 0 0 0 53 103L57 113Z','url(#slate)')
    body += path('M19 34 27 42A42 42 0 0 0 44 100L40 108A52 52 0 0 1 19 34Z','url(#copper)',width=2)
    body += path('M72 12A52 52 0 0 1 103 29L97 31A45 45 0 0 0 73 20Z','#fff0ba',width=0)
    body += path('M116 72A52 52 0 0 1 85 111L82 105A46 46 0 0 0 109 72Z','#bdcfce',width=0)
    body += path('M6 67H23V83H8Z','url(#enamel)',width=2)
    return svg(body+rivet(19,94)+rivet(94,107)+rivet(87,18))


def broken_ring_background():
    body = '<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
    body += path('M0 0H104L135 27 114 51 139 82 94 111 0 79Z','url(#slate)',width=5)
    body += path('M0 0H94L117 23 99 34H0Z','url(#gold)',width=4)
    body += path('M0 146 46 125 92 148 76 172 116 201 89 240H0Z','url(#copper)',width=5)
    body += path('M0 169 35 151 66 166 49 176 82 202 70 216 27 187H0Z','url(#gold)',width=3)
    body += path('M640 52 586 37 541 65 556 101 523 124 544 176 597 191 640 163Z','url(#iron)',width=5)
    body += path('M640 71 589 55 563 72 574 87 593 75 640 89Z','#d6e6da',width=0)
    body += path('M559 121 581 112 608 134 595 163 563 151Z','url(#enamel)',width=4)
    body += path('M130 10 148 16 142 32 124 27Z','url(#copper)',width=3)
    return svg(body+rivet(61,48,6)+rivet(40,219,6)+rivet(609,111,6), True)


def reactor_shutter_frame():
    return svg(path('M9 43 25 17 48 13 42 29 28 38 23 55H9Z M119 43 103 17 80 13 86 29 100 38 105 55H119Z','url(#iron)')
        +path('M9 76H23L29 93 47 102 48 119 23 114 9 92Z M119 76H105L99 93 81 102 80 119 105 114 119 92Z','url(#copper)')
        +path('M45 8H83L75 24H53Z M45 120H83L75 104H53Z','url(#gold)')
        +path('M13 57H25V73H13Z M103 57H115V73H103Z','url(#enamel)',width=2)
        +rivet(22,34)+rivet(106,34)+rivet(22,96)+rivet(106,96))


def reactor_shutter_background():
    return svg('<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
        +path('M0 195 127 166 177 188 158 240H0Z M640 195 513 166 463 188 482 240H640Z','url(#iron)',width=5)
        +path('M164 240 200 197 278 189 320 209 362 189 440 197 476 240Z','url(#slate)',width=5)
        +path('M192 224 269 203 320 218 371 203 448 224 463 240H177Z','url(#gold)',width=2)
        +path('M0 0H97L139 29 111 51 53 27H0Z M640 0H543L501 29 529 51 587 27H640Z','url(#copper)',width=4)
        +rivet(124,192,6)+rivet(516,192,6), True)


def prism_cradle_frame():
    return svg(path('M8 42 35 9H93L120 42V86L93 119H35L8 86Z M23 47V81L42 102H86L105 81V47L85 26H43Z','url(#slate)')
        +path('M14 43 37 14H52L41 25 26 46V79L15 85Z M114 43 91 14H76L87 25 102 46V79L113 85Z','url(#iron)')
        +path('M47 99 54 88H74L84 103 64 123 45 104Z','url(#enamel)')
        +path('M64 94 54 103 64 116 75 103Z','#b7efec',width=1)+rivet(40,18)+rivet(88,18))


def prism_cradle_background():
    return svg('<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
        +path('M78 0H0V240H137L172 198 136 149 146 58Z','url(#slate)',width=5)
        +path('M77 20 141 78 113 189 37 154 20 81Z','url(#enamel)',width=4)
        +path('M77 20 96 91 37 154 20 81Z','#8cd4d2',width=2)
        +path('M96 91 141 78 113 189 37 154Z','#266871',width=2)
        +path('M640 203H516L467 240H640Z M0 204H126L170 240H0Z','url(#iron)',width=5)
        +rivet(568,217,6), True)


def turbine_gear_frame():
    body = path('M46 13 48 5H80L82 13 97 22 106 20 119 42 111 48V80L119 86 106 108 97 106 82 115 80 123H48L46 115 31 106 22 108 9 86 17 80V48L9 42 22 20 31 22Z M32 43V85L45 99H83L96 85V43L83 29H45Z','url(#iron)')
    body += path('M46 13 48 5H80L82 13 76 20H50Z M46 115 48 123H80L82 115 76 108H50Z','url(#gold)',width=2)
    return svg(body+path('M22 43 31 47V80L22 85Z M106 43 97 47V80L106 85Z','url(#slate)',width=2)
        +rivet(31,32)+rivet(97,32)+rivet(31,96)+rivet(97,96))


def turbine_gear_background():
    return svg('<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
        +path('M640 0H545L522 23 490 27 483 47 458 62 471 83 450 111 467 138 459 167 489 181 491 211 524 222 540 240H640Z','url(#iron)',width=5)
        +path('M640 30 562 30 518 61 491 109 500 163 545 207H640Z','url(#slate)',width=5)
        +path('M640 53 593 53 566 105 529 84 511 113 568 144 543 174 579 189 616 139H640Z','url(#gold)',width=4)
        +path('M640 93H603L579 117 606 147H640Z','url(#enamel)',width=4)
        +path('M0 208H115L160 240H0Z','url(#copper)',width=5)+rivet(515,150,6), True)


ART = {f.__name__: f for f in (magnetic_bridge_frame, magnetic_bridge_background,
    copper_weave_frame, copper_weave_background, broken_ring_frame, broken_ring_background,
    reactor_shutter_frame, reactor_shutter_background, prism_cradle_frame, prism_cradle_background,
    turbine_gear_frame, turbine_gear_background)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true'); args = parser.parse_args()
    if args.write:
        DIRECTORY.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, render in ART.items():
        data = render().encode(); target = DIRECTORY/f'{name}.svg'
        if args.write:
            target.write_bytes(data)
        elif not target.is_file() or target.read_bytes() != data:
            raise SystemExit(f'Authored source differs: {name}; review before --write')
        report[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    print(json.dumps(report))


if __name__ == '__main__':
    main()
