import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import zipfile

import pytest

spec = importlib.util.spec_from_file_location('android_r8_audit', Path(__file__).parents[1] / 'audit_android_r8.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def table_fixture(visibility=1, descriptor='Lsample/Plugin;'):
    """Minimal DEX tables; references alone must not count as defined classes."""
    data = bytearray(172)
    data[:8] = b'dex\n037\0'
    put = lambda at, value: struct.pack_into('<I', data, at, value)
    put(40, 0x12345678)
    put(56, 3); put(60, 112)
    put(64, 2); put(68, 124)
    put(88, 1); put(92, 132)
    put(96, 1); put(100, 140)
    for i, string in enumerate((descriptor, audit.ANNOTATION, '<init>')):
        put(112 + i * 4, len(data))
        data.extend(bytes([len(string)]) + string.encode() + b'\0')
    put(124, 0); put(128, 1)
    put(136, 2)  # method name string index
    annotation = len(data); data.extend(bytes([visibility, 1, 0]))
    while len(data) % 4:
        data.append(0)
    annotation_set = len(data); data.extend(struct.pack('<II', 1, annotation))
    directory = len(data); data.extend(struct.pack('<IIII', annotation_set, 0, 0, 0))
    class_data = len(data); data.extend(bytes([0, 0, 1, 0, 0, 1, 0]))
    put(160, directory); put(164, class_data); put(32, len(data))
    return bytes(data)


def test_dex_checks_definitions_and_runtime_visibility_not_string_matches():
    classes = audit.dex_classes(table_fixture())
    assert classes['Lsample/Plugin;']['methods'] == {'<init>'}
    assert classes['Lsample/Plugin;']['annotations'] == {audit.ANNOTATION}
    assert audit.ANNOTATION not in classes, 'a referenced type is not necessarily defined'
    assert not audit.dex_classes(table_fixture(visibility=0))['Lsample/Plugin;']['annotations']
    with pytest.raises(ValueError, match='Unsupported'):
        audit.dex_classes(b'not a dex file')


def bundle(tmp_path, *, option=None, resource=True, checksum=None, plugins=None,
           script='', version='2.4.0', settings_version=None, feature_dex=None):
    data = table_fixture()
    metadata = {'version': 'fixture', 'options': {
        'isObfuscationEnabled': True, 'isOptimizationsEnabled': True, 'isShrinkingEnabled': True,
        'isProGuardCompatibilityModeEnabled': False,
        'keepAttributes': {'isRuntimeVisibleAnnotationsKept': True}},
        'resourceOptimization': {'isOptimizedShrinkingEnabled': resource},
        'dexFiles': [{'checksum': checksum or hashlib.sha256(data).hexdigest()}]}
    if option:
        metadata['options'][option] = False
    target = tmp_path / 'test.aab'
    with zipfile.ZipFile(target, 'w') as z:
        z.writestr(audit.R8_METADATA, json.dumps(metadata))
        z.writestr(audit.MAPPING, '# compiler: R8\n')
        z.writestr('base/dex/classes.dex', data)
        z.writestr('base/assets/capacitor.plugins.json', json.dumps(plugins if plugins is not None else [{'classpath':'sample.Plugin'}]))
        z.writestr('base/assets/public/index.html', f'<span id="boot-version" data-version="{version}">Sürüm: {version}</span>'
                   f'<dd id="ui-build-version">{settings_version or version}</dd>')
        z.writestr('base/manifest/AndroidManifest.xml', b'Plain protobuf fixture')
        z.writestr('base/assets/public/bundle.js', script)
        if feature_dex is not None:
            z.writestr('feature/dex/classes.dex', feature_dex)
    return target


@pytest.mark.parametrize('option', ['isObfuscationEnabled', 'isOptimizationsEnabled', 'isShrinkingEnabled'])
def test_disabled_optimizer_is_rejected(tmp_path, option):
    with pytest.raises(ValueError, match='R8 option disabled'):
        audit.audit(bundle(tmp_path, option=option))


def test_resource_optimization_and_metadata_integrity_are_required(tmp_path):
    with pytest.raises(ValueError, match='resource shrinking disabled'):
        audit.audit(bundle(tmp_path, resource=False))
    with pytest.raises(ValueError, match='does not match packaged DEX'):
        audit.audit(bundle(tmp_path, checksum='wrong'))


def test_removed_plugin_annotation_fails_even_with_present_class_and_constructor(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, 'dex_classes', lambda _: {
        'Lsample/Plugin;': {'methods': {'<init>'}, 'annotations': set()}})
    with pytest.raises(ValueError, match='Plugin runtime annotation removed: sample.Plugin'):
        audit.audit(bundle(tmp_path))


def test_stale_bundle_version_cannot_select_previous_policy(tmp_path):
    with pytest.raises(ValueError, match='Packaged release 2.4.0 differs from expected 2.5.0'):
        audit.audit(bundle(tmp_path), expected_version='2.5.0')


@pytest.mark.parametrize('defect', ['missing_package', 'duplicate_classpath', 'store_bridge', 'extra_feature_dex', 'stale_version'])
def test_final_free_bundle_rejects_packaging_regressions(tmp_path, defect):
    plugins = [{'pkg':pkg,'classpath':f'sample.Plugin{i}'}
               for i,pkg in enumerate(audit.POLICY['included_plugins'])]
    script = ''
    feature_dex = None
    if defect == 'missing_package':
        plugins.pop()
    elif defect == 'duplicate_classpath':
        plugins[1]['classpath'] = plugins[0]['classpath']
    elif defect == 'store_bridge':
        script = 'globalThis["GridshardNativeStore"] = {};'
    elif defect == 'extra_feature_dex':
        feature_dex = table_fixture(descriptor='Lcom/android/billingclient/Hidden;')
    message = {
        'missing_package':'runtime plugin set',
        'duplicate_classpath':'runtime plugin set',
        'store_bridge':'Native store bridge implementation packaged',
        'extra_feature_dex':'metadata does not match packaged DEX',
        'stale_version':'Settings identity mismatch',
    }[defect]
    with pytest.raises(ValueError, match=message):
        audit.audit(bundle(tmp_path, version='2.5.0', plugins=plugins, script=script,
                           settings_version='2.4.0' if defect == 'stale_version' else None, feature_dex=feature_dex))


@pytest.mark.parametrize('version, expected', [('2.4.10', False), ('2.5.0', True), ('2.10.0', True), ('3.0.0', True)])
def test_artifact_policy_release_boundary(version, expected):
    assert audit.without_monetization(version) is expected


def free_bundle(tmp_path, manifest=b'plain protobuf manifest fixture'):
    target = tmp_path / 'free.aab'
    with zipfile.ZipFile(target, 'w') as z:
        z.writestr('base/manifest/AndroidManifest.xml', manifest)
    return target


@pytest.mark.parametrize('identifier', [b'com.android.vending.BILLING', b'com.google.android.gms.permission.AD_ID',
                                      b'android.permission.ACCESS_ADSERVICES_TOPICS', b'com.google.android.gms.ads.APPLICATION_ID'])
def test_free_release_rejects_manifest_permission_or_ad_startup(tmp_path, identifier):
    with zipfile.ZipFile(free_bundle(tmp_path, b'\x0a' + identifier)) as z:
        with pytest.raises(ValueError, match='manifest entry'):
            audit.audit_no_monetization(z, [], {}, b'# compiler: R8\n')


@pytest.mark.parametrize('package', audit.FORBIDDEN_PACKAGES)
def test_free_release_rejects_even_obfuscated_sdk_classes(tmp_path, package):
    with zipfile.ZipFile(free_bundle(tmp_path)) as z:
        with pytest.raises(ValueError, match='SDK packaged'):
            audit.audit_no_monetization(z, [], {}, f'{package}Example -> a.b:\r\n'.encode())


def test_free_release_allows_required_non_monetization_services(tmp_path):
    classes = {'Lcom/gridshard/nativeui/GridshardPlayGames;': {}, 'Lcom/google/firebase/messaging/FirebaseMessaging;': {}}
    plugins = [{'pkg':'@capacitor/push-notifications', 'classpath':'com.capacitorjs.plugins.pushnotifications.PushNotificationsPlugin'}]
    with zipfile.ZipFile(free_bundle(tmp_path)) as z:
        audit.audit_no_monetization(z, plugins, classes, b'com.aparajita.capacitor.securestorage.SecureStorage -> a.b:\n')
        with pytest.raises(ValueError, match='plugin packaged'):
            audit.audit_no_monetization(z, [{'pkg':'@capgo/native-purchases', 'classpath':'renamed.Plugin'}], {}, b'')
