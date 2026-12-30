"""Stop new admissions without touching frozen rights or finished matches."""
import os
import json
from pathlib import Path
from hashlib import sha256
from tempfile import NamedTemporaryFile

from .clean_install import runtime_data_directory

SOURCES=frozenset({'shop_offers','engineer_case','competitions','daily_challenge','random_deck_event','pve_expedition','current_storm','mirror_circuit','gate_defense','breakpoint','eight_deployments','lock_trial','brace_trial','signal_line','countershot_trial','deck_relay'})
REASONS=frozenset({'manual_stop','rollback_review','incident'})

def control_path():
    root=runtime_data_directory(Path(__file__).resolve().parents[1]/'data',
        os.environ.get('GRIDSHARD_RUNTIME_MODE','development'),os.environ)
    return root/'liveops_admission_pauses.json'

def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def read_control(path):
    if not path.exists():return {'valid':True,'revision':0,'paused_sources':[]}
    try:
        p=json.loads(path.read_text(encoding='utf-8'))
        body={k:v for k,v in p.items() if k!='content_hash'}
        if (set(p)!={'schema_version','revision','paused_sources','reason','content_hash'}
            or type(p['schema_version']) is not int or p['schema_version']!=1
            or type(p['revision']) is not int or p['revision']<1 or p['reason'] not in REASONS
            or not isinstance(p['paused_sources'],list) or len(set(p['paused_sources']))!=len(p['paused_sources'])
            or set(p['paused_sources'])-SOURCES or digest(body)!=p['content_hash']):raise ValueError('Invalid pause revision')
        return {**p,'valid':True}
    except (OSError,UnicodeError,ValueError,TypeError,AttributeError):
        # A damaged control file closes new admissions, never old receipts.
        return {'valid':False,'revision':None,'paused_sources':sorted(SOURCES)}

def write_control(runtime_dir,*,pause=(),resume=(),reason='manual_stop',replace_corrupt=False):
    root=Path(runtime_dir)
    if not root.is_absolute():raise ValueError('Explicit absolute runtime directory required')
    root=root.resolve();root.mkdir(parents=True,exist_ok=True)
    lock=root/'liveops_admission_pauses.lock'
    descriptor=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        return _write_control(root,pause=pause,resume=resume,reason=reason,replace_corrupt=replace_corrupt)
    finally:
        os.close(descriptor);lock.unlink(missing_ok=True)

def _write_control(root,*,pause,resume,reason,replace_corrupt):
    path=root/'liveops_admission_pauses.json'
    if path.is_symlink() or path.resolve().parent!=root:raise ValueError('Invalid control path')
    if (set(pause)|set(resume))-SOURCES:raise ValueError('Unknown pause source')
    if set(pause)&set(resume) or reason not in REASONS:raise ValueError('Conflicting pause operation')
    previous=read_control(path)
    if not previous['valid'] and not replace_corrupt:raise ValueError('Review corrupt control before replacement')
    values=(set(previous['paused_sources'])|set(pause))-set(resume)
    value={'schema_version':1,'revision':(previous['revision'] or 0)+1,'paused_sources':sorted(values),'reason':reason}
    value['content_hash']=digest(value);temporary=None
    try:
        with NamedTemporaryFile('w',encoding='utf-8',dir=root,suffix='.tmp',delete=False) as stream:
            temporary=Path(stream.name);json.dump(value,stream,indent=2);stream.write('\n');stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,path)
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)
    return value

def paused_sources():
    values={v.strip() for v in os.environ.get('GRIDSHARD_PAUSE_NEW_CONTENT','').split(',') if v.strip()}
    if values-SOURCES:raise ValueError('Unknown GRIDSHARD_PAUSE_NEW_CONTENT source')
    return values|set(read_control(control_path())['paused_sources'])

def paused(source):
    if source not in SOURCES:raise ValueError('Unknown admission source')
    return source in paused_sources()
