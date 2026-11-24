"""Same-rarity / same-Current Ray Cannon control for the broad CARD-01 matrix."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.balance_recoil_cannon import ROOT, SOURCES, IDENTITY, cases, run_case, summarize
from tools.recoil_cannon_candidate import candidate_catalog

OUTPUT = ROOT/'docs/planning/recoil-cannon-rare-reference-v1.json'


def matrix():
    return [c for c in cases(1) if c['axis'] in ('cores', 'budget') or
            (c['axis'] == 'synergies' and c['support'] in ('repair-protection', 'haste-amplifier')
             and c['counter'] in ('pierce', 'repeat'))]


def main():
    rows = []
    selected = matrix()
    with candidate_catalog():
        for index, case in enumerate(selected):
            rows.append(dict(case=case, candidate=run_case(case, IDENTITY), reference=run_case(case, 'railgun')))
            if (index+1) % 10 == 0:
                print(f'{index+1}/{len(selected)} rare-reference pairs complete', flush=True)
    report = dict(schema_version=1, production_changed=False, release_accepted=False, matches=len(rows)*2,
        protocol='Same shared runner, no purchased talents/core skills. Railgun: rare / Arena3 / 4 Current, matching acquisition and upgrade prices. Different target/armor mechanics retained.',
        limitation='Fixed AI diagnostic, one seed and synthetic item-bound fragments. No human win-rate claim.',
        source_hashes={p: hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in (*SOURCES, 'tools/balance_recoil_rare_reference.py')},
        summary=summarize(rows), pairs=rows)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report['summary']['all']), flush=True)


if __name__ == '__main__':
    main()
