"""Render the original Bakır Şafak score at its native 48 kHz clock."""

import argparse
from functools import lru_cache
from hashlib import sha256
import json
from math import tau
from pathlib import Path
from random import Random
import subprocess
from tempfile import TemporaryDirectory
import wave

import numpy as np

from audio_lufs_scan import scan_asset
from bakir_safak_orchestra import Orchestra, SampleBank, smoothstep
from encode_mobile_audio import resolve_ffmpeg
from generate_combat_playlist_audio import Grid
from menu_playlist_synth import midi_frequency


OUTPUT = Path(__file__).resolve().parents[1] / 'client/assets/audio'
GRID = Grid(bpm=100, bars=50, rate=48_000)
TRACK = 'menu_v2110_bakir_safak.wav'

# Bass and right-hand voicings in playing order. Notes are MIDI pitches.
DM = (38, (57, 64, 65))
DM_C = (48, (53, 57, 62, 64))
BB = (46, (53, 57, 60, 62))
GM = (43, (53, 57, 58, 62))
F_A = (45, (53, 57, 60, 64))
CG = (43, (55, 60, 64, 67))
G_DORIAN = (43, (55, 59, 62, 69))
AM = (45, (52, 55, 60, 64))
SUSPENSION = (45, (52, 55, 62, 64))
DOMINANT = (45, (55, 61, 64))
HARMONY = (
    DM, DM_C, BB, GM, F_A, CG, SUSPENSION, DOMINANT,
    DM, DM_C, BB, GM, F_A, CG, G_DORIAN, AM,
    BB, CG, DM, G_DORIAN, BB, F_A, GM, SUSPENSION,
    DM, DM_C, BB, GM, F_A, CG, SUSPENSION, DOMINANT,
    F_A, CG, G_DORIAN, DM, BB, CG, GM, SUSPENSION,
    DM, BB, F_A, CG, GM, SUSPENSION,
    DM, BB, GM, SUSPENSION,
)

# The opening rises by a short pickup, reaches the tonic and leaves space.
# Each tuple is a beat within the bar, a pitch, a held duration and an accent.
MELODY = {
    0: ((.30, 69, .72, .83), (1.24, 72, .62, .74), (2.13, 74, 1.92, .96)),
    1: ((1.54, 76, .83, .66), (2.68, 74, 1.20, .77)),
    2: ((.75, 72, .85, .74), (1.91, 69, 1.55, .66)),
    3: ((1.20, 67, .86, .68), (2.46, 69, 1.47, .72)),
    4: ((.37, 69, .64, .79), (1.21, 72, .81, .84), (2.26, 77, 1.72, .96)),
    5: ((.81, 76, 1.16, .75), (2.44, 72, 1.29, .66)),
    6: ((1.09, 74, 2.37, .71),),
    7: ((1.52, 73, 1.72, .59),),
    8: ((.32, 69, .69, .73), (1.25, 72, .65, .70), (2.11, 74, 1.89, .89)),
    9: ((1.06, 76, .72, .72), (2.07, 77, 1.67, .87)),
    10: ((.38, 76, .96, .74), (1.67, 74, 1.46, .71)),
    11: ((2.04, 70, 1.25, .64),),
    12: ((.32, 72, .67, .74), (1.23, 76, .75, .78), (2.25, 77, 1.77, .90)),
    13: ((1.46, 76, 1.84, .68),),
    14: ((.38, 74, .93, .71), (1.88, 71, 1.71, .72)),
    15: ((1.10, 69, 2.14, .75),),
    16: ((.80, 72, .69, .81), (1.64, 74, .72, .81), (2.61, 77, 1.39, .89)),
    17: ((.64, 79, 1.45, .91), (2.66, 76, 1.14, .80)),
    18: ((.48, 77, .76, .84), (1.47, 81, 2.20, 1.00)),
    19: ((.90, 79, 1.24, .78), (2.72, 76, 1.09, .73)),
    20: ((.91, 77, 1.61, .78), (2.78, 74, 1.03, .66)),
    21: ((.84, 72, .92, .71), (2.13, 69, 1.39, .65)),
    22: ((1.45, 70, 1.76, .63),),
    23: ((1.00, 69, 2.04, .63),),
    24: ((.36, 69, .72, .67), (1.28, 72, .60, .64), (2.17, 74, 1.85, .80)),
    25: ((1.58, 76, .79, .58), (2.69, 74, 1.21, .62)),
    26: ((.83, 72, .90, .60), (2.01, 69, 1.52, .60)),
    27: ((1.34, 67, .91, .59), (2.62, 69, 1.35, .58)),
    28: ((.47, 72, .94, .69), (1.79, 77, 1.75, .76)),
    29: ((1.51, 76, 1.60, .59),),
    30: ((.91, 74, 2.03, .59),),
    31: ((1.56, 73, 1.38, .51),),
    32: ((.30, 72, .71, .77), (1.24, 76, .67, .82), (2.19, 77, 1.74, .91)),
    33: ((.62, 79, 1.15, .90), (1.99, 76, .74, .78), (3.02, 74, .89, .71)),
    34: ((.37, 71, .69, .78), (1.25, 74, .83, .85), (2.30, 79, 1.53, .97)),
    35: ((.32, 81, 1.51, 1.0), (2.03, 77, .83, .89), (3.12, 76, .77, .81)),
    36: ((.28, 77, .73, .90), (1.20, 76, .68, .81), (2.08, 74, 1.53, .84)),
    37: ((.39, 72, .90, .78), (1.54, 76, .83, .81), (2.71, 79, 1.17, .88)),
    38: ((.44, 74, 1.19, .76), (1.90, 70, .73, .68), (3.00, 69, .91, .66)),
    39: ((.57, 69, 1.67, .66), (2.57, 73, 1.29, .57)),
    40: ((.28, 69, .77, .85), (1.24, 72, .73, .79), (2.18, 74, 1.81, .94)),
    41: ((.44, 77, 1.29, .87), (2.27, 74, 1.21, .77)),
    42: ((.30, 72, .67, .77), (1.23, 76, .73, .83), (2.29, 81, 1.61, .99)),
    43: ((.44, 79, 1.21, .88), (1.94, 76, .82, .80), (3.02, 74, .88, .72)),
    44: ((.37, 77, 1.27, .80), (1.95, 74, .74, .74), (3.0, 70, .83, .64)),
    45: ((.44, 69, 1.57, .70), (2.61, 73, 1.22, .61)),
    46: ((.38, 74, 2.40, .69),),
    47: ((1.33, 69, 1.72, .57),),
    48: ((1.20, 67, 2.04, .50),),
    49: ((1.72, 64, 1.57, .44),),
}

COUNTERLINE = {
    8: (62, 3.2), 9: (60, 3.2), 10: (58, 3.5), 11: (57, 2.9),
    12: (60, 3.2), 13: (64, 3.4), 14: (62, 3.0), 15: (60, 2.9),
    16: (62, 3.6), 17: (64, 3.5), 18: (65, 3.5), 19: (67, 3.2),
    20: (65, 3.4), 21: (64, 3.2), 22: (62, 3.1), 23: (57, 2.6),
    27: (58, 3.1), 28: (60, 3.1), 29: (55, 3.0), 30: (57, 2.5),
    32: (65, 3.1), 33: (64, 3.1), 34: (67, 3.2), 35: (65, 3.5),
    36: (62, 3.3), 37: (64, 3.1), 38: (62, 2.9), 39: (57, 2.6),
    40: (62, 2.9), 41: (65, 3.2), 42: (64, 3.1), 43: (67, 3.0), 44: (62, 2.8),
}

CLARINET = {
    5: ((2.68, 67, 1.22),), 6: ((.25, 69, 1.90), (2.48, 67, 1.41)),
    10: ((2.57, 65, 1.13),), 11: ((.24, 67, 1.42), (2.56, 69, 1.12)),
    14: ((.47, 67, 1.01), (2.09, 71, 1.66)), 15: ((.37, 72, 2.65),),
    20: ((.73, 69, 1.27), (2.34, 65, 1.27)), 21: ((1.03, 67, 1.50),),
    29: ((2.73, 67, 1.08),), 30: ((.53, 69, 2.60),),
    33: ((1.72, 67, 1.18),), 36: ((1.23, 69, 1.22), (2.80, 65, 1.15)),
    38: ((1.64, 67, 1.51),),
}

FLUTE = {
    12: ((2.73, 72, 1.10),), 13: ((.38, 74, 1.10), (2.64, 72, 1.15)),
    18: ((1.47, 77, 1.90),), 19: ((.64, 76, 1.16), (2.22, 74, 1.55)),
    24: ((2.17, 77, 1.70),), 25: ((.46, 76, 1.04), (2.48, 72, 1.18)),
    28: ((1.97, 72, 1.66),), 29: ((1.32, 74, 1.63),),
    32: ((2.17, 74, 1.51),), 34: ((2.61, 74, 1.22),), 35: ((.47, 81, 1.72),),
    37: ((2.72, 76, 1.1),),
    41: ((1.60, 74, 1.45),), 43: ((.47, 76, .87), (2.69, 72, 1.03)),
}

VIOLIN = {15: 64, 16: 65, 17: 67, 18: 69, 19: 67, 20: 65, 21: 64, 22: 62,
          23: 64, 24: 65, 27: 62, 31: 69, 32: 72, 33: 74, 34: 74, 35: 77, 36: 74, 37: 72,
          38: 70, 39: 69, 40: 74, 41: 77, 42: 77, 43: 76, 44: 74, 45: 69}

OBOE = {
    4: ((2.75, 72, 1.10),), 5: ((1.40, 74, 1.16), (2.93, 67, .89)),
    8: ((2.93, 72, .82),), 9: ((1.68, 76, .97),),
    12: ((.89, 69, 1.65),), 13: ((.69, 67, .93), (2.34, 72, 1.31)),
    24: ((.41, 69, 1.15), (1.79, 72, .89), (2.91, 74, .94)),
    25: ((1.21, 76, 1.62),), 26: ((.32, 77, 1.15), (2.07, 74, 1.43)),
    33: ((2.51, 72, 1.13),), 34: ((1.16, 74, 1.38),),
    40: ((2.78, 77, 1.04),), 41: ((.59, 74, 1.45), (2.26, 69, 1.23)),
    44: ((.78, 70, 1.13), (2.21, 69, 1.47)), 45: ((1.23, 67, 1.25),),
}

HORN = {14: 62, 15: 64, 16: 65, 17: 64, 18: 62, 20: 65, 22: 62,
        31: 61, 32: 65, 33: 64, 34: 62, 35: 65, 36: 65, 37: 64, 38: 62,
        40: 62, 41: 65, 42: 57, 43: 55, 44: 65, 45: 64}

PIZZICATO_PATTERN = (
    ((.06, 0, .85), (.53, 1, .52), (1.51, 2, .72), (2.04, 0, .71), (2.80, 1, .51), (3.52, 2, .68)),
    ((.06, 0, .83), (.79, 2, .58), (1.52, 1, .58), (2.06, 0, .71), (3.04, 2, .64), (3.55, 1, .51)),
)

BREAKS = {7, 15, 23, 30, 31, 39, 45}


@lru_cache(maxsize=40)
def pad_note(note):
    duration = 3.7 * 60 / GRID.bpm
    frequency = midi_frequency(note)
    release = 1.35
    t = np.arange(round((duration+release) * GRID.rate), dtype=np.float32) / GRID.rate
    phase = np.asarray(t * (tau * frequency), dtype=np.float32)
    body = .81 * np.sin(phase + .12*np.sin(tau*.29*t)) + .19 * np.sin(2*phase)
    air = .19 * np.sin(phase*1.00145 + .1)
    air_other = .19 * np.sin(phase*.99855 - .1)
    envelope = smoothstep(t/.77) * smoothstep((duration+release-t)/release)
    return np.column_stack((body+air, body+air_other)) * envelope[:, None]


def score(bank):
    mix = Orchestra(GRID.frames, bank)
    rng = Random(211)

    def play(voice, start, note, held, gain, dynamic=0):
        slight_push = rng.uniform(-.019, .025)
        mix.play(voice, note, GRID.at(start+slight_push), held*60/GRID.bpm, gain, dynamic)

    def pulse(bar, root, voicing, crest):
        start = bar * 4
        chord = (voicing[0], voicing[1], voicing[-1])
        pattern = PIZZICATO_PATTERN[bar % 2]
        if bar in (1, 2, 46, 47) or bar in BREAKS:
            pattern = pattern[::2]
        for index, (beat, slot, accent) in enumerate(pattern):
            play('pizzicato', start+beat, chord[slot], .29 if index % 2 else .43,
                 accent * (.38 if crest else .30), (bar+index) % 2)

        if 1 <= bar < 46 and bar not in BREAKS:
            for index, beat in enumerate((.75, 1.78, 2.52, 3.26) if crest else (.78, 2.76)):
                note = chord[(bar+index) % 3] + (12 if index % 2 else 0)
                if note < 65:
                    note += 12
                play('marimba', start+beat, note, .39, (.30 if crest else .235) * (.76 if index % 2 else 1))

        if 3 <= bar < 45 and bar not in BREAKS:
            play('frame drum', start+.026, 60, .39, .22 if crest else .16)
            play('frame drum', start+2.03, 60, .32, .125 if crest else .09, 1)
            if crest and bar % 2 == 0:
                play('frame drum', start+3.49, 60, .26, .097, 1)
        if 4 <= bar < 45 and bar not in BREAKS:
            beats = (.50, 1.02, 1.53, 2.52, 3.05, 3.55) if crest else (.53, 1.53, 2.53, 3.55)
            for index, beat in enumerate(beats):
                play('shaker', start+beat, 60, .20, (.107 if crest else .077)*(.82 if index % 2 else 1), (bar+index) % 2)

        if 4 <= bar < 45 and bar not in BREAKS:
            bass_pickup = root + 7 if root < 47 else root - 5
            play('bass', start+2.70, bass_pickup, .71, .18 if crest else .11)

    for bar, (root, voicing) in enumerate(HARMONY):
        start = bar * 4
        crescendo = 5 <= bar < 45
        crest = 16 <= bar <= 21 or 32 <= bar <= 44
        end = bar >= 46

        for offset, note in enumerate((voicing[0], voicing[-1])):
            mix.pad(pad_note(note)*(.023 if end else .041 if crest else .031), GRID.at(start+.13*offset))

        if 4 <= bar <= 45 and bar not in BREAKS:
            play('bass', start+.13, root, 2.35, .25 if crest else .18)
        elif bar in (0, 2, 46, 48):
            play('piano', start+.24, root+12, 2.47, .26 if bar<8 else .16)
        if 1 <= bar < 48:
            pulse(bar, root, voicing, crest)

        # Sparse broken voicings give each melodic entrance room.
        offsets = (.44, 2.77) if bar % 2 == 0 else (1.13, 2.98)
        for index, beat in enumerate(offsets):
            if (bar in (17, 19, 22, 35) and index == 1):
                continue
            note = voicing[0] if index == 0 else voicing[1 + bar % (len(voicing)-1)]
            play('piano', start+beat, note, 1.58 if index==0 else .89,
                 (.20 if index==0 else .125) * (.70 if end else 1))

        for beat, note, held, accent in MELODY[bar]:
            gain = .73 if crest else .53 if 24 <= bar <= 26 else .65
            play('piano', start+beat, note, held, gain*accent, int(accent>=.80 and crescendo))

        if bar in COUNTERLINE:
            note, held = COUNTERLINE[bar]
            play('cello', start+.34, note-12, held, .40 if crest else .28)
        elif bar in (2, 4, 6, 46, 48):
            play('cello', start+.76, root+12, 2.59, .20 if not end else .14)
        if crescendo or bar in (24, 26, 28, 30):
            play('viola', start+.57, voicing[1], 3.38, .24 if crest else .155)
        if bar in VIOLIN:
            play('violin', start+.71, VIOLIN[bar], 2.88, .36 if crest else .18)
        if bar in HORN:
            play('horn', start+.68, HORN[bar], 2.95, .30 if crest else .17)

        for voice, line, gain in (('clarinet', CLARINET, .34), ('flute', FLUTE, .29), ('oboe', OBOE, .36)):
            for beat, note, held in line.get(bar, ()):
                play(voice, start+beat, note, held, gain * (1.16 if crest else 1))

        if bar in (3, 7, 11, 15, 23, 27, 31, 39):
            offsets = (2.05, 2.48, 2.95, 3.46)
        elif crest:
            offsets = (1.27, 1.79, 2.77, 3.39)
        else:
            offsets = ()
        for index, offset in enumerate(offsets):
            note = (voicing[0]+12, voicing[1]+12, voicing[-1]+12, voicing[1]+12)[index]
            play('harp', start+offset, note, .96, (.22 if crest else .16) * (1-.10*index))
        if bar in (7, 13, 17, 23, 26, 32, 35, 41):
            note = {7: 76, 13: 72, 17: 79, 23: 76, 26: 74, 32: 77, 35: 81, 41: 72}[bar]
            play('vibraphone', start+2.25, note, 1.60, .16 if crest else .095)

    pcm = mix.finish()
    # Remove the small waveform discontinuity while preserving a full loop tail.
    count = round(.003 * GRID.rate)
    correction = smoothstep(np.linspace(0, 1, count))[:, None]
    pcm[-count:] -= correction * (pcm[-1] - pcm[0])
    return pcm, mix.note_counts


def render(directory, fetch_samples=False):
    ffmpeg = resolve_ffmpeg(None)
    bank = SampleBank(directory, ffmpeg)
    if fetch_samples:
        bank.fetch()
    samples, note_counts = score(bank)
    with TemporaryDirectory() as directory:
        raw = Path(directory) / 'mix.wav'
        master = Path(directory) / TRACK
        pre_gain = min(1., .76 / float(np.abs(samples).max()))
        pcm = np.asarray(np.round(samples * (pre_gain * (2**31 - 1))), dtype='<i4')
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
    report = {'title': 'Bakır Şafak', 'revision': 5, 'bpm': GRID.bpm, 'time_signature': '4/4', 'bars': GRID.bars,
              'seconds': GRID.frames / GRID.rate, 'sample_rate': GRID.rate, 'bit_depth': 24, 'channels': 2,
              'sha256': sha256(data).hexdigest(), 'integrated_lufs': metrics['integrated_lufs'],
              'true_peak_dbfs': metrics['true_peak_dbfs'], 'source': 'Original GRIDSHARD score, CC0 recorded instruments',
              'sample_libraries': bank.manifest['libraries'], 'sample_license': bank.manifest['license'],
              'voices': [*note_counts, 'warm synth pad'], 'recorded_note_counts': note_counts}
    (OUTPUT / 'release211-music-source.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample-dir', type=Path, default=OUTPUT.parents[2]/'qa_reports/2.11.0/bakir-safak-v3/samples')
    parser.add_argument('--fetch-samples', action='store_true')
    args = parser.parse_args()
    render(args.sample_dir, args.fetch_samples)
