from copy import deepcopy
import pytest
from app.release_compatibility import compiled_contract,rollback_report

def test_same_compiled_contract_only_proposes_review_never_a_restore():
    contract=compiled_contract();r=rollback_report(contract,contract)
    assert r['compatible'] and r['action']=='review_and_smoke_test_target'
    assert not r['automatic_restore'] and not r['delete_or_reset_data']

@pytest.mark.parametrize('key',['readable_module_ids','readable_cosmetic_ids','reward_snapshot_versions','reward_kinds','analytics_event_types'])
def test_old_target_missing_new_right_or_decoder_requires_roll_forward(key):
    current=compiled_contract();target=deepcopy(current)
    if key=='reward_snapshot_versions':current[key].append(2)
    else:target[key].pop()
    r=rollback_report(current,target)
    assert not r['compatible'] and r['action']=='pause_new_admissions_and_roll_forward'
    assert r['earned_rights_must_remain_claimable']

def test_migration_bytes_are_never_rewritten_to_make_old_binary_fit():
    current=compiled_contract();target=deepcopy(current)
    target['migrations'][next(iter(target['migrations']))]='0'*64
    assert not rollback_report(current,target)['compatible']

def test_missing_contract_or_free_text_capability_is_rejected():
    with pytest.raises(ValueError):rollback_report(compiled_contract(),{})
    target=compiled_contract();target['analytics_event_types'].append('private free text')
    with pytest.raises(ValueError):rollback_report(compiled_contract(),target)
