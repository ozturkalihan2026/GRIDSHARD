"""Synthesize the Recovery Beacon's rising two-note repair pulse."""
from pathlib import Path
import struct
import wave

from combat_sfx_theme_v21 import RATE, finish, grain, pulse, sweep


def synthesize():
    samples = []
    for i, (_, air) in enumerate(grain("recovery_beacon", round(.42 * RATE))):
        t = i / RATE
        base = (.58 * sweep(t, 0, .18, 350, 590) + .16 * sweep(t, 0, .18, 700, 1180)) * pulse(t, 0, .18, .006, 3)
        ring = (.48 * sweep(t, .12, .3, 650, 930) + .08 * air) * pulse(t, .12, .3, .009, 3)
        samples.append(base + ring)
    return finish(samples, rms=.097, peak=.29)


if __name__ == "__main__":
    output = Path(__file__).resolve().parents[1] / "client/assets/audio/candidates-v1/recovery_beacon-pulse.wav"
    with wave.open(str(output), "wb") as stream:
        stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        stream.writeframes(b"".join(struct.pack("<h", round(value * 32767)) for value in synthesize()))
