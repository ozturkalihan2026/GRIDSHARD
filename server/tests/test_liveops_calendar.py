from copy import deepcopy
from datetime import timedelta
import pytest
from app.liveops_calendar import LiveopsCalendar,propose,seal,utc
from app.cosmetic_releases import CosmeticReleaseRegistry
from app.module_roster import MODULE_SPECS
from app.season_module_releases import MANIFEST
from app.free_economy_rewards import POLICY
from tools.prepare_liveops_calendar import stage_rewards
from tools.prepare_s2_reward_draft import build

def reviewed():
    draft=build();p=propose(draft);p=seal({**p,'status':'published'})
    registry=CosmeticReleaseRegistry(stage_rewards(draft, p, now=utc(p['starts_at']) - timedelta(days=7)))
    modules=deepcopy(MANIFEST)
    module=deepcopy(modules['roadmap'][0]['modules'][0])
    module['release_checks']={k:True for k in MANIFEST['policy']['release_requires']}
    modules['roadmap']=[dict(status='published',season_number=2,season_id=p['id'],modules=[module])]
    context=dict(registry=registry,runtime_specs={**MODULE_SPECS,'recoil_cannon':{'id':'recoil_cannon','category':module['category']}},
        module_manifest=modules,economy_policy={**deepcopy(POLICY),'approved_seasons':[p['id']]},server_version='2.5.0')
    return p,context

def test_reviewed_finite_profile_accepts_all_real_source_adapters():
    p,ctx=reviewed();reviewed_calendar=LiveopsCalendar({'schema_version':1,'periods':[p]})
    assert reviewed_calendar.ready(p['id'],**ctx)
    assert p['resource_budget']=={'circuit_credits':7140,'flux_shards':525,'module_shards':234}
    assert not reviewed_calendar.ready('gridshard_2027_01_25',**ctx)
    assert ctx['registry'].reward('season_road',p['id'],40,{})['avatar_frame_id'] == 'magnetic_bridge_frame'
    assert ctx['registry'].reward('team_tournament','2026-12-28',1,{})['team_emblem_id'] == 'solar_sigil'
    assert ctx['registry'].reward('weekly_tournament','2026-W53',1,{})['module_definition_id'] == 'armor'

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


def test_s7_opens_after_two_weeks_and_s6_closeout(monkeypatch):
    from app import competition_control as control, first_season_profile as first, liveops_calendar as calendar
    from app import weekly_event_calendar as events
    from tools.prepare_s2_reward_draft import published_s1_catalog

    s1, _ = published_s1_catalog()
    next_season = calendar.load_calendar().next_season
    template, _ = reviewed()
    s6_end = utc('2027-06-21T00:00:00Z')
    s7_start = utc('2027-07-05T00:00:00Z')

    def period(number, start):
        return seal({**template, 'season_number': number, 'id': start.strftime('gridshard_%Y_%m_%d'),
                     'starts_at': start.isoformat(), 'team_starts_at': start.isoformat(),
                     'ends_at': (start + timedelta(days=28)).isoformat(),
                     'source_hashes': {f'{source}:{key}': '0' * 64 for source, key in calendar.expected_sources(start)}})

    s6 = period(6, s6_end - timedelta(days=28))
    s7 = period(7, s7_start)
    plan = {'schema_version': 1, 'periods': [s6], 'next_season': next_season}
    unpublished = LiveopsCalendar(plan)
    monkeypatch.setattr(calendar, 'load_calendar', lambda: unpublished)
    monkeypatch.setattr(events, 'load_calendar', lambda: unpublished)
    monkeypatch.setattr(first, 'PROFILE', s1)
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', s1['starts_at'])
    monkeypatch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', s1['starts_at'])
    assert s7_start - s6_end == timedelta(days=14)
    last_rest_moment = s7_start - timedelta(microseconds=1)
    for moment in [*(s6_end + timedelta(days=day) for day in range(14)), last_rest_moment]:
        for team in (False, True):
            status = control.launch_status(moment, team=team)
            assert status['intermission'] and not status['active'] and utc(status['starts_at']) == s7_start
        assert events.current_period(events.STORM, moment) is None
    assert not control.launch_status(s7_start)['active']

    published = LiveopsCalendar({**plan, 'periods': [s6, s7]})
    monkeypatch.setattr(calendar, 'load_calendar', lambda: published)
    monkeypatch.setattr(events, 'load_calendar', lambda: published)
    monkeypatch.setattr(control, '_s1_closeout_verified', True)
    monkeypatch.setattr(control, '_followup_closeouts', set())
    monkeypatch.setattr(calendar, 'content_ready', lambda *_: False)
    assert not control.launch_status(s7_start)['active']
    control.confirm_followup_closeout(s6['id'])
    assert not control.launch_status(s7_start)['active']
    monkeypatch.setattr(calendar, 'content_ready', lambda *_: True)
    assert not control.launch_status(last_rest_moment)['active']
    assert control.launch_status(s7_start)['season_number'] == 7
    assert control.launch_status(s7_start)['active'] and control.launch_status(s7_start, team=True)['active']
    assert events.current_period(events.STORM, s7_start)['id'] == s7['id']
    with pytest.raises(ValueError, match='approved intermission'):
        LiveopsCalendar({**plan, 'periods': [s6, period(7, s7_start - timedelta(days=7))]})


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


def test_reviewed_followup_automatically_joins_s1_and_s2_without_moving_s1(monkeypatch):
    from app import competition_control, cosmetic_releases, first_season_profile as first, free_economy_rewards as economy
    from app import liveops_calendar as calendar, module_roster, season_module_releases, version
    from app.competition_control import launch_status, followup_season_active
    from app.competition_cycle import cycle_for_id, weekly_cycle
    from app.player_profile import PlayerProfile, PlayerProfileService, season_descriptor
    from tools.prepare_s2_reward_draft import published_s1_catalog

    s1_profile, s1_registry = published_s1_catalog()
    followup, context = reviewed()
    s1_start = utc(s1_profile['starts_at'])
    s1_end = s1_start + timedelta(days=28)
    s2_start = utc(followup['starts_at'])
    s2_end = utc(followup['ends_at'])
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', s1_profile['starts_at'])
    monkeypatch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', s1_profile['starts_at'])
    monkeypatch.setenv('GRIDSHARD_SEASON_AUTO_CYCLES', '1')
    monkeypatch.setenv('GRIDSHARD_FREE_ECONOMY_FROM', followup['starts_at'])
    monkeypatch.setattr(first, 'PROFILE', s1_profile)
    monkeypatch.setattr(first, 'REGISTRY', s1_registry)
    document = LiveopsCalendar({'schema_version':1,'periods':[followup]})
    monkeypatch.setattr(calendar, 'load_calendar', lambda: document)
    monkeypatch.setattr(version, 'VERSION', '2.5.0')
    monkeypatch.setattr(economy, 'POLICY', context['economy_policy'])
    monkeypatch.setattr(cosmetic_releases, 'REGISTRY', context['registry'])
    monkeypatch.setattr(module_roster, 'MODULE_SPECS', context['runtime_specs'])
    monkeypatch.setattr(season_module_releases, 'MANIFEST', context['module_manifest'])

    assert season_descriptor(s1_end - timedelta(seconds=1))['name_tr'] == 'Sezon 1'
    assert launch_status(s1_end)['status'] == 'waiting_for_content'
    assert not launch_status(s2_start - timedelta(seconds=1), team=True)['active']
    assert first.fixed_road_for(s1_profile['season_id'])
    assert cycle_for_id('2026-11-24')['ends_at'] == s1_end
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setattr(competition_control, '_s1_closeout_verified', False)
    assert not launch_status(s2_start)['active']
    competition_control.confirm_s1_closeout()
    assert launch_status(s2_start, team=True)['active']
    assert season_descriptor(s2_start)['id'] == followup['id']
    assert season_descriptor(s2_start)['name_tr'] == 'Sezon 2'
    assert weekly_cycle(s2_start)['id'] == '2026-W53'
    assert weekly_cycle(s2_end - timedelta(seconds=1))['id'] == '2027-W03'
    assert cycle_for_id('2026-12-28', team=True)['ends_at'] == s2_end
    assert not followup_season_active(s2_end)

    profile = PlayerProfile(player_id='late-s1-player', display_name='Late Player',
                            active_meta_season_id=s1_profile['season_id'])
    profiles = PlayerProfileService(now_func=lambda: s2_start)
    assert profiles._sync_season(profile)
    assert profile.season_archives[-1]['archived_at'] == '2026-12-22T00:00:00Z'

    context['economy_policy']['approved_seasons'].clear()
    assert launch_status(s2_start)['status'] == 'waiting_for_content'
    assert not launch_status(s2_start, team=True)['active']
