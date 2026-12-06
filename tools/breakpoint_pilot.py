"""Local Breakpoint rules prototype built on the existing battle engine."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))

from app.game.breakpoint import BreakpointBattle as ServerBattle, DEFENSE, PREPARATION_MS, PUSH_COMMAND
from app.game.engine import TICK_MS
from app.game.models import BattleCommand, BattleStatus


PLAYER = 'pilot'


class BreakpointBattle(ServerBattle):
    def __init__(self):
        super().__init__(battle_id='breakpoint-pilot', player_id=PLAYER)


def simulate(wait_for_current):
    battle = BreakpointBattle()
    player = battle.state.players[PLAYER]
    for tick in range(150_000 // TICK_MS):
        if battle.state.status == BattleStatus.FINISHED:
            break
        if battle.phase == 'preparing' and not wait_for_current:
            battle.enqueue_command(BattleCommand(PLAYER, PUSH_COMMAND, {}))
        if battle.phase != 'preparing' and tick % (2_000 // TICK_MS) == 0 and player.circuit_credits >= 3:
            battle.enqueue_command(BattleCommand(PLAYER, 'deploy_module', {'definition_id': 'laser'}))
        battle.step()
    stages = [(event.type, event.at_ms, event.data) for event in battle.state.events
              if event.type.startswith('breakpoint_')]
    return {'stages': stages, 'winner': battle.state.winner_player_id, 'finished_at_ms': battle.state.finished_at_ms}


if __name__ == '__main__':
    for wait in (False, True):
        print(simulate(wait))
