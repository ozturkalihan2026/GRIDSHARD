"""Verify matched long-fight traces and resource accounting, without release approval."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from inspect_long_battles import INPUT, OUTPUT, CUTOFF_MS, protocol, source_hashes


def key(case):
    return json.dumps(case, sort_keys=True)


def summarize(report):
    groups = {}
    for arm in sorted({r['arm'] for r in report['matches']}):
        rows = [r for r in report['matches'] if r['arm'] == arm]
        groups[arm] = dict(matches=len(rows), finished=sum(r['finished'] for r in rows),
            core_damaged=sum(bool(r['first_core_damage_ms']) for r in rows),
            reasons=dict(Counter(r['reason'] for r in rows)))
    return groups


def validate(report):
    if report.get('release_accepted') is not False or report.get('production_rules_changed') is not False:
        raise ValueError('Investigation cannot approve a release or alter production')
    if report['source_hashes'] != source_hashes():
        raise ValueError('Investigation sources changed')
    if report['input_hash'] != hashlib.sha256(INPUT.read_bytes()).hexdigest():
        raise ValueError('Parent evidence changed')
    original = json.loads(INPUT.read_text(encoding='utf-8'))
    rows = report['matches']
    if [(r['case'], r['arm'], r['horizon_seconds']) for r in rows] != protocol(original):
        raise ValueError('Incomplete investigation matrix')
    baselines = {key(r['case']): r for r in rows if r['arm'] == 'baseline'}
    validate_rows(rows, baselines)
    return summarize(report)


def validate_rows(rows, baselines):
    """Shared clock/ledger/prefix invariants for the isolation and threshold pilots."""
    for row in rows:
        baseline = baselines[key(row['case'])]
        if row['prefix_hash'] != baseline['prefix_hash'] or not row['prefix_hash']:
            raise ValueError('Intervention changed the common pre-600s prefix')
        if row['arm'] in ('baseline', 'long-observation') and not row['baseline_replay_equal']:
            raise ValueError('Instrumentation changed the parent battle')
        if not 0 < row['seconds'] <= row['horizon_seconds']:
            raise ValueError('Invalid observation length')
        if row['finished']:
            if row['reason'] != 'core_destroyed' or row['winner'] not in ('a', 'b'):
                raise ValueError('Ablation ended on something other than combat')
            loser = 'b' if row['winner'] == 'a' else 'a'
            if row['core_hp'][loser] != 0:
                raise ValueError('Finished battle has a living losing core')
        elif row['seconds'] != row['horizon_seconds'] or row['winner'] is not None or row['reason'] is not None:
            raise ValueError('Unfinished observation stopped early')
        for side in ('a', 'b'):
            for window in ('all', 'tail'):
                stats = row['stats'][window][side]; c = stats['counters']
                if sum(stats['live_count_ms'].values()) != c['observed_ms']:
                    raise ValueError('Presence time histogram mismatch')
                if sum(stats['chosen_target_ms'].values()) != c['observed_ms']:
                    raise ValueError('Target time histogram mismatch')
                if c.get('core_blocked_ms', 0) + c.get('core_exposed_ms', 0) != c['observed_ms']:
                    raise ValueError('Core exposure time mismatch')
                if not 0 <= stats['max_exposed_ms'] <= c.get('core_exposed_ms', 0):
                    raise ValueError('Impossible contiguous exposure')
                if sum(stats['damage_targets'].values()) != c.get('attack_hp_damage', 0):
                    raise ValueError('Target HP damage ledger mismatch')
                if sum(stats['deployment_cards'].values()) != c.get('deployments', 0):
                    raise ValueError('Deployment ledger mismatch')
            all_c = row['stats']['all'][side]['counters']
            tail = row['stats']['tail'][side]['counters']
            if any(not 0 <= value <= all_c.get(k, 0) for k, value in tail.items()):
                raise ValueError('Tail counters exceed full observation')
            wallet = row['ending_current'][side]
            # The unchanged default starts at 7; only actual grants count.
            earned = 7 + all_c.get('passive_current', 0) + all_c.get('combat_current', 0) + all_c.get('other_current', 0)
            if earned != wallet['earned'] or all_c.get('current_spent', 0) != wallet['spent']:
                raise ValueError('Current income/spend ledger mismatch')
            if wallet['earned'] - wallet['spent'] != wallet['balance']:
                raise ValueError('Current wallet does not reconcile')
            if row['arm'] == 'no-combat-current' and tail.get('combat_current', 0):
                raise ValueError('Combat Current intervention leaked grants')
            if row['arm'] == 'no-healing' and tail.get('healing', 0):
                raise ValueError('Healing intervention leaked HP')
            if row['arm'] == 'no-rebuild' and tail.get('deployments', 0):
                raise ValueError('Rebuild intervention leaked placements')
            if all_c['observed_ms'] != round(row['seconds']*1000):
                raise ValueError('Combat observation clock mismatch')
            if tail['observed_ms'] != max(0, round(row['seconds']*1000)-CUTOFF_MS):
                raise ValueError('Tail observation clock mismatch')
if __name__ == '__main__':
    print(json.dumps(validate(json.loads(OUTPUT.read_text(encoding='utf-8'))), ensure_ascii=False))
