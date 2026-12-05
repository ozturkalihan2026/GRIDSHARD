"""Pack the Threshold Bulwark atlas and synthesize its shield cue."""
import struct
import wave

from combat_sfx_theme_v21 import RATE, finish, grain, pulse, sweep
from pack_recovery_beacon_atlas import ROOT, pack


def write_art():
    pack(ROOT / "native-assets/module-atlases/threshold-shield.png", module_id="threshold_shield",
         width_scale=1, first_view=2, socket_fit={"left": .025, "top": 0, "size": .95},
         generator="generate_threshold_shield_assets.py")


def write_audio():
    samples = []
    for index, (body, air) in enumerate(grain('threshold_shield', round(.32 * RATE))):
        t = index / RATE
        latch = (.54 * body + .53 * sweep(t, 0, .11, 280, 120)) * pulse(t, 0, .11, .003, 3.4)
        rise = (.60 * sweep(t, .07, .23, 570, 840) + .15 * air) * pulse(t, .07, .23, .01, 2.7)
        samples.append(latch + rise)
    output = ROOT / 'client/assets/audio/candidates-v1/threshold_shield-close.wav'
    with wave.open(str(output), 'wb') as stream:
        stream.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        stream.writeframes(b''.join(struct.pack('<h', round(value * 32767)) for value in finish(samples, rms=.07, peak=.27)))


if __name__ == '__main__':
    write_art()
    write_audio()
