"""Synthesize a ceramic discharge and short ember impact in the current mix."""
from pathlib import Path
import struct
import wave

from combat_sfx_theme_v21 import RATE, finish, grain, pulse, sweep

OUTPUT = Path(__file__).resolve().parents[1] / 'client/assets/audio/candidates-v1'


def synthesize(kind):
    shot = kind == 'shot'
    duration = .38 if shot else .19
    values = []
    for index, (body, air) in enumerate(grain(f'ember_launcher_{kind}', round(duration * RATE))):
        t = index / RATE
        if shot:
            strike = (.81 * sweep(t, 0, .25, 360, 105) + .37 * body + .62 * air) * pulse(t, 0, .30, .005, 3)
            trail = (.33 * sweep(t, .06, .25, 1130, 440) + .21 * air) * pulse(t, .06, .27, .01, 3)
        else:
            strike = (.54 * sweep(t, 0, .16, 275, 120) + .42 * air) * pulse(t, 0, .17, .004, 3.8)
            trail = .23 * air * pulse(t, .055, .11, .003, 3.5)
        values.append(strike + trail)
    return finish(values, rms=.099 if shot else .067, peak=.37 if shot else .27)


if __name__ == '__main__':
    for cue in ('shot', 'hit'):
        with wave.open(str(OUTPUT / f'ember_launcher-{cue}.wav'), 'wb') as stream:
            stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            stream.writeframes(b''.join(struct.pack('<h', round(value * 32767)) for value in synthesize(cue)))
