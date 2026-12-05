from copy import deepcopy
import json
import pytest
from tools.report_module_balance import OUTPUT,validate,summarize

pytestmark = pytest.mark.usefixtures('archived_module_balance_sources')

def report():return json.loads(OUTPUT.read_text(encoding='utf-8'))

def test_durable_arena_level_matrix_and_separation_are_intact():
    d=report();validate(d)
    assert len(d['matches'])==36 and d['manual_pvp_status']=='no_data'
    assert {r['arena'] for r in d['summary']}=={3,6,9}
    assert {r['level_delta'] for r in d['summary']}=={-2,0,2}
    assert all(r['human_win_rate'] is None and r['selection_rate'] is None for r in d['summary'])

def test_source_staleness_missing_case_and_faked_release_fail():
    d=report()
    for change in ('source','case','release'):
        row=deepcopy(d)
        if change=='source':row['source_hashes']={}
        if change=='case':row['matches'].pop();row['summary']=summarize(row['matches'])
        if change=='release':row['release_accepted']=True
        with pytest.raises(ValueError):validate(row)

def test_duplicate_observation_and_identity_fields_are_rejected():
    rows=report()['matches']
    with pytest.raises(ValueError):summarize([rows[0],rows[0]])
    changed=deepcopy(rows[0]);changed['player_id']='not-allowed'
    with pytest.raises(ValueError):summarize([changed])
