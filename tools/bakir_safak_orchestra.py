"""Offline sampler and shared room for the Bakır Şafak arrangement."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from urllib.parse import quote
from urllib.request import urlopen

import numpy as np


RATE = 48_000
SOURCE_MANIFEST = Path(__file__).with_name('bakir_safak_samples.json')


@dataclass(frozen=True)
class Voice:
    pan: float
    width: float
    attack: float
    release: float
    high_pass: int
    low_pass: int
    room: float


VOICES = {
    'piano': Voice(-.16, .58, .007, .51, 55, 8100, .22),
    'cello': Voice(.25, .52, .15, .60, 62, 5400, .28),
    'viola': Voice(.10, .52, .34, .80, 125, 5400, .31),
    'violin': Voice(-.30, .43, .19, .66, 175, 6750, .29),
    'bass': Voice(.16, .40, .24, .62, 42, 3150, .15),
    'harp': Voice(-.40, .62, .008, .95, 130, 7400, .31),
    'clarinet': Voice(.33, .48, .13, .59, 175, 6350, .24),
    'flute': Voice(.14, .41, .14, .62, 230, 7700, .30),
    'vibraphone': Voice(.41, .44, .012, 1.02, 290, 5700, .27),
    'pizzicato': Voice(-.25, .40, .008, .27, 105, 6600, .21),
    'frame drum': Voice(.06, .22, .008, .24, 52, 2900, .11),
    'shaker': Voice(.34, .25, .007, .18, 850, 5800, .12),
    'horn': Voice(.44, .43, .31, .64, 115, 4700, .30),
    'oboe': Voice(-.16, .35, .11, .39, 178, 6300, .26),
    'marimba': Voice(.29, .50, .009, .29, 120, 6200, .22),
}


def smoothstep(values):
    values = np.clip(values, 0, 1)
    return values * values * (3 - 2 * values)


class SampleBank:
    def __init__(self, directory, ffmpeg):
        self.directory = directory
        self.ffmpeg = ffmpeg
        self.manifest = json.loads(SOURCE_MANIFEST.read_text(encoding='utf-8'))

    def fetch(self):
        self.directory.mkdir(parents=True, exist_ok=True)

        def download(entry):
            path = self.directory / Path(entry['path']).name
            if path.is_file() and sha256(path.read_bytes()).hexdigest() == entry['sha256']:
                return
            library = entry['library']
            revision = self.manifest['libraries'][library]['revision']
            url = f'https://raw.githubusercontent.com/sgossner/{library}/{revision}/{quote(entry["path"])}'
            with urlopen(url, timeout=25) as response:
                data = response.read()
            if sha256(data).hexdigest() != entry['sha256']:
                raise ValueError(f'Unexpected data for {entry["path"]}')
            path.write_bytes(data)

        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(download, self.manifest['files']))

    def nearest(self, instrument, pitch, dynamic):
        candidates = [row for row in self.manifest['files'] if row['instrument'] == instrument]
        return min(candidates, key=lambda row: (abs(row['midi'] - pitch) + .75 * abs(row['dynamic'] - dynamic),
                                                abs(row['dynamic'] - dynamic)))

    @lru_cache(maxsize=None)
    def decode(self, filename, fingerprint, voice):
        path = self.directory / filename
        if not path.is_file() or sha256(path.read_bytes()).hexdigest() != fingerprint:
            raise ValueError(f'Missing or changed orchestra sample: {path}')
        sound = subprocess.check_output([
            self.ffmpeg, '-v', 'error', '-i', str(path), '-t', '7', '-ac', '2', '-ar', str(RATE),
            '-af', f'highpass=f={voice.high_pass},lowpass=f={voice.low_pass}', '-f', 'f32le', '-'
        ], timeout=30)
        frames = np.frombuffer(sound, dtype='<f4').reshape(-1, 2)
        window = RATE // 250
        groups = frames[:len(frames)//window*window].reshape(-1, window, 2)
        peaks = np.max(np.abs(groups), axis=(1, 2))
        onset = np.flatnonzero(peaks >= max(.00015, .055 * float(np.max(peaks))))
        if not len(onset):
            raise ValueError(f'Silent orchestra sample: {path}')
        start = max(0, int(onset[0]) * window - (RATE // 90 if voice.attack < .02 else RATE // 25))
        active = frames[start:start+RATE*3//2]
        scale = max(.018, float(np.sqrt(np.mean(active * active))))
        return np.asarray(frames[start:] * (.16 / scale), dtype=np.float32)

    def note(self, instrument, pitch, seconds, dynamic):
        entry = self.nearest(instrument, pitch, dynamic)
        voice = VOICES[instrument]
        sample = self.decode(Path(entry['path']).name, entry['sha256'], voice)
        ratio = 2 ** ((pitch - entry['midi'] - entry['cents'] / 100) / 12)
        count = min(round((seconds + voice.release) * RATE), int((len(sample) - 1) / ratio))
        position = np.arange(count, dtype=np.float64) * ratio
        source_indices = position.astype(np.int32)
        fraction = (position - source_indices).astype(np.float32)[:, None]
        stereo = sample[source_indices] + fraction * (sample[source_indices + 1] - sample[source_indices])
        time = np.arange(count, dtype=np.float32) / RATE
        end = count / RATE
        release_start = min(seconds, end - min(voice.release, .30))
        attack = smoothstep(time / voice.attack)
        release = smoothstep((end - time) / (end - release_start))
        if voice.attack >= .1:
            phrase = np.sin(np.pi * time / end)
            attack *= .78 + .22 * phrase
        return stereo * (attack * release)[:, None]


class Orchestra:
    def __init__(self, frames, bank):
        self.dry = np.zeros((frames, 2), dtype=np.float32)
        self.send = np.zeros(frames, dtype=np.float32)
        self.bank = bank
        self.note_counts = {voice: 0 for voice in VOICES}

    @staticmethod
    def add(bus, start, values):
        index = start % len(bus)
        first = min(len(values), len(bus) - index)
        bus[index:index+first] += values[:first]
        bus[:len(values)-first] += values[first:]

    def play(self, instrument, midi, start, seconds, gain, dynamic=0):
        voice = VOICES[instrument]
        sample = self.bank.note(instrument, midi, seconds, dynamic)
        mid = (sample[:, 0] + sample[:, 1]) * (.5 * gain)
        side = (sample[:, 0] - sample[:, 1]) * (.5 * gain * voice.width)
        angle = (voice.pan + 1) * np.pi / 4
        self.add(self.dry, start, np.column_stack((mid*np.cos(angle)+side, mid*np.sin(angle)-side)))
        self.add(self.send, start, mid * voice.room)
        self.note_counts[instrument] += 1

    def pad(self, samples, start):
        self.add(self.dry, start, samples)
        self.add(self.send, start, samples.mean(axis=1) * .18)

    def finish(self):
        length = round(1.50 * RATE)
        time = np.arange(length) / RATE
        rng = np.random.default_rng(211)
        shared = rng.normal(size=length)
        block = 131_072
        fft_size = 262_144
        for channel in range(2):
            independent = rng.normal(size=length)
            noise = .35 * shared + .65 * independent
            impulse = np.convolve(noise, np.array([.07, .18, .50, .18, .07]), mode='same')
            impulse *= .010 * smoothstep((time-.027)/.045) * np.exp(-4.0*time)
            for delay, gain in ((.018, .23), (.032, .16), (.047, .12), (.059, .08), (.077, .07)):
                impulse[round((delay + .003 * channel) * RATE)] += gain
            response = np.fft.rfft(impulse, n=fft_size)
            for index in range(0, len(self.send), block):
                section = self.send[index:index+block]
                spectrum = np.fft.rfft(section, n=fft_size)
                room = np.fft.irfft(spectrum*response, n=fft_size)[:len(section)+length-1]
                self.add(self.dry[:, channel], index, room)
        self.dry -= self.dry.mean(axis=0, dtype=np.float64)
        return self.dry
