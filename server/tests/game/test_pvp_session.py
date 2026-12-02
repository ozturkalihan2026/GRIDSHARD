import pytest

from app.game.battle_pool import default_battle_pool
from app.game.models import (
    BattleCommand,
)
from app.game.pvp_session import (
    PvPSessionError,
    PvPSessionService,
)


def setup_service():
    service = PvPSessionService()
    session = service.create_session("pvp-1")
    service.join("pvp-1", "alice")
    service.join("pvp-1", "bob")
    return service, session


def install_minimal_board(session, player_id):
    engine = session.engine
    engine.grant_module(
        player_id,
        f"{player_id}-core",
        "core",
    )
    engine.set_initial_active_module(
        player_id,
        f"{player_id}-core",
        2,
        1,
    )


def test_join_assigns_two_stable_slots():
    service, session = setup_service()

    assert session.slots["alice"].slot_index == 0
    assert session.slots["bob"].slot_index == 1


def test_local_command_retry_queues_once_and_only_retains_allowed_payload_fields():
    service, session = setup_service()
    service.start("pvp-1")
    command = BattleCommand("alice", "forfeit_battle", {"extra": [1, 2, 3]})
    for _ in range(2):
        service.submit_local_command("pvp-1", "alice", command, "same-request")
    assert session.engine.pending_command_count == 1
    service.step("pvp-1")
    received = [event for event in session.engine.state.events if event.type == "command_received"]
    assert len(received) == 1
    assert received[0].data["payload"] == {}


def test_finished_board_is_visible_while_terminal_result_is_preparing():
    service, session = setup_service()
    service.start("pvp-1")
    session.engine.finish("test")
    session.result_delivery_pending = True
    assert service.snapshot("pvp-1", "alice")["status"] == "finished"
    assert service.reconnect_payload("pvp-1", "alice")["final_result"] is None
    with pytest.raises(PvPSessionError):
        service.final_result_payload("pvp-1", "alice")
    session.result_delivery_pending = False
    assert service.final_result_payload("pvp-1", "alice")["status"] == "finished"


def test_third_player_is_rejected():
    service, session = setup_service()

    with pytest.raises(PvPSessionError):
        service.join("pvp-1", "eve")


def test_rejoin_restores_existing_slot():
    service, session = setup_service()
    service.disconnect("pvp-1", "alice")

    slot = service.join("pvp-1", "alice")

    assert slot.slot_index == 0
    assert slot.connected is True


def test_match_requires_two_players():
    service = PvPSessionService()
    service.create_session("solo")
    service.join("solo", "alice")

    with pytest.raises(PvPSessionError):
        service.start("solo")


def test_impersonation_command_is_rejected():
    service, session = setup_service()
    install_minimal_board(session, "alice")
    install_minimal_board(session, "bob")
    service.start("pvp-1")

    with pytest.raises(PvPSessionError):
        service.submit_command(
            "pvp-1",
            "alice",
            BattleCommand(
                "bob",
                "deploy_module",
                {"definition_id": "laser"},
            ),
        )


def test_authenticated_command_uses_real_engine_queue():
    service, session = setup_service()
    install_minimal_board(session, "alice")
    install_minimal_board(session, "bob")
    session.engine.set_battle_pool("alice", default_battle_pool().module_definition_ids)
    service.start("pvp-1")
    session.engine.state.players["alice"].circuit_credits = 12

    service.submit_command(
        "pvp-1",
        "alice",
        BattleCommand(
            "alice",
            "deploy_module",
            {"definition_id": "laser"},
        ),
    )
    service.step("pvp-1")

    assert any(event.type == "module_placed" for event in session.engine.state.events)


def test_snapshot_hides_opponent_private_economy():
    service, session = setup_service()

    snap = service.snapshot(
        "pvp-1",
        "alice",
    )

    assert "circuit_credits" in snap["players"]["alice"]
    assert "circuit_credits" not in snap["players"]["bob"]


def test_snapshot_is_viewer_scoped_and_deterministic():
    service, session = setup_service()

    first = service.snapshot(
        "pvp-1",
        "alice",
    )
    second = service.snapshot(
        "pvp-1",
        "alice",
    )

    assert first == second
    assert first["viewer_player_id"] == "alice"


def test_snapshot_modules_work_without_an_energy_supply():
    service, session = setup_service()
    install_minimal_board(session, "alice")
    laser = session.engine.grant_module(
        "alice",
        "alice-laser",
        "laser",
    )
    session.engine.set_initial_active_module(
        "alice",
        laser.instance_id,
        1,
        1,
    )

    isolated = session.engine.grant_module(
        "alice",
        "alice-isolated",
        "pulse_cannon",
    )
    session.engine.set_initial_active_module(
        "alice",
        isolated.instance_id,
        0,
        1,
    )

    modules = service.snapshot("pvp-1", "alice")["players"]["alice"]["modules"]
    by_id = {module["instance_id"]: module for module in modules}

    assert by_id["alice-laser"]["operational"] is True
    assert by_id["alice-isolated"]["operational"] is True
    assert all("heat" not in module and "energy_consumption" not in module for module in modules)


def test_events_since_uses_cursor():
    service, session = setup_service()

    session.engine._emit(
        "custom_event",
        {"value": 1},
    )

    first = service.events_since(
        "pvp-1",
        "alice",
        0,
    )
    second = service.events_since(
        "pvp-1",
        "alice",
        first["cursor"],
    )

    assert len(first["events"]) == 1
    assert second["events"] == []
