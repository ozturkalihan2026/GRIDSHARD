"""Compare Storm timing with the arena and the archived 2.6.0 Random Deck pilot."""
import argparse
import json
from datetime import datetime, timezone
from random import Random
from statistics import median

from app import random_deck_event
from app.game.ai import enqueue_ai_actions
from app.game.ai_archetypes import get_ai_archetype
from app.game.catalog import get_module_definition
from app.game.models import BattleStatus
from app.game.pvp_session import PvPSessionService
from app.game.pvp_setup import InitialModulePlacement, PvPSetupPayload

HEAVY = ("plasma_mortar", "missile_launcher", "railgun", "guardian_dome", "buffer_shield", "speed_relay")
LIGHT = ("laser", "pulse_cannon", "shield", "armor", "repair", "amplifier")
COMPARISONS = {
    "siege": HEAVY,
    "rail": ("laser", "pulse_cannon", "railgun", "shield", "repair", "amplifier"),
    "missile": ("laser", "pulse_cannon", "missile_launcher", "shield", "armor", "repair"),
}
LIMIT_MS = 180_000
PILOT_LIMIT_MS = 600_000


def match(seed, mode, player_deck, opponent_deck=LIGHT, *, limit_ms=LIMIT_MS, normalized=False,
          player_archetype="heavy_damage"):
    service = PvPSessionService(inactivity_forfeit_ms=None)
    identity = f"storm-balance-{seed}"
    session = service.create_session(identity, setup_required=True, match_type=mode,
                                     ranked_eligible=False, normalized=normalized)
    for owner, deck in (("heavy", player_deck), ("light", opponent_deck)):
        service.join(identity, owner)
        service.submit_setup(identity, owner, PvPSetupPayload(
            battle_pool_ids=deck, initial_modules=(InitialModulePlacement(f"{owner}-core", "core", 2, 1),)))
        service.set_ready(identity, owner, True)
    service.start(identity)
    engine = session.engine
    cadence = (7, 11, 17)[seed % 3]
    while engine.state.status == BattleStatus.RUNNING and engine.state.elapsed_ms < limit_ms:
        if engine.state.tick % cadence == 0:
            enqueue_ai_actions(engine, "heavy", "light", player_archetype)
            enqueue_ai_actions(engine, "light", "heavy", "balanced")
        engine.step()
    state = engine.state
    return {"seconds": state.elapsed_ms / 1000, "winner": state.winner_player_id, "finish": state.finish_reason}


def pilot_summary(mode, decks):
    games = []
    unequal_cost_matches = 0
    higher_cost_wins = 0
    for seed, (player, opponent) in enumerate(decks):
        outcome = match(seed, mode, player, opponent, limit_ms=PILOT_LIMIT_MS, normalized=True,
                        player_archetype="balanced")
        player_cost = sum(get_module_definition(card).current_cost for card in player)
        opponent_cost = sum(get_module_definition(card).current_cost for card in opponent)
        outcome["deck_current"] = [player_cost, opponent_cost]
        if player_cost != opponent_cost:
            unequal_cost_matches += 1
            higher_cost_side = "heavy" if player_cost > opponent_cost else "light"
            higher_cost_wins += outcome["winner"] == higher_cost_side
        games.append(outcome)
    return {"match_type": mode, "matches": len(games), "finished": sum(bool(game["finish"]) for game in games),
            "median_seconds": median(game["seconds"] for game in games),
            "higher_cost_deck_wins": higher_cost_wins, "unequal_cost_matches": unequal_cost_matches, "results": games}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", choices=("random-260", "storm-280"),
                        help="Run under the selected release's server PYTHONPATH")
    args = parser.parse_args()
    if args.pilot == "random-260":
        # The archived 2.6.0 candidate's own first pilot day and draw rules.
        date = datetime(2027, 1, 25, tzinfo=timezone.utc)
        decks = [(random_deck_event.draw_deck(date, Random(2 * seed)),
                  random_deck_event.draw_deck(date, Random(2 * seed + 1))) for seed in range(24)]
        print(json.dumps(pilot_summary(random_deck_event.MATCH_TYPE, decks), indent=2))
        raise SystemExit(0)
    if args.pilot == "storm-280":
        opponent = get_ai_archetype("balanced").battle_pool_ids
        decks = [(deck, opponent) for deck in (LIGHT, *COMPARISONS.values()) for _ in range(6)]
        print(json.dumps({
            "normal": pilot_summary("local_test", decks),
            "storm": pilot_summary("current_storm", decks),
        }, indent=2))
        raise SystemExit(0)
    result = {}
    for name, deck in COMPARISONS.items():
        result[name] = {"deck_current": {"heavy": sum(get_module_definition(i).current_cost for i in deck),
                                        "light": sum(get_module_definition(i).current_cost for i in LIGHT)}}
        for mode in ("local_test", "current_storm"):
            games = [match(seed, mode, deck) for seed in range(8)]
            result[name][mode] = {"matches": len(games), "finished": sum(bool(row["finish"]) for row in games),
                               "median_seconds": median(row["seconds"] for row in games),
                               "heavy_wins": sum(row["winner"] == "heavy" for row in games), "results": games}
    print(json.dumps(result, indent=2))
