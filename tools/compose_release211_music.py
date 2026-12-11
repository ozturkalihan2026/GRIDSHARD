"""Render the original Bakır Şafak score at its native 48 kHz clock."""

from array import array
from functools import lru_cache
from hashlib import sha256
import json
from math import exp, sin, tau
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import wave

from audio_lufs_scan import scan_asset
from encode_mobile_audio import resolve_ffmpeg
from generate_combat_playlist_audio import Grid, Stem
from menu_playlist_synth import midi_frequency


OUTPUT = Path(__file__).resolve().parents[1] / 'client/assets/audio'
GRID = Grid(bpm=96, bars=48, rate=48_000)
TRACK = 'menu_v2110_bakir_safak.wav'
CHORDS = ((50, 57, 64, 65), (43, 57, 59, 62), (46, 57, 60, 65), (45, 55, 61, 64))
BRIDGE = ((47, 57, 62, 66), (43, 55, 59, 64), (46, 53, 57, 62), (45, 55, 61, 64))
THEME = ((0, .9, 65), (1, .6, 69), (1.75, .9, 76), (3, 1.2, 74))
ANSWER = ((.5, .7, 71), (1.5, .85, 74), (2.5, 1.2, 69))
DEVELOPMENT = ((0, .7, 77), (1, .7, 76), (2.25, .9, 72), (3.25, .7, 69))


@lru_cache(maxsize=96)
def tone(note, beats, voice):
    duration = beats * 60 / GRID.bpm
    frequency = midi_frequency(note)
    attack, release = {'piano': (.007, .37), 'brass': (.11, .32), 'bass': (.025, .24)}[voice]
    samples = array('f')
    for frame in range(round((duration + release) * GRID.rate)):
        t = frame / GRID.rate
        phase = tau * frequency * t
        amplitude = min(1, t / attack, (duration + release - t) / release) ** 2
        if voice == 'piano':
            # A struck tine and a softer body with different decay times.
            signal = (.74 * sin(phase + .9 * exp(-13*t)*sin(2*phase)) * exp(-1.25*t)
                      + .22 * sin(2*phase) * exp(-3.4*t) + .05 * sin(4.01*phase) * exp(-21*t))
        elif voice == 'brass':
            phase += .11 * sin(tau * 4.6 * t)
            signal = .68*sin(phase) + .23*sin(2*phase) + .075*sin(3*phase)
        else:
            signal = .75*sin(phase) + .19*sin(2*phase) + .06*sin(3*phase)
        samples.append(amplitude * signal)
    return samples


def percussion():
    kick, tick = array('f'), array('f')
    rng = Random(96)
    previous = 0
    for i in range(GRID.rate // 6):
        t = i / GRID.rate
        envelope = min(1, t / .004, (1/6 - t) / .012)
        kick.append(.7 * envelope * exp(-29*t) * sin(tau * (57*t + 1.12*(1-exp(-90*t)))))
        current = rng.uniform(-1, 1)
        tick.append(.24 * envelope * exp(-73*t) * (current - previous))
        previous = current
    return kick, tick


def score():
    mix = Stem(GRID)
    for beat, duration, note in THEME:
        mix.add(tone(note, duration, 'piano'), beat, .44, pan=-.10, room=.08)
    kick, tick = percussion()
    for bar in range(2, GRID.bars):
        start = bar * 4
        bridge = 24 <= bar < 32
        rhythmic = 8 <= bar < 24 or 32 <= bar < 44
        chord = (BRIDGE if bridge else CHORDS)[(bar // 2) % 4]
        for index, note in enumerate(chord[1:]):
            mix.add(tone(note, 1.35 if bridge else .8, 'piano'), start + .5 + index*.75,
                    .105 if bridge else .13, pan=(index-1)*.23, room=.09)
        mix.add(tone(chord[0]-12, 2.35, 'bass'), start, .125 if bridge else .23)
        if rhythmic:
            mix.add(kick, start, .14)
            mix.add(tick, start+1.5, .11, pan=-.18)
            mix.add(tick, start+3.5, .09, pan=.20)
        if bar in (4, 8, 16, 32, 40, 44):
            for beat, duration, note in THEME:
                mix.add(tone(note, duration, 'piano'), start+beat, .34, pan=-.10, room=.12)
        if bar in (10, 18, 34, 38):
            for beat, duration, note in ANSWER:
                mix.add(tone(note, duration, 'brass'), start+beat, .16, pan=.20, echo=.11)
        if bar in (12, 20, 36):
            for beat, duration, note in DEVELOPMENT:
                mix.add(tone(note, duration, 'piano'), start+beat, .28, pan=-.10, room=.15)
    return mix.finish(-23, -5)


def render():
    ffmpeg = resolve_ffmpeg(None)
    left, right = score()
    with TemporaryDirectory() as directory:
        raw = Path(directory) / 'mix.wav'
        master = Path(directory) / TRACK
        pcm = array('i', (round(value * (2**31 - 1)) for frame in zip(left, right) for value in frame))
        if sys.byteorder != 'little':
            pcm.byteswap()
        with wave.open(str(raw), 'wb') as writer:
            writer.setparams((2, 4, GRID.rate, GRID.frames, 'NONE', 'not compressed'))
            writer.writeframes(pcm.tobytes())
        mix = scan_asset(ffmpeg, raw)
        if not mix['ok']:
            raise ValueError('Bakır Şafak level scan failed')
        gain = min(-23 - mix['integrated_lufs'], -2 - mix['true_peak_dbfs'])
        subprocess.run([ffmpeg, '-v', 'error', '-i', str(raw), '-af', f'volume={gain}dB',
                        '-c:a', 'pcm_s24le', '-map_metadata', '-1', str(master)], check=True, timeout=60)
        metrics = scan_asset(ffmpeg, master)
        if not metrics['ok'] or abs(metrics['integrated_lufs'] + 23) > .5 or metrics['true_peak_dbfs'] > -1:
            raise ValueError(f'Bakır Şafak level outside target: {metrics}')
        data = master.read_bytes()
    (OUTPUT / TRACK).write_bytes(data)
    report = {'title': 'Bakır Şafak', 'bpm': GRID.bpm, 'time_signature': '4/4', 'bars': GRID.bars,
              'seconds': GRID.frames / GRID.rate, 'sample_rate': GRID.rate, 'bit_depth': 24, 'channels': 2,
              'sha256': sha256(data).hexdigest(), 'integrated_lufs': metrics['integrated_lufs'],
              'true_peak_dbfs': metrics['true_peak_dbfs'], 'source': 'Original synthesized GRIDSHARD score'}
    (OUTPUT / 'release211-music-source.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    render()
