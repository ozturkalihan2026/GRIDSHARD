"""Audit an unoptimized, debug-only review APK. This never accepts a release AAB."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import zipfile
if __package__:
    from .audit_android_r8 import (
        ANNOTATION, audit_free_runtime_plugins, audit_no_monetization,
        audit_no_store_bridge, audit_visible_release_version, dex_classes,
    )
else:
    from audit_android_r8 import (
        ANNOTATION, audit_free_runtime_plugins, audit_no_monetization,
        audit_no_store_bridge, audit_visible_release_version, dex_classes,
    )

ROOT=Path(__file__).resolve().parents[1]


def audit(manifest,aapt):
    manifest=manifest.resolve();base=(ROOT/'qa_reports/mobile-review').resolve()
    if not manifest.is_relative_to(base):raise ValueError('Only owned review manifests are supported')
    review=json.loads(manifest.read_text(encoding='utf-8'))
    source=Path(review['source_path']).resolve()
    if (source!=manifest.parent/'source' or review.get('kind')!='isolated_mobile_review'
            or review.get('official_candidate') is not False or review.get('production_changed') is not False
            or review.get('app_id')!='com.gridshard.review250' or review.get('version')!='2.5.0'):
        raise ValueError('Review source and fixed non-production identity required')
    apk=source/'.mobile-debug/android/app/build/outputs/apk/debug/app-debug.apk'
    if apk.is_symlink() or not apk.is_file() or not apk.resolve().is_relative_to(source):
        raise ValueError('Managed debug APK required')
    def dump(*args):
        return subprocess.check_output([str(aapt),'dump',*args,str(apk)] if args[0]!='xmltree' else
            [str(aapt),'dump','xmltree',str(apk),'AndroidManifest.xml'],encoding='utf-8')
    badging=dump('badging');xml=dump('xmltree');permissions=dump('permissions')
    package=re.search(r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging)
    if not package or package.groups()!=('com.gridshard.review250',str(review['version_code']),'2.5.0'):
        raise ValueError('APK identity differs from isolated review')
    if 'android:debuggable' not in xml or not re.search(r'android:debuggable[^\n]*0xffffffff',xml):
        raise ValueError('This audit accepts only a debug artifact, never a release substitute')
    if "application-label:'GRIDSHARD 2.5 TEST'" not in badging:raise ValueError('Visible TEST label required')
    # Reuse the final release's class/plugin/permission exclusions. APK binary
    # XML is decoded by aapt first; scanning its raw UTF-16 bytes as UTF-8 would
    # miss permissions. Debug classes retain their original, unobfuscated names.
    class DecodedManifest:
        def namelist(self):return ['base/manifest/AndroidManifest.xml']
        def read(self,name):return (xml+'\n'+permissions).encode('utf-8')
    with zipfile.ZipFile(apk) as archive:
        plugins=json.loads(archive.read('assets/capacitor.plugins.json'))
        audit_free_runtime_plugins(plugins)
        classes={}
        for name in archive.namelist():
            if re.fullmatch(r'classes[0-9]*\.dex',name):classes.update(dex_classes(archive.read(name)))
        if not classes:raise ValueError('No defined DEX classes')
        audit_no_monetization(DecodedManifest(),plugins,classes,b'')
        for plugin in plugins:
            definition=classes.get('L'+plugin['classpath'].replace('.','/')+';')
            if not definition or '<init>' not in definition['methods'] or ANNOTATION not in definition['annotations']:
                raise ValueError('Review runtime plugin is not discoverable: '+plugin['classpath'])
        html=archive.read('assets/public/index.html').decode('utf-8')
        audit_visible_release_version(html, review['version'])
        audit_no_store_bridge(archive, 'assets/public/')
        if not any('battle_v250_01_sub' in n for n in archive.namelist()):raise ValueError('New battle music absent')
        if not any('menu_v250_devrenin_ufku' in n for n in archive.namelist()):raise ValueError('New menu music absent')
        if not any('recoil_cannon' in n for n in archive.namelist()):raise ValueError('Review candidate artwork absent')
    bridge='client/src/native-store.js'
    if sha256((source/bridge).read_bytes()).hexdigest()!=review['source_sha256'][bridge]:
        raise ValueError('Canonical monetization bridge source was not preserved')
    report=dict(schema_version=1,kind='debug_apk_review_audit',status='passed',apk=str(apk),
        apk_sha256=sha256(apk.read_bytes()).hexdigest(),app_id=package[1],version=package[3],version_code=int(package[2]),
        defined_classes=len(classes),plugins=[p['pkg'] for p in plugins],
        advertising_and_billing_excluded=True,canonical_bridge_source_preserved=True,
        new_music_packaged=True,candidate_review_only=True,release_aab_accepted=False,native_device_accepted=False)
    output=manifest.parent/'apk-audit.json';output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report));return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--aapt',type=Path,required=True);args=p.parse_args();audit(args.manifest,args.aapt)
