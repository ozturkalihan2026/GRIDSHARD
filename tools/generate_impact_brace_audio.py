"""Synthesize the Impact Brace latch, load and release cues."""
from pathlib import Path
import struct
import wave

from combat_sfx_theme_v21 import RATE, finish, grain, pulse, sweep


OUTPUT = Path(__file__).resolve().parents[1] / 'client/assets/audio/candidates-v1'
CUES = {'latch': (.20, .13, .50), 'transfer': (.22, .14, .52), 'release': (.14, .10, .40)}


def synthesize(cue):
    duration, rms, peak = CUES[cue]
    samples = []
    for index, (low, air) in enumerate(grain(f'impact-brace-{cue}', round(RATE * duration))):
        t = index / RATE
        if cue == 'latch':
            value = (.71 * sweep(t, 0, .075, 1550, 770) + .49 * air) * pulse(t, 0, .075, .002, 3.4)
            value += (.76 * sweep(t, .043, .15, 660, 490) + .32 * sweep(t, .043, .15, 1080, 930)
                      + .25 * low) * pulse(t, .043, .15, .003, 3.8)
        elif cue == 'transfer':
            value = (.88 * sweep(t, 0, .20, 420, 128) + .64 * sweep(t, 0, .15, 950, 630)
                     + .36 * low + .14 * air) * pulse(t, 0, .22, .004, 3.1)
        else:
            value = (.83 * sweep(t, 0, .14, 990, 360) + .35 * air) * pulse(t, 0, .14, .003, 4.4)
        samples.append(value)
    return finish(samples, rms=rms, peak=peak)


if __name__ == '__main__':
    for cue in CUES:
        samples = synthesize(cue)
        with wave.open(str(OUTPUT / f'impact_brace-{cue}.wav'), 'wb') as stream:
            stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            stream.writeframes(struct.pack(f'<{len(samples)}h', *(round(value * 32767) for value in samples)))
