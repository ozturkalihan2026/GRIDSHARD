"""Generate the Lock Cannon's original short, mono combat cues."""
from pathlib import Path
import struct
import wave

from combat_sfx_theme_v21 import RATE, finish, grain, pulse, sweep


OUTPUT = Path(__file__).resolve().parents[1] / 'client/assets/audio/candidates-v1'
DURATIONS = {'normal': 0.20, 'aim': 0.39, 'release': 0.34, 'cancel': 0.18}
LEVELS = {'normal': (0.105, 0.38), 'aim': (0.112, 0.40),
          'release': (0.139, 0.48), 'cancel': (0.094, 0.35)}


def synthesize(kind):
    duration = DURATIONS[kind]
    samples = []
    for index, (low, air) in enumerate(grain(f'lock-cannon-{kind}', round(RATE * duration))):
        t = index / RATE
        if kind == 'aim':
            value = sum(
                (0.82 * sweep(t, start, 0.078, pitch, pitch * 0.82)
                 + 0.28 * sweep(t, start, 0.078, pitch * 0.6, pitch * 0.6) + 0.24 * air)
                * pulse(t, start, 0.078, 0.004, 2.7)
                for start, pitch in ((0, 780), (0.13, 1_060), (0.27, 1_480))
            )
        elif kind == 'release':
            value = (
                0.85 * sweep(t, 0, duration, 310, 112)
                + 0.78 * sweep(t, 0, duration, 1_170, 515) + 0.38 * air + 0.20 * low
            ) * pulse(t, 0, duration, 0.004, 2.5)
            value += 0.32 * sweep(t, .075, .18, 690, 520) * pulse(t, .075, .18, .02, 2.8)
        elif kind == 'normal':
            value = (
                0.65 * sweep(t, 0, .12, 650, 240) + .42 * sweep(t, 0, .12, 1_300, 700) + .24 * air
            ) * pulse(t, 0, .12, .005, 2.4)
            value += (0.44 * sweep(t, .104, .09, 580, 350) + 0.34 * air) * pulse(t, .104, .09, .005, 3.6)
        else:
            value = (
                0.65 * sweep(t, 0, duration, 730, 225) + 0.35 * air
            ) * pulse(t, 0, duration, 0.005, 4)
        samples.append(value)
    rms, peak = LEVELS[kind]
    return finish(samples, rms=rms, peak=peak)


if __name__ == '__main__':
    for cue in DURATIONS:
        samples = synthesize(cue)
        with wave.open(str(OUTPUT / f'lock_cannon-{cue}.wav'), 'wb') as stream:
            stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            stream.writeframes(struct.pack(f'<{len(samples)}h', *(round(value * 32767) for value in samples)))
