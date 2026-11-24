"""Matched offline threshold pilots; preserve combat Current and all live rules."""
import argparse
from dataclasses import replace
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import inspect_long_battles as investigation
from app.game.economy import DEFAULT_CIRCUIT_CREDIT_CONFIG as BASE
from app.game import pressure_current
from check_long_battle_investigation import validate, key

OUTPUT = ROOT / 'docs/planning/long-battle-income-pilots-v1.json'


def source_hashes():
    own = 'tools/probe_long_battle_income.py'
    return {**investigation.source_hashes(), own: hashlib.sha256(
        (ROOT / own).read_bytes().replace(b'\r\n', b'\n')).hexdigest()}


def matrix(parent):
    selected = [r['case'] for r in parent['matches'] if r['arm'] == 'no-combat-current']
    return [(case, multiplier) for case in selected for multiplier in (1.5, 2.0)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    parent = json.loads(investigation.OUTPUT.read_text(encoding='utf-8')); validate(parent)
    original = json.loads(investigation.INPUT.read_text(encoding='utf-8'))
    expected = {key(r['case']): r for r in original['matches']}
    prefixes = {key(r['case']): r['prefix_hash'] for r in parent['matches'] if r['arm'] == 'baseline'}
    rows = []; hashes = source_hashes(); cases = matrix(parent)
    settle = pressure_current.settle_combat_current
    with investigation.review.candidate_catalog():
        for i, (case, multiplier) in enumerate(cases):
            def adjusted_settle(e, side):
                if e.state.elapsed_ms >= investigation.CUTOFF_MS:
                    e.circuit_credit_config = replace(e.circuit_credit_config,
                        damage_current_threshold=BASE.damage_current_threshold*multiplier,
                        defense_current_threshold=BASE.defense_current_threshold*multiplier)
                return settle(e, side)
            # Only the private threshold pair changes, from the same 600s state.
            # Existing partial banks carry over; no balances or progress are reset.
            with patch.object(pressure_current, 'settle_combat_current', adjusted_settle):
                row = investigation.run(case, f'threshold-x{multiplier}', 900, expected[key(case)])
            if row['prefix_hash'] != prefixes[key(case)]:
                raise ValueError('Threshold pilot changed the shared early battle')
            row['threshold_multiplier'] = multiplier; rows.append(row)
            print(f"{i+1}/{len(cases)} {case['support']}/{case['slot']} x{multiplier}: "
                f"{row['seconds']}s {row['reason']}", flush=True)
    if source_hashes() != hashes:
        raise ValueError('Sources changed during pilot')
    report = dict(schema_version=1, release_accepted=False, production_rules_changed=False,
        parent_hash=hashlib.sha256(investigation.OUTPUT.read_bytes()).hexdigest(),
        source_hashes=hashes,
        protocol='The same nine selected 900s stalls. At 600s, 100/50 thresholds become 150/75 or 200/100. Existing partial banks and wallet preserved. Passive 1/3s, cap12, starting7, damage/HP/targets/decks/AI unchanged. Common AFK-off diagnostic after600s. These are proposals, never production settings.',
        matches=rows)
    destination = OUTPUT if args.write else ROOT / 'qa_reports/long-battle-income-pilots.json'
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
