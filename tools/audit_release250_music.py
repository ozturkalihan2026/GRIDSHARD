"""Source, codec, level and decode audit for the two authored 2.5 scores."""
from array import array
from hashlib import sha256
from pathlib import Path
import argparse
import json
import shutil
import subprocess
import sys
import wave
from audio_lufs_scan import scan_asset

ROOT=Path(__file__).resolve().parents[1]
AUDIO=ROOT/'client/assets/audio'

def pcm(path):
    with wave.open(str(path),'rb') as w:
        if w.getsampwidth()!=2:raise ValueError('Expected authored PCM16')
        values=array('h',w.readframes(w.getnframes()))
        channels=w.getnchannels();rate=w.getframerate()
    if sys.byteorder!='little':values.byteswap()
    return values,channels,rate

def audit():
    source=json.loads((AUDIO/'release250-music-source.json').read_text(encoding='utf-8'))
    mobile=json.loads((AUDIO/'mobile/manifest.json').read_text(encoding='utf-8'))['sources']
    ffmpeg=shutil.which('ffmpeg')
    if not ffmpeg:raise ValueError('ffmpeg is required; no silent level/decode skip')
    rows=[]
    for relative,expected in source['files'].items():
        if not relative.startswith('client/assets/audio/'):continue
        path=ROOT/relative
        if sha256(path.read_bytes()).hexdigest()!=expected['sha256']:raise ValueError('Authored source changed: '+relative)
        samples,channels,rate=pcm(path)
        clipping=sum(abs(v)>=32767 for v in samples)
        dc=abs(sum(samples)/len(samples)/32768)
        seam=max(abs(samples[i]-samples[-channels+i])/32768 for i in range(channels))
        row={**scan_asset(ffmpeg,path),'sha256':expected['sha256'],'bytes':path.stat().st_size,
             'seconds':len(samples)/channels/rate,'clipped_samples':clipping,'dc':dc,'seam_delta':seam,'codecs':{}}
        name=path.stem
        entry=mobile.get(name,{})
        if entry.get('sha256')!=expected['sha256']:raise ValueError('Stale codec source: '+name)
        for ext in ('ogg','m4a'):
            target=AUDIO/'mobile'/f'{name}.{ext}'
            digest=sha256(target.read_bytes()).hexdigest()
            if digest!=entry.get(ext+'_sha256'):raise ValueError('Codec hash mismatch')
            decoded=subprocess.run([ffmpeg,'-v','error','-i',str(target),'-f','null','-'],capture_output=True,timeout=30)
            measured=scan_asset(ffmpeg,target)
            row['codecs'][ext]={'decoded':decoded.returncode==0,'bytes':target.stat().st_size,'sha256':digest,
                'integrated_lufs':measured['integrated_lufs'],'true_peak_dbfs':measured['true_peak_dbfs']}
        if not row['ok'] or clipping or dc>.002 or seam>.01 or row['true_peak_dbfs']>-3:raise ValueError('Unsafe source audio: '+name)
        if any(not c['decoded'] or c['true_peak_dbfs'] is None or c['true_peak_dbfs']>-3 for c in row['codecs'].values()):raise ValueError('Unsafe codec audio: '+name)
        rows.append(row)
    if len(rows)!=12:raise ValueError('Expected one menu, seven battle stems and four fallback mixes')
    return {'schema_version':1,'status':'technical_audio_audit','human_listening_accepted':False,
        'android_speaker_headphones_accepted':False,'macos_webkit_accepted':False,
        'same_seven_stem_runtime_budget':True,'menu_new_tracks':1,'battle_new_compositions':1,'files':rows}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write',action='store_true');args=p.parse_args()
    result=audit();out=ROOT/'docs/planning/release250-music-audit.json'
    if args.write:out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'files':len(result['files']),'status':result['status'],'human_listening_accepted':False}))
