from hashlib import sha256
import json
from pathlib import Path
import wave

ROOT=Path(__file__).resolve().parents[2]

def test_audited_new_masters_codecs_and_unchanged_seven_stem_budget():
    report=json.loads((ROOT/'docs/planning/release250-music-audit.json').read_text())
    manifest=json.loads((ROOT/'client/assets/audio/mobile/manifest.json').read_text())['sources']
    assert len(report['files'])==12
    assert not report['android_speaker_headphones_accepted'] and not report['macos_webkit_accepted']
    for row in report['files']:
        path=ROOT/'client/assets/audio'/row['asset']
        assert sha256(path.read_bytes()).hexdigest()==row['sha256']
        assert row['clipped_samples']==0 and row['dc']<.002 and row['seam_delta']<.01 and row['true_peak_dbfs']<=-3
        for ext in ('ogg','m4a'):
            file=path.parent/'mobile'/(path.stem+'.'+ext)
            assert sha256(file.read_bytes()).hexdigest()==row['codecs'][ext]['sha256']==manifest[path.stem][ext+'_sha256']
            assert row['codecs'][ext]['decoded'] and row['codecs'][ext]['true_peak_dbfs']<=-3
    stems=[row for row in report['files'] if row['asset'].startswith('battle_v250_')]
    assert len(stems)==7
    frames=0
    for row in stems:
        with wave.open(str(ROOT/'client/assets/audio'/row['asset'])) as w:
            assert w.getframerate()==22050 and w.getnchannels()==2
            assert w.getnframes()==30*22050;frames+=w.getnframes()*w.getnchannels()
    assert frames<7*32*22050*2
