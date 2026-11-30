"""Original charge and block effects in the existing combat SFX mix."""

from pathlib import Path
import struct
import wave

from combat_sfx_theme_v21 import RATE, finish, grain, pulse, sweep


def synthesize(ready):
    duration = .27 if ready else .23
    samples = []
    for index, (body, air) in enumerate(grain(f'impact_guard_{ready}', round(duration * RATE))):
        t = index / RATE
        if ready:
            value = .58 * sweep(t, 0, .13, 350, 570) * pulse(t, 0, .13, .005, 3)
            value += (.73 * sweep(t, .095, .17, 690, 520) + .12 * air) * pulse(t, .095, .17, .006, 2.8)
        else:
            value = (.7 * sweep(t, 0, .2, 235, 79) + .31 * body + .18 * air) * pulse(t, 0, .22, .004, 3)
        samples.append(value)
    return finish(samples, rms=.07, peak=.28)


if __name__ == '__main__':
    directory = Path(__file__).resolve().parents[1] / 'client/assets/audio/candidates-v1'
    for name in ('ready', 'block'):
        with wave.open(str(directory / f'impact_guard-{name}.wav'), 'wb') as stream:
            stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
            stream.writeframes(b''.join(struct.pack('<h', round(v * 32767)) for v in synthesize(name == 'ready')))
