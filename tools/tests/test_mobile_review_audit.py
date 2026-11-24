"""Debug review evidence cannot accept billing, missing plugins or a production app."""
from hashlib import sha256
import json
from pathlib import Path
import zipfile
import pytest
from tools import audit_mobile_review as review
from tools.audit_android_r8 import POLICY
from tools.tests.test_android_r8_audit import table_fixture


@pytest.fixture
def apk_fixture(tmp_path,monkeypatch):
    monkeypatch.setattr(review,'ROOT',tmp_path)
    parent=tmp_path/'qa_reports/mobile-review/owned';source=parent/'source';source.mkdir(parents=True)
    bridge=source/'client/src/native-store.js';bridge.parent.mkdir(parents=True);bridge.write_bytes(b'// keep canonical source')
    manifest=parent/'review-manifest.json';manifest.write_text(json.dumps(dict(source_path=str(source),
        kind='isolated_mobile_review',official_candidate=False,production_changed=False,app_id='com.gridshard.review250',
        version='2.5.0',version_code=15,source_sha256={'client/src/native-store.js':sha256(bridge.read_bytes()).hexdigest()})),encoding='utf-8')
    apk=source/'.mobile-debug/android/app/build/outputs/apk/debug/app-debug.apk';apk.parent.mkdir(parents=True)
    plugins=[dict(pkg=p,classpath='sample.Plugin'+str(i)) for i,p in enumerate(POLICY['included_plugins'])]
    state=dict(package='com.gridshard.review250',permissions='android.permission.INTERNET')
    def build(*,extra_sdk=False,missing_plugin=False,bridge_packaged=False,duplicate_plugin=False,wrong_visible_version=False):
        with zipfile.ZipFile(apk,'w') as z:
            z.writestr('AndroidManifest.xml',state['permissions'].encode('utf-16-le'))
            z.writestr('assets/capacitor.plugins.json',json.dumps(plugins+plugins[:1] if duplicate_plugin else plugins))
            for i,row in enumerate(plugins):
                if missing_plugin and i==0:continue
                z.writestr('classes'+(str(i+1) if i else '')+'.dex',table_fixture(descriptor='L'+row['classpath'].replace('.','/')+';'))
            if extra_sdk:z.writestr('classes8.dex',table_fixture(descriptor='Lee/forgr/nativepurchases/NativePurchasesPlugin;'))
            visible='2.4.0' if wrong_visible_version else '2.5.0'
            z.writestr('assets/public/index.html',f'<span id="boot-version" data-version="2.5.0">Sürüm: {visible}</span><dd id="ui-build-version">2.5.0</dd>')
            z.writestr('assets/public/bundle.js','x.GridshardNativeStore={};' if bridge_packaged else 'const x=1;')
            for name in ('battle_v250_01_sub.ogg','menu_v250_devrenin_ufku.ogg','recoil_cannon-ne.webp'):z.writestr('assets/public/'+name,b'fixture')
    def aapt(args,**_kwargs):
        return {'badging':f"package: name='{state['package']}' versionCode='15' versionName='2.5.0'\napplication-label:'GRIDSHARD 2.5 TEST'",
                'xmltree':'A: android:debuggable(0x0101000f)=(type 0x12)0xffffffff\n'+state['permissions'],
                'permissions':state['permissions']}[args[2]]
    monkeypatch.setattr(review.subprocess,'check_output',aapt)
    build();return manifest,build,state,bridge


def test_real_dex_and_decoded_manifest_pass_only_as_debug_evidence(apk_fixture):
    manifest,_,_,_=apk_fixture;result=review.audit(manifest,Path('fixture-aapt'))
    assert result['advertising_and_billing_excluded'] and result['defined_classes']==4
    assert result['release_aab_accepted'] is False and result['native_device_accepted'] is False


@pytest.mark.parametrize('change', ['billing','sdk','bridge','missing_plugin','production_identity','source_deleted','duplicate_plugin','wrong_visible_version'])
def test_review_rejects_realistic_exclusion_and_boundary_failures(apk_fixture,change):
    manifest,build,state,bridge=apk_fixture
    if change=='billing':state['permissions']='com.android.vending.BILLING';build()
    if change=='sdk':build(extra_sdk=True)
    if change=='bridge':build(bridge_packaged=True)
    if change=='missing_plugin':build(missing_plugin=True)
    if change=='production_identity':state['package']='com.gridshardgame.app'
    if change=='source_deleted':bridge.write_bytes(b'')
    if change=='duplicate_plugin':build(duplicate_plugin=True)
    if change=='wrong_visible_version':build(wrong_visible_version=True)
    with pytest.raises(ValueError):review.audit(manifest,Path('fixture-aapt'))
    assert not (manifest.parent/'apk-audit.json').exists()
