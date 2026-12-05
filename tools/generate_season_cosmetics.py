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


def ceramic_bastion_frame():
    return svg(path('M9 51 20 41H29V90L41 105H87L99 90V41H108L119 51V94L99 119H29L9 94Z','url(#slate)')
        +path('M10 46 17 24 27 17H49L56 26 49 41H32L23 50Z','url(#iron)')
        +path('M52 24 59 10H88L99 23 88 38H67Z','url(#iron)')
        +path('M91 39 104 26 113 35 118 53 104 60 98 51Z','url(#iron)')
        +path('M27 106H47L51 115H77L84 104H101L95 115 84 124H40Z','url(#gold)')+rivet(21,65)+rivet(107,74))


def ceramic_bastion_background():
    return svg('<rect width="640" height="240" rx="19" fill="url(#ground)"/>'
        +path('M0 0H154L169 13 153 43 32 48 0 28Z','url(#iron)')
        +path('M170 0H299L309 12 280 34 174 34 160 23Z','url(#iron)')
        +path('M477 0H640V25L602 49 525 42 468 13Z','url(#iron)')
        +path('M0 205 45 188 140 196 160 230 145 240H0Z M640 208 599 190 479 198 463 227 475 240H640Z','url(#iron)')
        +path('M167 221H229L250 234H450L464 240H158Z','url(#gold)')+rivet(39,25,5)+rivet(610,219,5),True)


def cable_arch_frame():
    return svg(path('M7 108V47C7 22 23 9 49 9H79C105 9 121 22 121 47V108H99V53C99 34 92 30 77 30H51C36 30 29 34 29 53V108Z','url(#slate)')
        +path('M15 91V46C15 20 36 15 49 15H79C98 15 113 24 113 46V91','none','#65bcb9',7)
        +path('M24 87V46C24 27 38 23 49 23H79C99 23 104 33 104 46V87','none','#dda675',5)
        +path('M8 91H32V113L23 120H8Z M96 91H120V120H105L96 113Z','url(#iron)')
        +path('M19 109H31L37 116H91L97 109H109L101 123H27Z','url(#copper)')+rivet(18,103)+rivet(109,103))


def cable_arch_background():
    return svg('<rect width="640" height="240" rx="19" fill="url(#ground)"/>'
        +path('M-20 135C47 134 57 16 139 16H269 M388 222H505C567 222 572 101 660 101','none','#051724',31)
        +path('M-20 135C47 134 57 16 139 16H269 M388 222H505C567 222 572 101 660 101','none','#66adae',19)
        +path('M-20 130C47 130 57 10 139 10H269 M388 216H503C565 216 572 95 660 95','none','#c69270',5)
        +path('M240 0H287V31H247L237 23Z M359 213H404V240H359Z','url(#iron)')+rivet(251,15,5)+rivet(388,227,5),True)


def crystal_clamp_frame():
    return svg(path('M6 32 29 13 51 10 43 24 25 38 20 68 31 89 48 104 52 121 27 110 7 88Z','url(#iron)')
        +path('M122 32 99 13 77 10 85 24 103 38 108 68 97 89 80 104 76 121 101 110 121 88Z','url(#iron)')
        +path('M4 66 18 48 25 64 19 82 9 89Z M103 63 119 47 126 63 121 82 110 91Z','url(#enamel)',width=2)
        +path('M41 107 65 97 90 109 73 123H54Z','url(#gold)')+path('M65 99 75 111 65 121 55 111Z','#adf3ee',width=2))


def crystal_clamp_background():
    return svg('<rect width="640" height="240" rx="19" fill="url(#ground)"/>'
        +path('M0 0H113L147 41 96 91 37 94 0 69Z M640 240H493L460 200 521 154 591 147 640 188Z','url(#iron)',width=4)
        +path('M11 22 81 5 121 46 76 90 33 70Z M617 222 554 234 496 201 545 163 590 170Z','url(#enamel)',width=3)
        +path('M81 5 84 52 33 70 11 22Z M554 234 559 197 617 222Z','#9be6e2',width=2)
        +path('M84 52 121 46 76 90 33 70Z M559 197 545 163 590 170 617 222Z','#2e827d',width=2),True)


def relay_crown_frame():
    return svg(path('M8 31 27 12H45L42 24H86L83 12H101L120 31V93L100 117H28L8 93Z M24 38V88L36 103H92L104 88V38L92 29H36Z',
                    'url(#iron)') + path('M36 18 48 6 61 16 78 6 92 18 84 31H44Z','url(#gold)')
        + path('M12 47 25 38V57L12 64Z M103 38 116 47V64L103 57Z','url(#enamel)') + rivet(64,21))


def relay_crown_background():
    return svg('<rect width="640" height="240" rx="18" fill="url(#ground)"/>'
        + path('M0 0H105L139 23 112 53H59L38 34H0Z M640 0H535L501 23 528 53H581L602 34H640Z','url(#gold)')
        + path('M2 141 30 121 66 133 91 117 112 137 99 161 74 172 39 155 0 178Z M638 141 610 121 574 133 549 117 528 137 541 161 566 172 601 155 640 178Z','url(#enamel)')
        + path('M0 219H129L157 229H483L509 219H640V240H0Z','url(#iron)'),True)


def coil_spine_frame():
    return svg(path('M6 92V30L27 11H101L122 30V92L102 119H26Z M25 38V86L36 102H92L103 86V38L91 27H37Z','url(#slate)')
        + path('M9 37C45 35 5 59 18 68S31 85 10 95 M119 37C83 35 123 59 110 68S97 85 118 95','none','#db9d70',8)
        + path('M33 12H95L86 24H42Z M41 105H87L95 117H33Z','url(#copper)') + rivet(35,109) + rivet(94,15))


def coil_spine_background():
    return svg('<rect width="640" height="240" rx="20" fill="url(#ground)"/>'
        + path('M-14 22C145 2 145 122 56 120S-17 222 160 209 M654 22C495 2 495 122 584 120S657 222 480 209','none','#080f1f',36)
        + path('M-14 22C145 2 145 122 56 120S-17 222 160 209 M654 22C495 2 495 122 584 120S657 222 480 209','none','#b4755f',18)
        + path('M132 192H184V231H142L129 218Z M508 192H456V231H498L511 218Z','url(#iron)'),True)


def storm_latch_frame():
    return svg(path('M11 18 44 8 52 20 31 32 23 50 11 44Z M117 18 84 8 76 20 97 32 105 50 117 44Z','url(#iron)')
        + path('M5 47 24 53 24 89 45 107 38 124 17 113 6 90Z M123 47 104 53 104 89 83 107 90 124 111 113 122 90Z','url(#slate)')
        + path('M26 51 33 37 39 39 34 58 25 70Z M102 51 95 37 89 39 94 58 103 70Z','url(#enamel)')
        + path('M42 113 61 102 82 112 77 123 52 124Z','url(#gold)') + rivet(63,113))


def storm_latch_background():
    return svg('<rect width="640" height="240" rx="19" fill="url(#ground)"/>'
        + path('M0 4H79L114 39 92 78 116 107 69 136 86 163 46 182 55 211H0Z M640 4H561L526 39 548 78 524 107 571 136 554 163 594 182 585 211H640Z','url(#slate)')
        + path('M29 11 83 54 62 95 91 109 44 137 61 162 22 186 30 223 M611 11 557 54 578 95 549 109 596 137 579 162 618 186 610 223','none','#82dacc',9)
        + path('M0 211H96L118 230H522L544 211H640V240H0Z','url(#iron)'),True)


def mirror_hinge_frame():
    return svg(path('M8 20H45L53 30L29 39L18 57H8Z M120 20H83L75 30L99 39L110 57H120Z','url(#iron)')
        + path('M9 64L25 54L32 62L25 82L42 107L63 119L53 125L23 111L9 88Z M119 64L103 54L96 62L103 82L86 107L65 119L75 125L105 111L119 88Z','url(#enamel)')
        + path('M52 19L64 11L76 19L64 28Z M55 109L64 104L73 109L64 115Z','#bdc8fd') + rivet(20,35) + rivet(108,35))


def mirror_hinge_background():
    return svg('<rect width="640" height="240" rx="19" fill="url(#ground)"/>'
        + path('M0 8L153 36L216 104L163 132L81 88L0 73Z M640 8L487 36L424 104L477 132L559 88L640 73Z','url(#iron)')
        + path('M0 152L119 138L186 167L218 223H0Z M640 152L521 138L454 167L422 223H640Z','url(#enamel)')
        + path('M230 192L320 130L410 192L320 228Z','none','#8f9cd7',6),True)


def quartz_iris_frame():
    return svg(path('M32 7L63 2L99 9L117 31L105 39L89 22L64 18L39 23L21 46L10 38Z','url(#slate)')
        + path('M16 53L31 41L38 47L28 60L23 84L44 113L36 125L14 104L7 78Z M112 51L98 41L90 49L104 62L108 83L85 113L92 125L114 105L122 78Z','url(#copper)')
        + path('M43 111L57 98L65 102L72 98L85 111L75 125H50Z','url(#iron)') + rivet(38,17) + rivet(94,19))


def quartz_iris_background():
    return svg('<rect width="640" height="240" rx="19" fill="url(#ground)"/>'
        + path('M0 23H99L155 54L122 103L50 130L0 112Z M640 23H541L485 54L518 103L590 130L640 112Z','url(#copper)')
        + path('M0 139L82 143L146 177L204 184L247 218H0Z M640 139L558 143L494 177L436 184L393 218H640Z','url(#slate)')
        + path('M73 200L91 170L112 185L129 213L113 229H88Z M567 200L549 170L528 185L511 213L527 229H552Z','#e3aeb3'),True)


def signal_bridge_frame():
    return svg(path('M4 92L17 94L23 111H105L111 94L124 92L122 116L113 125H15L6 116Z','url(#slate)')
        + path('M7 26L22 14H44L48 26L29 33L27 79L15 89L9 69Z M121 26L106 14H84L80 26L99 33L101 79L113 89L119 69Z','url(#gold)')
        + path('M43 13L55 6H74L86 13L77 23H51Z M35 105L42 96H86L93 105Z','url(#iron)')
        + path('M19 40V66 M109 40V66','none','#b5ed9c',5) + rivet(51,117) + rivet(77,117))


def signal_bridge_background():
    return svg('<rect width="640" height="240" rx="19" fill="url(#ground)"/>'
        + path('M0 215H84L122 177H183L216 216H424L457 177H518L556 215H640V240H0Z','url(#iron)')
        + path('M28 161V63L53 38H119L149 68V100L119 124H75V164Z M612 161V63L587 38H521L491 68V100L521 124H565V164Z','url(#gold)')
        + path('M48 148V87L76 59H109 M592 148V87L564 59H531 M138 212H196 M444 212H502','none','#b5ed9c',8),True)


ART = {f.__name__: f for f in (magnetic_bridge_frame, magnetic_bridge_background,
    copper_weave_frame, copper_weave_background, broken_ring_frame, broken_ring_background,
    reactor_shutter_frame, reactor_shutter_background, prism_cradle_frame, prism_cradle_background,
    turbine_gear_frame, turbine_gear_background, ceramic_bastion_frame, ceramic_bastion_background,
    cable_arch_frame, cable_arch_background, crystal_clamp_frame, crystal_clamp_background,
    relay_crown_frame, relay_crown_background, coil_spine_frame, coil_spine_background, storm_latch_frame, storm_latch_background,
    mirror_hinge_frame, mirror_hinge_background, quartz_iris_frame, quartz_iris_background, signal_bridge_frame, signal_bridge_background)}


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
