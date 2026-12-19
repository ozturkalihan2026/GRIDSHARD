"""Create the pair of short chimes heard when the next relay lights up."""
from pathlib import Path
import struct
import wave

from combat_sfx_theme_v21 import RATE, finish, pulse, sweep


if __name__ == '__main__':
    sounds = Path(__file__).resolve().parents[1] / 'client/assets/audio/candidates-v1'
    samples = []
    for index in range(round(RATE * .33)):
        t = index / RATE
        samples.append(sum(
            (sweep(t, start, .16, note, note * .97) + .18 * sweep(t, start, .16, note * 2, note * 1.94))
            * pulse(t, start, .16, .006, 2.9)
            for start, note in ((0, 645), (.118, 867))
        ))
    output = finish(samples, rms=.12, peak=.42)
    with wave.open(str(sounds / 'signal_line-zone.wav'), 'wb') as stream:
        stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        stream.writeframes(struct.pack(f'<{len(output)}h', *(round(value * 32767) for value in output)))
