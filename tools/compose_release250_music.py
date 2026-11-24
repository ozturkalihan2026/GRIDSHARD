"""Original 2.5 compositions; reuse instruments, never the earlier song scores.

Menu: 52 bars /97.5 BPM /128s, keeps the existing phase-aligned pool grid.
Battle: 16 bars /128 BPM /30s, same seven synchronized layer/PCM budget.
No network, samples, third-party recording or global gain changes.
"""
from array import array
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import argparse
import json
import sys

import menu_playlist_synth as s
from generate_combat_playlist_audio import Grid, Stem, IDS, STEM_RMS, metrics, write

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT/'client/assets/audio'
# Distinct scores: Fmaj9 / Cadd9/E / Am7 / Gsus2, versus Em / C / G / D.
MENU_CHORDS=((53,57,60,67),(52,55,60,62),(45,52,55,60),(43,50,57,62))
BATTLE_ROOTS=(40,40,48,48,43,43,38,38,40,48,43,38,48,43,38,38)
MENU_A=((0,1.5,72),(1.5,.5,76),(2,1,79),(4,1,81),(5,1,79),(6,2,74))
MENU_B=((0,.75,79),(.75,.75,84),(1.5,1.5,83),(3,1,79),(4,2,76),(6,1,74),(7,1,72))
BATTLE_HOOK=(0,7,10,7,3,7,12,10)

@lru_cache(maxsize=128)
def bass(note,gate):return tuple(s.bass_note(note,gate,bright=5))
@lru_cache(maxsize=128)
def pluck(note,ms):return tuple(s.glass_pluck(note,ms))

def menu_layers():
    grid=Grid(97.5,52)
    pad,low,arp,lead,drums=[Stem(grid) for _ in range(5)]
    for bar in range(52):
        chord=MENU_CHORDS[(bar//2)%4]
        # A (8–19), quieter bridge (20–27), developed B (28–43), return/outro.
        density=.48 if bar<8 or 20<=bar<28 or bar>=48 else .85
        l,r=s.pad_chord(chord,grid.at(4),1500,100+bar%4)
        pad.add(l,bar*4,.24*density,pan=-.3,room=.16)
        pad.add(r,bar*4,.24*density,pan=.3,room=.16)
        low.add(bass(chord[0]-12,grid.at(2.8)),bar*4,.4*density)
        if bar>=4 and not 20<=bar<24:
            for step in range(0,8,2 if bar<8 or bar>=44 else 1):
                note=chord[(step+bar//4)%4]+12
                arp.add(pluck(note,440),bar*4+step*.5,.15*density,pan=(-.35 if step%2 else .35),echo=.18)
        if bar%4 in (0,2) and (8<=bar<20 or 28<=bar<44):
            phrase=MENU_A if bar<20 or bar>=40 else MENU_B
            for beat,duration,note in phrase:
                lead.add(pluck(note,round(duration*60000/97.5)),bar*4+beat,.34,pan=.08,echo=.22,room=.12)
        if 8<=bar<20 or 28<=bar<48:
            kick=s.make_kick(.22,19,.018,.09,1.4,.15,.002)
            for beat in (0,2.5):drums.add(kick,bar*4+beat,.22)
            if bar%2:drums.add(s.make_hat(42,.03,4300),bar*4+3,.07,pan=.25)
    return [('horizon_pad',pad),('horizon_bass',low),('horizon_pluck',arp),('horizon_melody',lead),('horizon_rhythm',drums)]

def battle_layer(name):
    grid=Grid(128)
    out=Stem(grid)
    for bar,root in enumerate(BATTLE_ROOTS):
        # C/G/D roots are major; E is minor. Different harmonic/rhythmic score
        # from the previous D-minor battle family, not a pitch-shifted old WAV.
        third=3 if root==40 else 4
        chord=(root+12,root+12+third,root+19)
        start=bar*4
        if name=='sub':
            for b in (0,2.5):out.add(bass(root-12,grid.at(1.35)),start+b,.5)
        elif name=='pulse':
            for index,b in enumerate((0,.75,1.5,2.5,3.25)):
                out.add(bass(root+(12 if index==3 else 0),grid.at(.22)),start+b,.32)
        elif name=='percussion':
            sparse=bar in (6,7,14)
            for b in ((0,2.5) if sparse else (0,1.75,2.5,3.5)):
                out.add(s.make_kick(.25,16,.018,.075,1.7,.18,.002),start+b,.65)
            for b in (1,3):out.add(s.make_metal_snare(29),start+b,.23,room=.10)
            for step in range(0,16,4 if sparse else 2):out.add(s.make_hat(84+step%3,.025,4600),start+step/4,.10,pan=.2)
        elif name=='ostinato':
            if bar not in (6,7):
                for step in range(8):out.add(pluck(chord[step%3],230),start+step*.5,.18,pan=(-.25 if step%2 else .25))
        elif name=='shards':
            if bar in (1,3,9,11,15):
                for step,offset in enumerate(BATTLE_HOOK):
                    out.add(pluck(64+offset,310),start+step*.5,.22,echo=.12)
        elif name=='dissonance':
            for b in (0,2):out.add(pluck(root+25 if bar%4==3 else root+26,400),start+b,.14,pan=-.2,echo=.14)
        elif name=='pressure':
            for b in (0,.75,2,2.75):out.add(bass(root,grid.at(.18)),start+b,.28)
    return out

def sum_stems(parts, gains):
    return tuple(array('f',(sum(side[i]*gain for side,gain in zip(sides,gains)) for i in range(len(sides[0]))))
        for sides in zip(*parts))

def render(output,stems):
    output.mkdir(parents=True,exist_ok=True);stems.mkdir(parents=True,exist_ok=True)
    report={'schema_version':1,'status':'listening_candidate','license':'Original project-authored score and procedural instruments; no external samples',
        'menu':{'title':'Devrenin Ufku','bpm':97.5,'bars':52,'seconds':128},
        'battle':{'title':'Akımın Nabzı','bpm':128,'bars':16,'seconds':30},'files':{}}
    def save(path,sides):
        write(path,sides);report['files'][path.relative_to(ROOT).as_posix()]={**metrics(sides),'sha256':sha256(path.read_bytes()).hexdigest(),'bytes':path.stat().st_size}
    menu=[]
    for name,stem in menu_layers():
        sides=stem.finish(-28,-10);menu.append(sides);save(stems/(name+'.wav'),sides)
    mixed=sum_stems(menu,[1]*len(menu))
    # Shared normalization preserves relative stems and reserves mix headroom.
    peak=max(abs(x) for side in mixed for x in side)
    scale=min(1,.45/max(peak,1e-10))
    save(output/'menu_v250_devrenin_ufku.wav',tuple(array('f',(v*scale for v in side)) for side in mixed))
    battle=[]
    for i,(name,level) in enumerate(zip(IDS,STEM_RMS),1):
        sides=battle_layer(name).finish(level)
        battle.append(sides);save(output/f'battle_v250_{i:02d}_{name}.wav',sides)
    # Exact existing runtime gains and four fallback states. No master changes.
    mixes=((.45,.22,.12,0,0,0,0),(.42,.42,.40,.32,.16,.06,0),(.42,.50,.48,.40,.28,.20,.14),(.40,.52,.52,.42,.36,.32,.34))
    for name,gains in zip(('intro','main','pressure','critical'),mixes):save(output/f'battle_{name}_v250.wav',sum_stems(battle,gains))
    (output/'release250-music-source.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output-dir',type=Path,default=OUTPUT)
    p.add_argument('--stems-dir',type=Path,default=ROOT/'qa_reports/audio250-stems')
    args=p.parse_args();render(args.output_dir,args.stems_dir)
