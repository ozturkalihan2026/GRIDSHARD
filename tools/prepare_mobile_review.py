"""Create an isolated 2.5 Android review source; never sign, deploy or build an AAB.

The working release identity/catalog and existing debug applications stay intact.
Only the copied source admits the candidate and uses com.gridshard.review250.
"""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'server'),str(ROOT/'tools')]
from package_release import release_files


def prepare():
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    destination=ROOT/'qa_reports'/'mobile-review'/f'250-{stamp}-{uuid4().hex[:8]}'/'source'
    if not destination.resolve().is_relative_to((ROOT/'qa_reports/mobile-review').resolve()):
        raise ValueError('Review path escapes workspace')
    destination.mkdir(parents=True,exist_ok=False)
    hashes={}
    for source in release_files():
        relative=source.relative_to(ROOT)
        if source.is_symlink() or not source.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError('Review cannot follow source links')
        target=destination/relative;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
        hashes[relative.as_posix()]=sha256(target.read_bytes()).hexdigest()
    changes=[]

    def write(relative,text,reason):
        target=destination/relative;before=sha256(target.read_bytes()).hexdigest()
        target.write_text(text,encoding='utf-8',newline='\n')
        changes.append(dict(path=relative,source_sha256=before,review_sha256=sha256(target.read_bytes()).hexdigest(),reason=reason))

    def read(relative):return (destination/relative).read_text(encoding='utf-8')

    package=json.loads(read('package.json'));source_identity=package['version'];package['version']='2.5.0'
    write('package.json',json.dumps(package,ensure_ascii=False,indent=2)+'\n','Review identity only; code15 is private to the distinct review application, not a Play reservation')
    html=read('client/index.html')
    html,n=re.subn(r'(<span\b[^>]*id="boot-version"[^>]*data-version=")[^"]+("[^>]*>)[^<]*(</span>)',r'\g<1>2.5.0\2Sürüm: 2.5.0\3',html)
    if n!=1:raise ValueError('Single review boot identity required')
    html,n=re.subn(r'(<dd\b[^>]*id="ui-build-version">)[^<]+(</dd>)',r'\g<1>2.5.0\2',html)
    if n!=1:raise ValueError('Single review settings identity required')
    write('client/index.html',html,'Review boot/settings match package identity')
    config=read('capacitor.config.js')
    config,n=re.subn(r'const appId = localDebug[\s\S]*?;','const appId = "com.gridshard.review250";',config,count=1)
    if n!=1:raise ValueError('Single distinct review app ID required')
    config,n=re.subn(r'appName: [^\n]+,','appName: "GRIDSHARD 2.5 TEST",',config,count=1)
    if n!=1:raise ValueError('Single review label required')
    write('capacitor.config.js',config,'Separate app ID and visible TEST label; does not replace production or the prior S1 test application')
    version=read('server/app/version.py')
    version,n=re.subn(r'^VERSION = "[^"]+"','VERSION = "2.5.0"',version,count=1,flags=re.M)
    if n!=1:raise ValueError('Single review server identity required')
    write('server/app/version.py',version,'Owned local API advertises the same review identity')
    updates=json.loads(read('server/data/game_updates.json'))
    if any(row['version']=='2.5.0' for row in updates):raise ValueError('Review-only notice would collide with a real release note')
    updates.append(dict(version='2.5.0',body_tr='Yalnız yerel 2.5.0 test kopyası. Yayın veya gerçek sezon açılışı değildir.',
        body_en='Local 2.5.0 review copy only. This is not a release or a real season activation.'))
    write('server/data/game_updates.json',json.dumps(updates,ensure_ascii=False,indent=2)+'\n','Local synthetic notice only; never publish this copied catalog')
    # Use the existing audited loopback adapter's catalog, not guessed stats or
    # a publication check marked true in the real release manifest.
    from app.game.recoil_cannon import definition
    d=definition()
    candidate=dict(id=d.id,name_tr=d.name_tr,category=d.combat_class,rarity=d.rarity,
        current_cost=d.current_cost,max_hp=d.max_hp,base_damage=d.base_damage,cooldown_ms=d.cooldown_ms,
        legacy_target_category=d.combat_class,one_job=d.description_tr,
        candidate_effect=f'{d.base_damage} hasar / {d.cooldown_ms/1000:g} sn; {d.runtime_parameters["recoil_hp"]} kendi CAN',
        rarity_signature=d.signature_mechanic,visible_feedback=d.telegraph_tr,counterplay=d.counterplay_tr,
        parameters=dict(d.runtime_parameters))
    candidate.update(unlock_arena=3,unlock_trophies=600)
    canon=read('client/src/canon-data.js')
    canon+='\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'+json.dumps(candidate,ensure_ascii=False)+']);\n'
    write('client/src/canon-data.js',canon,'Candidate admitted only in this copied review client; local API uses the existing loopback fixture')
    # Recheck original bytes after preparing the copy. Do not reset any source
    # if a concurrent editor changed it; stop and prepare a new review instead.
    if any(sha256((ROOT/p).read_bytes()).hexdigest()!=digest for p,digest in hashes.items()):
        raise ValueError('Source changed while preparing review; retain copy for inspection and prepare again')
    report=dict(schema_version=1,kind='isolated_mobile_review',created_at=datetime.now(timezone.utc).isoformat(),
        app_id='com.gridshard.review250',version='2.5.0',version_code=package['gridshard']['androidVersionCode'],
        source_identity=source_identity,
        official_candidate=False,production_changed=False,aab_built=False,release_accepted=False,
        source_path=str(destination),source_sha256=hashes,review_changes=changes,
        remaining=['human_playtest','native_audio_mix','final_signed_aab','console_declarations','s1_closeout'])
    (destination.parent/'review-manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(source_path=str(destination),manifest=str(destination.parent/'review-manifest.json'),
        app_id=report['app_id'],official_candidate=False,production_changed=False)))
    return destination


if __name__=='__main__':prepare()
