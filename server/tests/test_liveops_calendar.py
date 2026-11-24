from copy import deepcopy
from datetime import timedelta
import pytest
from app.liveops_calendar import LiveopsCalendar,propose,seal,utc,expected_sources
from app.cosmetic_releases import CosmeticReleaseRegistry
from app.module_roster import MODULE_SPECS
from app.season_module_releases import MANIFEST
from app.free_economy_rewards import POLICY
from tools.prepare_s2_reward_draft import build

def reviewed():
    draft=build();p=propose(draft);p=seal({**p,'status':'published'})
    registry=CosmeticReleaseRegistry(draft['cosmetic_catalog'])
    for source,period in expected_sources(utc(p['starts_at'])):
        registry=registry.publish(registry.releases[(source,period)]['id'])
    modules=deepcopy(MANIFEST)
    module=deepcopy(modules['roadmap'][0]['modules'][0])
    module['release_checks']={k:True for k in MANIFEST['policy']['release_requires']}
    modules['roadmap']=[dict(status='published',season_number=2,season_id=p['id'],modules=[module])]
    context=dict(registry=registry,runtime_specs={**MODULE_SPECS,'recoil_cannon':{'id':'recoil_cannon','category':module['category']}},
        module_manifest=modules,economy_policy={**deepcopy(POLICY),'approved_seasons':[p['id']]},server_version='2.5.0')
    return p,context

def test_reviewed_finite_profile_accepts_all_real_source_adapters():
    p,ctx=reviewed();calendar=LiveopsCalendar({'schema_version':1,'periods':[p]})
    assert calendar.ready(p['id'],**ctx)
    assert p['resource_budget']=={'circuit_credits':7140,'flux_shards':525,'module_shards':234}
    assert not calendar.ready('gridshard_2027_01_25',**ctx)

@pytest.mark.parametrize('missing',['draft','runtime','module_checks','source','budget','server','economy'])
def test_missing_any_release_gate_closes_period(missing):
    p,ctx=reviewed()
    if missing=='draft':p=seal({**p,'status':'draft'})
    if missing=='runtime':ctx['runtime_specs']=MODULE_SPECS
    if missing=='module_checks':ctx['module_manifest']['roadmap'][0]['modules'][0]['release_checks']['art']=False
    if missing=='source':ctx['registry'].releases.pop(('weekly_tournament','2027-W03'))
    if missing=='budget':p=seal({**p,'resource_budget':{**p['resource_budget'],'flux_shards':526}})
    if missing=='server':ctx['server_version']='2.4.0'
    if missing=='economy':ctx['economy_policy']['approved_seasons']=[]
    assert not LiveopsCalendar({'schema_version':1,'periods':[p]}).ready(p['id'],**ctx)

def test_draft_has_no_runtime_effect_and_cannot_copy_a_first_season_exception():
    p,ctx=reviewed()
    assert not LiveopsCalendar({'schema_version':1,'periods':[]}).ready(p['id'],**ctx)
    p['season_number']=1;p=seal(p)
    with pytest.raises(ValueError):LiveopsCalendar({'schema_version':1,'periods':[p]})

def test_utc_duration_team_alignment_unknown_adapters_and_hash_are_enforced():
    p,_=reviewed()
    for values in ({'team_starts_at':'2027-01-04T00:00:00Z'},
                   {'ends_at':'2027-01-24T00:00:00Z'},
                   {'source_hashes':{**p['source_hashes'],'invented:event':'0'*64}}):
        changed=seal({**p,**values})
        with pytest.raises(ValueError):LiveopsCalendar({'schema_version':1,'periods':[changed]})
    p['content_hash']='0'*64
    with pytest.raises(ValueError):LiveopsCalendar({'schema_version':1,'periods':[p]})

def test_budget_source_changes_are_not_silently_repriced(monkeypatch):
    from app import liveops_calendar as module
    p,ctx=reviewed();monkeypatch.setattr(module,'budget_sources',lambda:{})
    assert not LiveopsCalendar({'schema_version':1,'periods':[p]}).ready(p['id'],**ctx)

def test_operator_date_alone_never_opens_unprepared_followup(monkeypatch):
    from app.competition_control import followup_season_active, launch_status
    from app import liveops_calendar
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT','2026-12-28T00:00:00Z')
    monkeypatch.setenv('GRIDSHARD_SEASON_AUTO_CYCLES','1')
    monkeypatch.setattr(liveops_calendar,'load_calendar',lambda:LiveopsCalendar({'schema_version':1,'periods':[]}))
    result=launch_status(utc('2026-12-29T00:00:00Z'))
    assert not result['active'] and result['status']=='waiting_for_content'
    assert not followup_season_active(utc('2026-12-29T00:00:00Z'))


def test_followup_presentation_opens_only_with_the_approved_season(monkeypatch):
    from app.competition_control import followup_season_active
    from app import liveops_calendar

    s1 = '2026-11-24T00:00:00Z'
    s2 = '2026-12-28T00:00:00Z'
    monkeypatch.setenv('GRIDSHARD_SEASON_AUTO_CYCLES', '1')
    monkeypatch.setattr(liveops_calendar, 'content_ready', lambda moment, start: start == utc(s2))
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', s1)
    assert not followup_season_active(utc(s1))
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', s2)
    assert not followup_season_active(utc(s2) - timedelta(seconds=1))
    assert followup_season_active(utc(s2))
    assert not followup_season_active(utc(s2) + timedelta(days=28))
