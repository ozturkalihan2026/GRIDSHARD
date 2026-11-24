"""Check source, pairing, resource and pacing evidence; never approve live rules."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import probe_current_bonus_rate as probe
from check_long_battle_investigation import key, validate_rows, validate as validate_parent


def validate_grants(grants, activation_ms, seconds, interval_ms=3000):
    previous = {}
    for grant in grants:
        side = grant['side']; time = grant['at_ms']
        if side not in ('a', 'b') or grant['amount'] != 1 or not activation_ms <= time <= seconds*1000:
            raise ValueError('Invalid paced bonus grant')
        if side in previous and time-previous[side] < interval_ms:
            raise ValueError(f'Paced bonuses are less than {interval_ms/1000:g}s apart')
        previous[side] = time


def summarize(report, candidate_arm='paced-3s'):
    result = {}
    for arm in ('baseline', candidate_arm):
        rows = [r for r in report['matches'] if r['arm'] == arm]
        result[arm] = dict(matches=len(rows), finished=sum(r['finished'] for r in rows),
            core_finishes=sum(r['reason'] in ('core_destroyed', 'simultaneous_core_destroyed') for r in rows),
            core_finishes_by300s=sum(r['seconds'] <= 300 and r['reason'] in ('core_destroyed', 'simultaneous_core_destroyed') for r in rows),
            observed_median_seconds=statistics.median(r['seconds'] for r in rows),
            first_core_damage_observed_median_seconds=statistics.median(
                min(r['first_core_damage_ms'].values())/1000 if r['first_core_damage_ms'] else 900 for r in rows),
            reasons=dict(Counter(r['reason'] for r in rows)))
    pairs = list(zip(report['matches'][::2], report['matches'][1::2]))
    result['pairs'] = dict(count=len(pairs),
        candidate_only_finished=sum(not a['finished'] and b['finished'] for a, b in pairs),
        baseline_only_finished=sum(a['finished'] and not b['finished'] for a, b in pairs),
        different_winner=sum(a['finished'] and b['finished'] and a['winner'] != b['winner'] for a, b in pairs))
    return result


def validate(report, *, interval_ms=3000, expected_source_hashes=None, matrix_factory=None):
    candidate_arm = f'paced-{interval_ms/1000:g}s'
    if report.get('release_accepted') is not False or report.get('production_rules_changed') is not False or report.get('human_win_rate', False) is not False:
        raise ValueError('Offline pacing cannot approve a release or claim human win rates')
    parent_path = probe.investigation.OUTPUT
    parent = json.loads(parent_path.read_text(encoding='utf-8')); validate_parent(parent)
    if report['parent_hash'] != hashlib.sha256(parent_path.read_bytes()).hexdigest():
        raise ValueError('Parent long-fight evidence changed')
    hashes = probe.source_hashes() if expected_source_hashes is None else expected_source_hashes
    if report['source_hashes'] != hashes:
        raise ValueError('Bonus-rate sources changed')
    expected_candidate = dict(interval_ms=interval_ms, first_bonus_immediate=True, max_grant=1,
        attack_threshold=100, defense_threshold=50, passive_interval_ms=3000,
        starting_current=7, cap=12, carry_banks=True, cap_clears_banks=True,
        quiet_tick_can_pay_earned_banks=True)
    if report['candidate'] != expected_candidate:
        raise ValueError(f'Candidate is not the proposed {interval_ms/1000:g}s pacing contract')
    phase = report['phase']; rows = report['matches']
    expected_matrix = (matrix_factory or probe.matrix)(phase, parent)
    if [(r['case'], r['arm']) for r in rows] != expected_matrix:
        raise ValueError('Incomplete paired pacing matrix')
    if phase == 'late':
        baselines = {key(r['case']): r for r in parent['matches'] if r['arm'] == 'baseline'}
        validate_rows(rows, baselines)
    for row in rows:
        if row['phase'] != phase or row['activation_ms'] != (600000 if phase == 'late' else 0):
            raise ValueError('Candidate activation mismatch')
        if row['arm'] == candidate_arm:
            validate_grants(row['paced_grants'], row['activation_ms'], row['seconds'], interval_ms)
        elif row['paced_grants']:
            raise ValueError('Baseline received paced grants')
        if phase == 'late':
            if row['afk_enabled_after600'] is not False:
                raise ValueError('Late AFK diagnostic changed')
            if row['arm'] == candidate_arm:
                for side in ('a', 'b'):
                    grants = sum(g['amount'] for g in row['paced_grants'] if g['side'] == side)
                    if row['stats']['tail'][side]['counters'].get('combat_current', 0) != grants:
                        raise ValueError('Paced grants do not match real Current ledger')
            continue
        case = row['case']; decks, cores = probe.decks_and_cores(case)
        if row['afk_enabled'] is not True or row['horizon_seconds'] != 900 or not 0 < row['seconds'] <= 900:
            raise ValueError('Fresh live-rule horizon mismatch')
        if row['decks'] != {s: list(v) for s, v in decks.items()} or row['cores'] != cores:
            raise ValueError('Fresh deck/core allocation mismatch')
        if row['finished']:
            if row['reason'] == 'core_destroyed':
                if row['winner'] not in ('a', 'b') or row['core_hp']['b' if row['winner'] == 'a' else 'a'] != 0:
                    raise ValueError('Winner does not match destroyed core')
            elif row['reason'] == 'simultaneous_core_destroyed':
                if row['winner'] is not None or any(row['core_hp'].values()):
                    raise ValueError('Simultaneous core finish mismatch')
            elif row['reason'] not in ('player_inactive', 'mutual_inactivity'):
                raise ValueError('Unexpected battle finish')
        elif row['seconds'] != 900 or row['winner'] is not None or row['reason'] is not None:
            raise ValueError('Unfinished match was stopped early')
        for side in ('a', 'b'):
            choices = {k: probe.investigation.review.picks(k, case['level'], case['full']) for k in decks[side]}
            if row['selected'][side] != choices:
                raise ValueError('Module talent choices changed')
            expected_cost = probe.investigation.review.ledger(decks[side],
                {k: case['level'] for k in decks[side]}, choices)
            if row['module_costs'][side] != expected_cost:
                raise ValueError('Synthetic module budget mismatch')
            skills = [f'{i}_{case["core_path"]}' for i in range(3)] if case.get('core_path') else []
            if row['core_skills'][side] != skills:
                raise ValueError('Core skills changed')
            c = row['counts'][side]; wallet = row['ending_current'][side]
            earned = 7 + c.get('passive_current', 0) + c.get('combat_current', 0) + c.get('other_current', 0)
            if earned != wallet['earned'] or c.get('current_spent', 0) != wallet['spent'] or earned-wallet['spent'] != wallet['balance']:
                raise ValueError('Current wallet does not reconcile')
            if sum(row['deployment_cards'][side].values()) != c.get('deployments', 0):
                raise ValueError('Deployment ledger mismatch')
        if row['arm'] == candidate_arm and row['bonus_grants'] != row['paced_grants']:
            raise ValueError('Measured real grants differ from candidate scheduler')
    for a, b in zip(rows[::2], rows[1::2]):
        if a['case'] != b['case']:
            raise ValueError('Comparison has different cases')
        if phase == 'fresh' and any(a[k] != b[k] for k in ('decks', 'cores', 'selected', 'module_costs', 'core_skills')):
            raise ValueError('Compared arms do not share build and budget')
    return summarize(report, candidate_arm)


if __name__ == '__main__':
    for phase, path in probe.OUTPUTS.items():
        print(json.dumps(dict(phase=phase, summary=validate(json.loads(path.read_text(encoding='utf-8')))), ensure_ascii=False))
