"""Run the Daily Circuit Challenge motor proof without a player account."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'server'))

from app.challenge_rules import PLACEMENT_SEED, TIME_LIMIT_MS, play_shield_window


def main():
    accepted = play_shield_window('shield_breaker')
    if not accepted['solved'] or play_shield_window('shield_breaker') != accepted:
        raise SystemExit('The intended solution must succeed deterministically')
    if (play_shield_window('laser')['solved'] or play_shield_window(None)['solved']
            or play_shield_window('shield_breaker', deploy_at_ms=TIME_LIMIT_MS)['solved']):
        raise SystemExit('Unrelated hits, idle runs and commands at the time limit cannot solve the problem')
    print(json.dumps({'problem_id': PLACEMENT_SEED, 'intended_solution': accepted,
                      'negative_controls': ['laser', 'idle', 'time_limit'], 'reward_delivery': False}))


if __name__ == '__main__':
    main()
