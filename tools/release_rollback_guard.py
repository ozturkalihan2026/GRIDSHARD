"""Write/read compiled compatibility evidence; never contacts a server or DB."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'))
from app.release_compatibility import compiled_contract,rollback_report
OUTPUT=ROOT/'docs/planning/release250-runtime-contract.json'

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write-contract',action='store_true')
    p.add_argument('--target',type=Path);args=p.parse_args(argv)
    current=compiled_contract()
    if args.write_contract:
        OUTPUT.write_text(json.dumps(current,indent=2)+'\n',encoding='utf-8')
    if args.target:
        report=rollback_report(current,json.loads(args.target.read_text(encoding='utf-8')))
        print(json.dumps(report,indent=2));return 0 if report['compatible'] else 2
    if not args.write_contract and json.loads(OUTPUT.read_text(encoding='utf-8'))!=current:
        raise ValueError('Compiled capability evidence is stale')
    print(json.dumps({'source_build_version':current['build_version'],'intended_release':current['intended_release'],
        'readable_modules':len(current['readable_module_ids']),'readable_cosmetics':len(current['readable_cosmetic_ids']),
        'deployment':False,'automatic_restore':False}));return 0

if __name__=='__main__':raise SystemExit(main())
