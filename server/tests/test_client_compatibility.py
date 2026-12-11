import pytest
from fastapi.testclient import TestClient

from app import main as gateway
from app.client_compatibility import health_release_fields


def test_future_runtime_reports_truth_and_preserves_both_installed_client_aliases(monkeypatch):
    monkeypatch.setattr(gateway, "VERSION", "2.5.0")
    response = TestClient(gateway.app).get("/health")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["runtime_release_version"] == "2.5.0"
    assert body["server_release_version"] == "2.3.0"
    assert body["release_version"] == "2.2.1"
    assert body["version"] == "2.1.0-beta.72"
    policy = body["client_compatibility"]
    assert policy["minimum_client_version"] == "2.2.1"
    assert policy["supported_client_versions"] == ["2.2.1", "2.3.0", "2.4.0", "2.5.0"]
    assert {"game.v1", "profile.v1", "season.stock.v1", "season.missions.v1", "reward-inbox.open.v1"} <= set(policy["capabilities"])
    assert body["pvp_protocol_version"] == 2


def test_compatibility_response_is_detached_and_cannot_change_server_policy():
    body = health_release_fields("2.5.0")
    body["client_compatibility"]["supported_client_versions"].clear()
    body["client_compatibility"]["capabilities"].clear()
    assert health_release_fields("2.5.0")["client_compatibility"]["supported_client_versions"] == ["2.2.1", "2.3.0", "2.4.0", "2.5.0"]


def test_patch_build_keeps_reviewed_client_lines_and_supports_its_own_build():
    body = health_release_fields("2.5.1")
    assert body["runtime_release_version"] == "2.5.1"
    assert "2.5.1" in body["client_compatibility"]["supported_client_versions"]
    assert body["client_compatibility"]["supported_client_release_lines"] == ["2.2", "2.3", "2.4", "2.5"]


def test_s4_runtime_keeps_the_installed_s3_client_eligible():
    compatibility = health_release_fields("2.7.0")["client_compatibility"]
    assert "2.6.0" in compatibility["supported_client_versions"]
    assert compatibility["supported_client_release_lines"] == ["2.2", "2.3", "2.4", "2.5", "2.6", "2.7"]


@pytest.mark.parametrize(('version', 'available'), [('2.10.9', False), ('2.11.0', True), ('2.12.0', True)])
def test_copper_dawn_playlist_flag_starts_with_211(monkeypatch, version, available):
    monkeypatch.setattr(gateway, 'VERSION', version)
    response = TestClient(gateway.app).get('/profile/music-release-check/meta-progression')
    assert response.status_code == 200
    assert response.json()['copper_dawn_music_available'] is available
