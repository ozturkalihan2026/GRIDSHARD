from copy import deepcopy
from datetime import timedelta
from importlib import import_module
import json
import pytest
from app.liveops_calendar import ROOT,LiveopsCalendar,propose,seal,utc
from app.cosmetic_releases import REGISTRY,CosmeticReleaseRegistry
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


def event_season_draft(number=7):
    return json.loads((ROOT / f'docs/planning/s{number}-liveops-opening-draft-v1.json').read_text(encoding='utf-8'))


def reviewed_event_season(number=7):
    draft = event_season_draft(number)
    draft['cosmetic_catalog'] = REGISTRY.document
    start = utc(draft['starts_at_proposed'])
    profile = propose(draft)
    registry = CosmeticReleaseRegistry(stage_rewards(draft, profile, now=start - timedelta(days=7)))
    context = dict(registry=registry, runtime_specs=MODULE_SPECS, module_manifest=deepcopy(MANIFEST),
                   economy_policy={**deepcopy(POLICY), 'approved_seasons': [profile['id']]},
                   server_version=draft['minimum_server_version'])
    return profile, context


def test_offline_tool_stages_an_event_season_without_publishing_it(tmp_path, monkeypatch):
    import sys
    from tools import prepare_liveops_calendar as tool

    draft = event_season_draft()
    source = tmp_path / 'draft.json'
    tool.write_document(source, draft)
    output = tmp_path / 'qa_reports' / 's7-review'
    monkeypatch.setattr(tool, 'ROOT', tmp_path)
    monkeypatch.setattr(sys, 'argv', ['prepare_liveops_calendar', '--draft', str(source), '--stage-rewards', str(output)])
    monkeypatch.setattr(tool, 'stage_rewards', lambda draft, profile: stage_rewards(
        draft, profile, now=utc(profile['starts_at']) - timedelta(days=7)))
    tool.main()
    written = json.loads((output / 'liveops_calendar_v1.json').read_text(encoding='utf-8'))
    profile = LiveopsCalendar(written).periods[draft['season_id']]
    assert profile['status'] == 'draft' and profile['opening_events'] == draft['opening_events']
    assert profile['resource_budget'] == {'circuit_credits': 6880, 'flux_shards': 486, 'module_shards': 234}
    staged = CosmeticReleaseRegistry(json.loads((output / 'cosmetic_releases_v1.json').read_text(encoding='utf-8')))
    assert len([row for row in staged.releases.values() if row['status'] == 'published']) == 7
    assert len([item for item, release in staged.used.items() if release.startswith('s7-')]) == 9
    assert staged.reward('season_road', profile['id'], 40, {})['avatar_frame_id'] == 'copper_rivet_frame'
    assert staged.reward('season_leaderboard', profile['id'], 1, {})['profile_background_id'] == 'open_gate_background'
    assert staged.reward('team_tournament', '2027-07-05', 1, {})['team_emblem_id'] == 'supply_union_sigil'
    assert staged.reward('weekly_tournament', '2027-W30', 1, {})['avatar_frame_id'] == 'supply_seal_frame'
    for week, module in ((27, 'laser'), (28, 'shield'), (29, 'pulse_cannon')):
        assert staged.reward('weekly_tournament', f'2027-W{week}', 1, {})['module_definition_id'] == module
    assert all(row['status'] == 'draft' for row in REGISTRY.releases.values())


def test_s7_road_bonus_is_paid_once_with_the_frozen_free_economy(monkeypatch):
    from app import cosmetic_releases, free_economy_rewards, player_profile

    season, context = reviewed_event_season()
    player = player_profile.PlayerProfile('season-reward-s7', 'Season Pilot', active_meta_season_id=season['id'])
    start = utc(season['starts_at'])
    monkeypatch.setattr(cosmetic_releases, 'REGISTRY', context['registry'])
    monkeypatch.setattr(player_profile, 'launch_status', lambda _: {'active': True})
    monkeypatch.setattr(free_economy_rewards, 'enabled', lambda _: True)
    monkeypatch.setattr(free_economy_rewards, 'approved_season', lambda _: True)
    free_economy_rewards.pin_season(player, '2027-07-05', moment=start)
    player.season_xp = player_profile.SEASON_REWARD_TRACK[-1]['required_xp']
    service = player_profile.PlayerProfileService(now_func=lambda: start)
    monkeypatch.setattr(service, 'get_or_create', lambda _: player)
    baseline = free_economy_rewards.preview(player, 'season_road', season['id'], '20.currency')
    credits = player.circuit_credits
    request_id = 's7-road-20'

    service.claim_season_tier(player.player_id, 20, request_id=request_id)
    assert player.circuit_credits == credits + baseline['circuit_credits'] + 100
    assert player.engagement_claim_receipts[request_id]['circuit_credits'] == baseline['circuit_credits'] + 100
    service.claim_season_tier(player.player_id, 20, request_id=request_id)
    with pytest.raises(player_profile.PlayerProfileError, match='daha önce'):
        service.claim_season_tier(player.player_id, 20, request_id='s7-road-20-again')
    assert player.circuit_credits == credits + baseline['circuit_credits'] + 100
    service.claim_season_tier(player.player_id, 40, request_id='s7-road-40')
    assert 'copper_rivet_frame' in player.unlocked_avatar_frame_ids
    assert 'copper_rivet_background' in player.unlocked_profile_background_ids


def test_s8_road_bonus_and_closed_road_art_are_delivered_once(monkeypatch):
    from app import cosmetic_releases, free_economy_rewards, player_profile, season_entitlements
    from app.meta_progression import MetaProgressionService, archive_and_soft_reset_season
    from app.reward_delivery import collect_chest

    season, context = reviewed_event_season(8)
    start, end = utc(season['starts_at']), utc(season['ends_at'])
    profile = player_profile.PlayerProfile('s8-road-pilot', 'Season Pilot', active_meta_season_id=season['id'])
    monkeypatch.setattr(cosmetic_releases, 'REGISTRY', context['registry'])
    monkeypatch.setattr(player_profile, 'launch_status', lambda _: {
        'active': True, 'starts_at': season['starts_at'], 'season_number': 8})
    monkeypatch.setattr(free_economy_rewards, 'enabled', lambda _: True)
    monkeypatch.setattr(free_economy_rewards, 'approved_season', lambda _: True)
    free_economy_rewards.pin_season(profile, '2027-08-09', moment=start)
    profile.season_xp = player_profile.SEASON_REWARD_TRACK[-1]['required_xp']
    service = player_profile.PlayerProfileService(now_func=lambda: start)
    monkeypatch.setattr(service, 'get_or_create', lambda _: profile)
    base = free_economy_rewards.preview(profile, 'season_road', season['id'], '20.currency')
    starting_flux = profile.flux_shards
    for _ in range(2):
        service.claim_season_tier(profile.player_id, 20, request_id='s8-road-20')
    assert profile.flux_shards - starting_flux == base['flux_shards'] + 10

    season_entitlements.freeze_earned(profile)
    archive_and_soft_reset_season(profile, 'gridshard_waiting', archived_at=end.isoformat())
    assert archive_and_soft_reset_season(profile, 'gridshard_waiting', archived_at=end.isoformat()) is None
    matches = [entry for entry in profile.reward_inbox if entry['message_id'].endswith(':free:40')]
    mail, = matches
    received = collect_chest(profile, mail, 's8-road-40-collect', end.isoformat())
    meta = MetaProgressionService(now_func=lambda: end)
    artifact = received['chest']['chest_id']
    first = meta.open_chest(profile, artifact, request_id='s8-road-40-open')
    assert meta.open_chest(profile, artifact, request_id='s8-road-40-open') == first
    assert profile.unlocked_avatar_frame_ids.count('broken_prism_frame') == 1
    assert profile.unlocked_profile_background_ids.count('broken_prism_background') == 1


def test_s8_final_week_and_leaderboard_create_one_mail_with_frozen_art(monkeypatch):
    from app import cosmetic_releases, main as gateway
    from app.player_profile import PlayerProfile
    from app.season_competition import LEADERBOARD_PRIZES, WEEKLY_PRIZES
    from app.team_service import InMemoryTeamRepository, TeamService

    season, context = reviewed_event_season(8)
    monkeypatch.setattr(cosmetic_releases, 'REGISTRY', context['registry'])
    teams = TeamService(InMemoryTeamRepository())
    monkeypatch.setattr(gateway, 'team_service', teams)
    monkeypatch.setattr(gateway, 'competition_eligible', lambda _: True)
    monkeypatch.setattr(gateway, 'persist_player_data', lambda _: None)
    pilot = PlayerProfile('s8-prize-pilot', 'Season Pilot')
    standings = [dict(player_id=pilot.player_id, position=1, is_bot=False, matches=1)]
    for source, period, prizes, frame in (
        ('weekly_tournament', '2027-W35', WEEKLY_PRIZES, 'twin_route_stamp_frame'),
        ('season_leaderboard', season['id'], LEADERBOARD_PRIZES, 'night_fortress_frame'),
    ):
        for _ in range(2):
            gateway._close_competition_snapshot({pilot.player_id: pilot}, source, period, standings, prizes)
        message, = (message for message in pilot.reward_inbox if message['source'] == source)
        assert message['chest']['avatar_frame_id'] == frame
        assert teams.competition_reward_state()['closures'][source + ':' + period]['prizes'][0]['avatar_frame_id'] == frame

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


def test_event_opening_requires_the_exact_approved_slots_and_reward_sources(monkeypatch):
    from app import weekly_event_calendar as events

    profile, context = reviewed_event_season()
    identity = profile['id']
    assert profile['new_module_ids'] == []
    assert not LiveopsCalendar({'schema_version': 1, 'periods': [profile]}).ready(identity, **context)
    published = seal({**profile, 'status': 'published'})
    reviewed_calendar = LiveopsCalendar({'schema_version': 1, 'periods': [published]})
    assert not reviewed_calendar.ready(identity, **context)
    monkeypatch.setitem(events.SLOTS, (7, 2), ('breakpoint', 'ready'))
    assert not reviewed_calendar.ready(identity, **context)
    monkeypatch.setitem(events.SLOTS, (7, 3), ('team-supply', 'ready'))
    assert reviewed_calendar.ready(identity, **context)
    assert not reviewed_calendar.ready(identity, **{**context, 'server_version': '2.9.9'})
    assert not reviewed_calendar.ready(identity, **{**context, 'economy_policy': {**POLICY, 'approved_seasons': []}})

    module_context = deepcopy(context['module_manifest'])
    module_context['roadmap'].append({'season_number': 7, 'status': 'published'})
    assert not reviewed_calendar.ready(identity, **{**context, 'module_manifest': module_context})
    with monkeypatch.context() as patch:
        patch.setitem(events.SLOTS, (7, 4), ('gate-defense', 'ready'))
        assert not reviewed_calendar.ready(identity, **context)
    with monkeypatch.context() as patch:
        patch.setitem(events.SLOTS, (7, 3), ('mirror-circuit', 'ready'))
        assert not reviewed_calendar.ready(identity, **context)
    mismatched = seal({**published, 'resource_budget': {**profile['resource_budget'], 'flux_shards': 123}})
    assert not LiveopsCalendar({'schema_version': 1, 'periods': [mismatched]}).ready(identity, **context)
    row = context['registry'].releases.pop(('season_leaderboard', identity))
    assert not reviewed_calendar.ready(identity, **context)
    context['registry'].releases['season_leaderboard', identity] = {**row, 'status': 'draft'}
    assert not reviewed_calendar.ready(identity, **context)


def test_event_opening_cannot_bypass_the_module_or_version_requirement():
    profile, _ = reviewed_event_season()
    for overrides in (
        {'season_number': 6}, {'season_number': 9}, {'minimum_server_version': '2.9.0'},
        {'season_number': 8}, {'season_number': 11, 'minimum_server_version': '2.13.0'},
        {'opening_events': []}, {'opening_events': profile['opening_events'][:1]},
        {'opening_events': [profile['opening_events'][0]] * 2}, {'new_module_ids': ['threshold_shield']},
    ):
        with pytest.raises(ValueError, match='season opening'):
            LiveopsCalendar({'schema_version': 1, 'periods': [seal({**profile, **overrides})]})
    missing_contract = {key: value for key, value in profile.items() if key != 'opening_events'}
    with pytest.raises(ValueError, match='fresh modules'):
        LiveopsCalendar({'schema_version': 1, 'periods': [seal(missing_contract)]})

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
    from app import cosmetic_releases, free_economy_rewards as economy, version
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
    draft, context = reviewed_event_season()
    s7 = seal({**draft, 'status': 'published'})
    plan = {'schema_version': 1, 'periods': [s6], 'next_season': next_season}
    unpublished = LiveopsCalendar(plan)
    monkeypatch.setattr(calendar, 'load_calendar', lambda: unpublished)
    monkeypatch.setattr(events, 'load_calendar', lambda: unpublished)
    monkeypatch.setattr(first, 'PROFILE', s1)
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', s1['starts_at'])
    monkeypatch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', s1['starts_at'])
    monkeypatch.setenv('GRIDSHARD_FREE_ECONOMY_FROM', '2026-12-22T00:00:00Z')
    monkeypatch.setattr(version, 'VERSION', '2.10.0')
    monkeypatch.setattr(cosmetic_releases, 'REGISTRY', context['registry'])
    monkeypatch.setattr(economy, 'POLICY', context['economy_policy'])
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
    ready_slots = [('breakpoint', 2), ('team-supply', 3)]
    for event, week in ready_slots:
        monkeypatch.setitem(events.SLOTS, (7, week), (event, 'ready'))
    assert not control.launch_status(s7_start)['active']
    with monkeypatch.context() as patch:
        patch.setenv('GRIDSHARD_SEASON_STARTS_AT', s7['starts_at'])
        patch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', s7['starts_at'])
        assert not control.launch_status(s7_start)['active']
        assert not control.launch_status(s7_start, team=True)['active']
    monkeypatch.setitem(events.SLOTS, (7, 2), ('breakpoint', 'planned'))
    control.confirm_followup_closeout(s6['id'])
    assert not control.launch_status(s7_start)['active']
    monkeypatch.setitem(events.SLOTS, (7, 2), ('breakpoint', 'ready'))
    assert not control.launch_status(last_rest_moment)['active']
    assert control.launch_status(s7_start)['season_number'] == 7
    assert control.launch_status(s7_start)['active'] and control.launch_status(s7_start, team=True)['active']
    assert events.current_period(events.STORM, s7_start)['id'] == s7['id']
    assert events.current_period('breakpoint', s7_start + events.WEEK)['id'] == s7['id']
    assert events.active_activity_period('team-supply', s7_start + timedelta(days=18))['id'] == s7['id']
    assert not control.launch_status(s7_start + 4 * events.WEEK)['active']
    with monkeypatch.context() as patch:
        patch.setenv('GRIDSHARD_SEASON_STARTS_AT', s7['starts_at'])
        patch.setenv('GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT', s7['starts_at'])
        assert control.launch_status(s7_start, team=True)['season_number'] == 7
        assert control.launch_status(s7_start, team=True)['active']
        assert not control.launch_status(s7_start + 4 * events.WEEK)['active']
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

    # Load the runtime catalog before installing the deliberately partial fixture roster.
    import_module('app.meta_progression')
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
