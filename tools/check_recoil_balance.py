"""Verify durable CARD-01 evidence, coverage and closed release gates without rerunning matches."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.balance_recoil_cannon import OUTPUT, ROOT, SOURCES, SUPPORTS, DECKS, cases, funded_levels, stats, summarize
from tools.balance_recoil_rare_reference import OUTPUT as RARE_OUTPUT, matrix as rare_matrix


def source_hashes(paths):
    result = {}
    for name in paths:
        raw = (ROOT/name).read_bytes()
        lf = raw.replace(b'\r\n', b'\n')
        # Git checkouts may use LF or CRLF; gameplay text must otherwise match.
        result[name] = {hashlib.sha256(data).hexdigest() for data in (raw, lf, lf.replace(b'\n', b'\r\n'))}
    return result


def validate(report, *, rare_reference=False):
    if report.get('production_changed') is not False or report.get('release_accepted') is not False:
        raise ValueError('Diagnostic cannot approve a production release')
    if report.get('schema_version') != (1 if rare_reference else 2):
        raise ValueError('Unsupported diagnostic schema/seeds')
    if not rare_reference and report.get('seed_count') not in range(1, 5):
        raise ValueError('Unsupported diagnostic schema/seeds')
    expected_cases = rare_matrix() if rare_reference else cases(report['seed_count'])
    pairs = report['pairs']
    if [row['case'] for row in pairs] != expected_cases or report['matches'] != len(pairs)*2:
        raise ValueError('Missing or altered matrix coverage')
    if report['summary'] != summarize(pairs):
        raise ValueError('Summary differs from recorded engine results')
    if not rare_reference and report['candidate_stats'] != [stats(level-1) for level in (1, 15)]:
        raise ValueError('Candidate base stats changed')
    expected_sources = (*SOURCES, 'tools/balance_recoil_rare_reference.py') if rare_reference else SOURCES
    if set(report['source_hashes']) != set(expected_sources):
        raise ValueError('Incomplete source provenance')
    current_hashes = source_hashes(expected_sources)
    for name, expected in report['source_hashes'].items():
        if expected not in current_hashes[name]:
            raise ValueError(f'Source changed since the diagnostic: {name}')
    for row in pairs:
        c = row['candidate']
        if c['slot'] != 'recoil_cannon' or row['reference']['slot'] != ('railgun' if rare_reference else 'pulse_cannon'):
            raise ValueError('Unexpected compared card')
        if c['hp_floor_violations'] or c['shots'] != c['recoil_events'] or not c['deployed']:
            raise ValueError('Candidate firing/HP/deployment invariant failed')
        for variant in ('candidate', 'reference'):
            result = row[variant]
            if not 0 < result['seconds'] <= 900:
                raise ValueError('Invalid match duration')
            case = row['case']; budget = case['budget']; expected = {}
            if budget:
                for side in ('a', 'b'):
                    deck = ((result['slot'], *SUPPORTS[case['support']]) if side == case['slot_side']
                            else DECKS[case['counter']])
                    expected[side] = funded_levels(deck, budget['credits'], budget['pieces'])
            if result['budgets'] != expected:
                raise ValueError('Budget ledger is inconsistent')
    return len(pairs)*2


def main():
    report = json.loads(OUTPUT.read_text(encoding='utf-8'))
    count = validate(report)
    count += validate(json.loads(RARE_OUTPUT.read_text(encoding='utf-8')), rare_reference=True)
    print(f'CARD-01 balance evidence: {count} matches, coverage/source/budgets verified; release remains closed')


if __name__ == '__main__':
    main()
