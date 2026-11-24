"""2.5s pilot using exactly the 3s cases and validated recorded baselines. Offline."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))
import probe_current_bonus_rate as reference
from check_current_bonus_rate import validate as validate_reference
from current_bonus_rate_candidate import BonusRateCandidate

ARM = 'paced-2.5s'
OUTPUTS = {phase: ROOT/f'docs/planning/current-bonus-rate-2500-{phase}-v1.json' for phase in reference.OUTPUTS}
SOURCES = (*reference.SOURCES, 'tools/probe_current_bonus_2500.py')


def source_hashes():
    return {p: hashlib.sha256((ROOT/p).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for p in SOURCES}


def matrix(phase, parent):
    return [(case, ARM if arm == 'paced-3s' else arm) for case, arm in reference.matrix(phase, parent)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=tuple(OUTPUTS), required=True)
    parser.add_argument('--write', action='store_true'); parser.add_argument('--limit', type=int)
    args = parser.parse_args()
    if args.limit is not None and (args.limit < 1 or args.write):
        parser.error('limit must be positive and cannot replace durable evidence')
    path = reference.OUTPUTS[args.phase]
    old = json.loads(path.read_text(encoding='utf-8')); validate_reference(old)
    original = json.loads(reference.investigation.INPUT.read_text(encoding='utf-8'))
    expected = {reference.key(r['case']): r for r in original['matches']}
    pairs = list(zip(old['matches'][::2], old['matches'][1::2]))
    if args.limit:
        pairs = pairs[:args.limit]
    hashes = source_hashes(); roster = deepcopy(reference.MODULE_SPECS); rows = []

    def paced_candidate(**kwargs):
        return BonusRateCandidate(interval_ms=2500, **kwargs)

    with reference.investigation.review.candidate_catalog(), patch.object(reference, 'BonusRateCandidate', paced_candidate):
        for index, (baseline, _) in enumerate(pairs):
            case = baseline['case']
            # The reference runner's arm name only enables the candidate hook.
            # Its battle seed contains the case, never the arm or interval.
            row = reference.run_late(case, 'paced-3s', expected[reference.key(case)]) if args.phase == 'late' else reference.run_fresh(case, 'paced-3s')
            row['arm'] = ARM
            rows.extend((deepcopy(baseline), row))
            print(f'{index+1}/{len(pairs)} {args.phase}/{case["axis"]}/L{case["level"]}: '
                f'{row["seconds"]}s {row["reason"]}', flush=True)
    if hashes != source_hashes() or reference.MODULE_SPECS != roster:
        raise ValueError('Sources or production roster changed')
    report = dict(schema_version=1, phase=args.phase, release_accepted=False, production_rules_changed=False,
        source_hashes=hashes, parent_hash=old['parent_hash'],
        reference_3s_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        candidate={**old['candidate'], 'interval_ms': 2500},
        new_runs=len(pairs), reused_baselines=len(pairs),
        protocol='Same cases/seeds/decks/skills/costs and scheduling as the validated 3s report. Only interval2500 replaces3000. Baselines copied verbatim from current-source evidence, not rerun. Fresh AFK on throughout; late common AFK-off after600s. Offline only, censor900s, no human balance approval.',
        matches=rows)
    destination = OUTPUTS[args.phase] if args.write else ROOT/f'qa_reports/bonus-2500-{args.phase}-smoke.json'
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
