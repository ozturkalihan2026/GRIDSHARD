"""Device review copies must not change the release or capture external files."""
from hashlib import sha256
import json
from pathlib import Path
import pytest
from tools import prepare_mobile_review as review


@pytest.fixture
def review_source(tmp_path,monkeypatch):
    files={
      'package.json':json.dumps({'version':'2.4.0','gridshard':{'androidVersionCode':15}}),
      'client/index.html':'<span id="boot-version" data-version="2.4.0">Sürüm: 2.4.0</span><dd id="ui-build-version">2.4.0</dd>',
      'capacitor.config.js':'const appId = localDebug ? "com.gridshard.localdebug" : "com.gridshardgame.app";\nmodule.exports={\nappName: "GRIDSHARD",\n};',
      'server/app/version.py':'VERSION = "2.4.0"\n',
      'server/data/game_updates.json':'[{"version":"2.4.0","body_tr":"Eski","body_en":"Old"}]',
      'client/src/canon-data.js':'globalThis.GRIDSHARD_CANON_MODULES=Object.freeze([]);',
      'client/src/native-store.js':'// retain monetization source',
    }
    for name,data in files.items():
        target=tmp_path/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(data,encoding='utf-8')
    monkeypatch.setattr(review,'ROOT',tmp_path)
    monkeypatch.setattr(review,'release_files',lambda:[tmp_path/name for name in files])
    return tmp_path,{p:(tmp_path/p).read_bytes() for p in files}


def test_review_changes_only_the_copy_and_retains_original_identity_and_payment_source(review_source):
    root,original=review_source
    source=review.prepare()
    assert source.is_relative_to(root/'qa_reports/mobile-review')
    assert all((root/p).read_bytes()==data for p,data in original.items())
    assert json.loads((source/'package.json').read_text(encoding='utf-8'))['version']=='2.5.0'
    assert (source/'client/src/native-store.js').read_bytes()==original['client/src/native-store.js']
    evidence=json.loads((source.parent/'review-manifest.json').read_text(encoding='utf-8'))
    assert evidence['official_candidate'] is False and evidence['production_changed'] is False
    assert evidence['app_id']=='com.gridshard.review250' and not evidence['release_accepted']
    assert evidence['source_sha256']=={p:sha256(data).hexdigest() for p,data in original.items()}


def test_external_input_is_rejected_without_copying_it(review_source,tmp_path,monkeypatch):
    root,_=review_source
    outside=tmp_path.parent/(tmp_path.name+'-external.key');outside.write_bytes(b'never-copy-this')
    monkeypatch.setattr(review,'release_files',lambda:[outside])
    with pytest.raises(ValueError):review.prepare()
    assert not any(p.name==outside.name for p in (root/'qa_reports').rglob('*'))


def test_a_concurrent_edit_is_kept_and_invalidates_the_review_manifest(review_source,monkeypatch):
    root,_=review_source;copy=review.shutil.copyfile
    def concurrent(source,target):
        result=copy(source,target)
        if source==root/'package.json':source.write_text('{"a_user_edit":true}',encoding='utf-8')
        return result
    monkeypatch.setattr(review.shutil,'copyfile',concurrent)
    with pytest.raises(ValueError,match='Source changed'):review.prepare()
    assert json.loads((root/'package.json').read_text(encoding='utf-8'))=={'a_user_edit':True}
    assert not list((root/'qa_reports').rglob('review-manifest.json'))
