from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app import mastery_progress as mastery, team_shared_goal as goals
from app.catalog_migration import migrate_profile_roster
from app.game.models import BattleEvent, BattleStatus
from app.meta_progression import MetaProgressionService
from app.player_profile import PlayerProfile
from app.team_service import InMemoryTeamRepository, TeamService

START = datetime(2027, 4, 19, tzinfo=timezone.utc)
PERIOD = "gridshard_2027_04_19"
OWNER = "s5-pilot"


def test_small_team_can_complete_and_former_member_keeps_one_personal_reward(monkeypatch):
    monkeypatch.setattr(goals, "active_period", lambda when: PERIOD if when < START + timedelta(days=28) else None)
    service = TeamService(InMemoryTeamRepository())
    team = service.create_team(OWNER, "İkmal Birliği", "s5-team")["team_id"]
    assert goals.target_for(1) == 5 and goals.target_for(30) == 32
    battle = SimpleNamespace(status=BattleStatus.FINISHED, season_id=PERIOD, match_type="arena_ai",
                            winner_player_id=OWNER, finish_reason="core_destroyed", is_draw=False,
                            account_player_ids=(OWNER,), player_team_ids={OWNER: team})
    pilot = PlayerProfile(player_id=OWNER, display_name="İkmal Pilotu")
    for day in range(5):
        when = START + timedelta(days=day)
        battle.battle_id = f"battle-{day}"
        assert goals.record(service, battle, when)
        assert not goals.record(service, battle, when + timedelta(hours=1))
    document = service.repository.load()
    del document["teams"][team]
    service.repository.save(document)
    new = service.create_team(OWNER, "İkinci Devre", "s5-team-two")["team_id"]
    battle.player_team_ids[OWNER] = new
    battle.battle_id = "next-team-battle"
    assert not goals.record(service, battle, START + timedelta(days=6))
    end = START + timedelta(days=28)
    assert goals.view(service, pilot, end)["pending"] == [PERIOD]
    credits = pilot.circuit_credits
    receipt = goals.claim(service, pilot, PERIOD, end, lambda: None)
    assert goals.claim(service, pilot, PERIOD, end, lambda: None) == receipt
    assert pilot.circuit_credits == credits + 120


def test_completed_goal_pays_each_contributor_once_including_single_contribution(monkeypatch):
    monkeypatch.setattr(goals, 'active_period', lambda when: PERIOD if when < START + timedelta(days=28) else None)
    service = TeamService(InMemoryTeamRepository())
    team = service.create_team(OWNER, 'İkmal Birliği', 'supply-team')['team_id']
    one, helper, idle = 'single-contribution', 'helper', 'idle-member'
    for member in (one, helper, idle):
        service.join_team(member, team, f'apply-{member}')
        service.review_application(team_id=team, owner_id=OWNER, applicant_id=member, accept=True, request_id=f'approve-{member}')

    profiles = {member: PlayerProfile(player_id=member, display_name=member) for member in (OWNER, one, helper, idle)}

    def win(member, day):
        battle = SimpleNamespace(status=BattleStatus.FINISHED, season_id=PERIOD, match_type='arena_ai',
                                 winner_player_id=member, finish_reason='core_destroyed', is_draw=False,
                                 account_player_ids=(member,), player_team_ids={member: team}, battle_id=f'{member}-{day}')
        assert goals.record(service, battle, START + timedelta(days=day))

    win(one, 0)
    assert not goals.view(service, profiles[one], START)['current']['completed']
    with pytest.raises(ValueError):
        goals.claim(service, profiles[one], PERIOD, START, lambda: None)
    for day in range(7):
        win(OWNER, day)
    for day in range(3):
        win(helper, day)
    now = START + timedelta(days=6)
    current = goals.view(service, profiles[one], now)['current']
    assert current['completed'] and current['total'] == current['target'] == 11
    assert current['personal'] == current['personal_required'] == 1
    with pytest.raises(ValueError):
        goals.claim(service, profiles[idle], PERIOD, now, lambda: None)
    for member in (OWNER, one, helper):
        profile = profiles[member]
        assert goals.view(service, profile, now)['pending'] == [PERIOD]
        credit, flux = profile.circuit_credits, profile.flux_shards
        first = goals.claim(service, profile, PERIOD, now, lambda: None)
        assert goals.claim(service, profile, PERIOD, now, lambda: None) == first
        assert (profile.circuit_credits, profile.flux_shards) == (credit + 120, flux + 9)
        view = goals.view(service, profile, now)
        assert not view['pending'] and view['current']['claimed']


def test_mastery_requires_real_repair_rescue_and_shield_defense(monkeypatch):
    monkeypatch.setattr(mastery, "available", lambda _: True)
    pilot = PlayerProfile(player_id=OWNER, display_name="Ustalık Pilotu")
    repair = SimpleNamespace(instance_id="helper", definition=SimpleNamespace(id="repair"), hp=80)
    shield = SimpleNamespace(instance_id="saved", definition=SimpleNamespace(id="shield"), hp=76)
    read = SimpleNamespace(status=BattleStatus.FINISHED, match_type="local_test", winner_player_id=OWNER,
                           finish_reason="core_destroyed", is_draw=False, account_player_ids=(OWNER,),
                           battle_id="s5-battle", players={OWNER: SimpleNamespace(modules={"helper":repair, "saved":shield})},
                           events=[
                               BattleEvent("module_repaired", 3000, {"player_id":OWNER, "source_module_id":"helper",
                                   "target_module_id":"saved", "repair":66, "hp_before":10}),
                               BattleEvent("attack_performed", 8000, {"target_player_id":OWNER,
                                   "target_module_id":"saved", "reduced_damage":42}),
                           ])
    assert not mastery.observe(pilot, read, START)
    read.match_type = "arena_ai"
    assert mastery.observe(pilot, read, START)
    assert not mastery.observe(pilot, read, START)
    assert all(item["completed"] for item in mastery.view(pilot, START)["goals"])
    with pytest.raises(OSError):
        mastery.claim(pilot, START, lambda: (_ for _ in ()).throw(OSError("write failed")))
    assert mastery.view(pilot, START)["can_claim"]
    receipt = mastery.claim(pilot, START, lambda: None)
    assert mastery.claim(pilot, START, lambda: None) == receipt


def test_reset_coupon_waits_for_legacy_free_reset_and_is_consumed_once():
    pilot = PlayerProfile(player_id=OWNER, display_name="Ustalık Pilotu")
    migrate_profile_roster(pilot)
    pilot.mastery_state = {"receipt": {"earned": True}}
    pilot.module_talents = {"laser": {"0": "power"}, "shield": {"0": "power"}}
    pilot.retired_rules_archive["module_v7_reselection"] = {
        "laser": {"available": True, "paid_tiers": ["0"], "free_tiers": []},
    }
    service = MetaProgressionService()
    flux = pilot.flux_shards
    assert service.reset_module_talents(pilot, "laser", "legacy-free")["transition_free"]
    assert mastery.has_reset_coupon(pilot)
    receipt = service.reset_module_talents(pilot, "shield", "use-coupon")
    assert receipt["reset_coupon_used"] and receipt["flux_shards_spent"] == 0
    assert service.reset_module_talents(pilot, "shield", "use-coupon") == receipt
    assert pilot.flux_shards == flux
    assert not mastery.has_reset_coupon(pilot)
