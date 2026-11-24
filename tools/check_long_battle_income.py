"""Verify threshold proposals against the common baseline; no publication authority."""
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import inspect_long_battles as investigation
from probe_long_battle_income import OUTPUT, matrix, source_hashes
from check_long_battle_investigation import key, summarize, validate as validate_parent, validate_rows


def validate(report):
    if report.get('release_accepted') is not False or report.get('production_rules_changed') is not False:
        raise ValueError('Income proposals cannot approve a release or alter production')
    parent = json.loads(investigation.OUTPUT.read_text(encoding='utf-8'))
    validate_parent(parent)
    if report['source_hashes'] != source_hashes():
        raise ValueError('Income pilot sources changed')
    if report['parent_hash'] != hashlib.sha256(investigation.OUTPUT.read_bytes()).hexdigest():
        raise ValueError('Parent investigation changed')
    rows = report['matches']
    if [(r['case'], r['threshold_multiplier']) for r in rows] != matrix(parent):
        raise ValueError('Incomplete threshold matrix')
    for row in rows:
        if row['arm'] != f"threshold-x{row['threshold_multiplier']}" or row['horizon_seconds'] != 900:
            raise ValueError('Threshold arm or horizon mismatch')
    baselines = {key(r['case']): r for r in parent['matches'] if r['arm'] == 'baseline'}
    validate_rows(rows, baselines)
    return summarize(report)


if __name__ == '__main__':
    print(json.dumps(validate(json.loads(OUTPUT.read_text(encoding='utf-8'))), ensure_ascii=False))
