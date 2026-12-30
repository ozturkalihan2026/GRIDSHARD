from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path

import pytest

from app import cosmetic_releases as releases
from app.cosmetic_releases import CosmeticReleaseError, CosmeticReleaseRegistry
from app.player_profile import PlayerProfileError, PlayerProfileService
from app.team_service import InMemoryTeamRepository, TeamService, TeamServiceError, team_appearance_unlocked


NOW = datetime(2026,11,2,tzinfo=timezone.utc)


def registry():
    return CosmeticReleaseRegistry(json.loads(releases.CATALOG_PATH.read_text(encoding="utf-8")))


def test_new_cosmetics_start_locked_and_cannot_be_equipped_or_granted_by_legacy_fallback():
    r = registry()
    assert len([i for i in r.items.values() if i['theme'] in {'aurora','solar','abyss'}]) == 15
    for theme in (*releases.S3_ART_THEMES, *releases.S4_ART_THEMES, *releases.S5_ART_THEMES, *releases.S6_ART_THEMES,
                  *releases.S7_ART_THEMES, *releases.S8_ART_THEMES, *releases.S9_ART_THEMES, *releases.S10_ART_THEMES,
                  *releases.S11_ART_THEMES, *releases.S12_ART_THEMES):
        assert {i['field'] for i in r.items.values() if i['theme'] == theme} == releases.PLAYER_FIELDS
    for theme in ('expedition_interlock', 'supply_ward', 'twin_trace', 'supply_union', 'route_union', 'lock_alliance',
                  'linked_shields', 'polar_circuit'):
        assert {i['field'] for i in r.items.values() if i['theme'] == theme} == releases.TEAM_FIELDS
    assert len([i for i in r.items.values() if i.get('inventory_pool')=='shop']) == 4
    assert {i['field'] for i in r.items.values() if i['theme'] == 'resonance_union'} == {'team_emblem_id'}
    assert len(r.used) == 52 and len(r.releases) == 42
    assert all(row['status'] == 'draft' for row in r.releases.values())
    for period in ('gridshard_2027_07_05', 'gridshard_2027_10_18'):
        assert r.reward('season_road', period, 20, {'circuit_credits': 450}) == {'circuit_credits': 450}
    assert r.reward('season_road', 'gridshard_2027_11_22', 20, {'flux_shards': 45}) == {'flux_shards': 45}
    service = PlayerProfileService()
    profile = service.get_or_create("cosmetic-release-new")
    for item in r.items.values():
        if item["field"] in releases.PLAYER_FIELDS:
            argument = "avatar_frame_id" if item["field"] == "avatar_frame_id" else "profile_background_id"
            with pytest.raises(PlayerProfileError):
                service.set_cosmetics(profile.player_id, **{argument: item["id"]})
    assert profile.unlocked_avatar_frame_ids == ("none",)
    assert profile.unlocked_profile_background_ids == ("default",)


def test_locked_team_cosmetics_are_rejected_without_changing_existing_appearance():
    teams = TeamService(InMemoryTeamRepository())
    team_id = teams.create_team(player_id="preview-owner", name="Önizleme Takımı", request_id="create-preview")["team_id"]
    before = deepcopy(teams.get_team(team_id)["cosmetics"])
    fields = {"team_emblem_id":"emblem_id", "team_frame_id":"frame_id", "team_name_color_id":"name_color_id"}
    for item in registry().items.values():
        if item["field"] in fields:
            with pytest.raises(TeamServiceError):
                teams.set_cosmetics(team_id=team_id, owner_id="preview-owner", selections={fields[item["field"]]:item["id"]}, request_id="reject-"+item["id"])
            assert teams.get_team(team_id)["cosmetics"] == before


@pytest.mark.parametrize(('release', 'period', 'theme'), [
    ('s7-supply-union', '2027-07-05', 'supply_union'),
    ('s8-route-union', '2027-08-09', 'route_union'),
    ('s9-lock-alliance', '2027-09-13', 'lock_alliance'),
    ('s10-linked-shields', '2027-10-18', 'linked_shields'),
])
def test_season_team_set_is_delivered_once_and_can_be_equipped(release, period, theme):
    reviewed = registry().publish(release, now=NOW)
    rewards = reviewed.reward('team_tournament', period, 1, {})
    teams = TeamService(InMemoryTeamRepository())
    team_id = teams.create_team('s7-supply-owner', 'Birlik Provası', 'create-s7-team')['team_id']
    selections = {'emblem_id': f'{theme}_sigil', 'frame_id': f'{theme}_team_frame',
                  'name_color_id': f'{theme}_team_name'}
    assert teams.grant_reward_cosmetics(team_id, rewards, grant_id='s7-team-first') == selections
    assert teams.grant_reward_cosmetics(team_id, rewards, grant_id='s7-team-first') == {}
    teams.set_cosmetics(team_id=team_id, owner_id='s7-supply-owner', selections=selections, request_id='equip-s7-team')
    unlocked = team_appearance_unlocked(teams.get_team(team_id)['cosmetics'])
    assert all(unlocked[field].count(value) == 1 for field, value in selections.items())


def test_drafts_do_not_award_and_two_periods_receive_different_real_designs():
    r = registry().reserve("weekly_tournament", "2027-W01", "weekly-2027-01")
    base = {"flux_shards": 10, "avatar_id": "weekly_champion"}
    assert r.reward("weekly_tournament", "2027-W01", 1, base) == base
    r = r.publish("weekly-2027-01", now=NOW)
    first = r.reward("weekly_tournament", "2027-W01", 1, base)
    r = r.reserve("weekly_tournament", "2027-W02", "weekly-2027-02").publish("weekly-2027-02", now=NOW)
    second = r.reward("weekly_tournament", "2027-W02", 1, base)
    assert first["avatar_frame_id"] != second["avatar_frame_id"]
    assert first["profile_background_id"] != second["profile_background_id"]
    assert "avatar_id" not in first and first["flux_shards"] == second["flux_shards"] == 10
    assert base == {"flux_shards": 10, "avatar_id": "weekly_champion"}
    with pytest.raises(CosmeticReleaseError, match="Fresh rewards missing"):
        r.reward("weekly_tournament", "2027-W03", 1, base)


def test_stock_exhaustion_never_wraps_and_a_published_reward_cannot_change():
    r = registry()
    available = sum(i['field'] == 'avatar_frame_id' and i.get('inventory_pool','competition') == 'competition'
                    and 'planned_period' not in i for i in r.items.values())
    for week in range(1, available+1):
        r = r.reserve("weekly_tournament", f"2027-W{week:02}", f"week-{week}").publish(f"week-{week}", now=NOW)
    with pytest.raises(CosmeticReleaseError, match="exhausted"):
        r.reserve("weekly_tournament", f"2027-W{available+1:02}", "week-exhausted")
    modified = deepcopy(r.document)
    modified["releases"][0]["placements"][0]["cosmetics"]["avatar_frame_id"] = "solar_frame"
    with pytest.raises(CosmeticReleaseError):
        CosmeticReleaseRegistry(modified)
    modified = deepcopy(r.document)
    modified["items"][0]["look"]["color"] = "#ffffff"
    with pytest.raises(CosmeticReleaseError, match="Published reward/art changed"):
        CosmeticReleaseRegistry(modified)


def test_renamed_or_recolored_visual_and_wrong_field_or_period_are_rejected():
    doc = deepcopy(registry().document)
    duplicate = {**deepcopy(doc["items"][0]), "id": "renamed_frame", "design_id": "renamed_v1"}
    doc["items"].append(duplicate)
    with pytest.raises(CosmeticReleaseError, match="Duplicate visual"):
        CosmeticReleaseRegistry(doc)
    duplicate["look"]["color"] = "#ffffff"
    with pytest.raises(CosmeticReleaseError, match="Recolor"):
        CosmeticReleaseRegistry(doc)
    with pytest.raises(CosmeticReleaseError):
        registry().reserve("weekly_tournament", "2027-W99", "invalid-week")
    doc = registry().reserve("weekly_tournament", "2027-W01", "wrong-field").document
    doc["releases"][0]["placements"][0]["cosmetics"] = {"avatar_frame_id":"aurora_sigil"}
    with pytest.raises(CosmeticReleaseError, match="field mismatch"):
        CosmeticReleaseRegistry(doc)
    doc["releases"][0]["placements"][0]["cosmetics"] = {"team_emblem_id":"aurora_sigil"}
    with pytest.raises(CosmeticReleaseError, match="player-only source"):
        CosmeticReleaseRegistry(doc)


def test_season_preview_claim_and_retry_use_the_same_frozen_new_cosmetics(monkeypatch):
    service = PlayerProfileService(now_func=lambda: datetime(2026, 11, 2, 12, tzinfo=timezone.utc))
    profile = service.get_or_create("cosmetic-release-season")
    r = registry().reserve("season_road", profile.active_meta_season_id, "season-preview").publish("season-preview", now=datetime(2026,9,1,tzinfo=timezone.utc))
    monkeypatch.setattr(releases, "REGISTRY", r)
    profile.season_xp = 999999
    preview = profile.engagement_view()["reward_track"][-1]
    before_credits = profile.circuit_credits
    service.claim_season_tier(profile.player_id, 40, request_id="season-release-claim")
    receipt = profile.engagement_claim_receipts["season-release-claim"]
    assert receipt["avatar_frame_id"] == preview["avatar_frame_id"]
    assert receipt["profile_background_id"] == preview["profile_background_id"]
    assert receipt["cosmetic_release_id"] == "season-preview"
    assert receipt["avatar_frame_id"] in profile.unlocked_avatar_frame_ids
    assert receipt["profile_background_id"] in profile.unlocked_profile_background_ids
    saved = deepcopy(profile)
    service.claim_season_tier(profile.player_id, 40, request_id="season-release-claim")
    assert profile == saved and profile.circuit_credits > before_credits


def test_scheduled_team_reward_does_not_substitute_or_replay_after_50_other_grants():
    repo = InMemoryTeamRepository()
    teams = TeamService(repo)
    created = teams.create_team(player_id="cosmetic-owner", name="Kutup Denemesi", request_id="create")
    team_id = created["team_id"]
    r = registry().reserve("team_tournament", "2027-01-04", "team-january").publish("team-january", now=NOW)
    reward = r.reward("team_tournament", "2027-01-04", 1, {})
    opened = teams.grant_reward_cosmetics(team_id, reward, grant_id="team-period-first")
    assert set(opened.values()) == {reward[field] for field in releases.TEAM_FIELDS}
    for i in range(55):
        teams.grant_reward_cosmetics(team_id, {}, grant_id=f"other-{i}")
    assert teams.grant_reward_cosmetics(team_id, reward, grant_id="team-period-first") == {}
    assert teams.grant_reward_cosmetics(team_id, reward, grant_id="different-id-same-art") == {}
    actual = teams.get_team(team_id)
    assert "team-period-first" in actual["cosmetics"]["granted_reward_ids"]
    assert "aurora_sigil" in team_appearance_unlocked(actual["cosmetics"])["emblem_id"]


def test_started_period_cannot_be_replaced_and_awarded_mail_keeps_its_snapshot(monkeypatch):
    r = registry().reserve("weekly_tournament", "2026-W01", "old-week")
    with pytest.raises(CosmeticReleaseError, match="already started"):
        r.publish("old-week", now=NOW)
    from app import main as gateway
    r = registry().reserve("weekly_tournament", "2027-W01", "mail-week").publish("mail-week", now=NOW)
    monkeypatch.setattr(releases, "REGISTRY", r)
    profile = PlayerProfileService().get_or_create("cosmetic-frozen-mail")
    assert gateway._queue_competition_reward(profile, source="weekly_tournament", period_id="2027-W01", position=1,
                                            prize={"circuit_credits":100,"chest_tier":"gold","avatar_id":"weekly_champion"})
    saved = deepcopy(profile.reward_inbox)
    assert saved[0]["chest"]["cosmetic_release_id"] == "mail-week"
    monkeypatch.setattr(releases, "REGISTRY", registry())
    assert not gateway._queue_competition_reward(profile, source="weekly_tournament", period_id="2027-W01", position=1, prize={})
    assert profile.reward_inbox == saved
