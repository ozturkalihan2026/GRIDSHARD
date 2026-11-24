"""Verify 2.5s measurements and verbatim baseline reuse against the 3s evidence."""
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import probe_current_bonus_2500 as probe
from check_current_bonus_rate import validate as validate_rate


def validate(report):
    phase = report['phase']; path = probe.reference.OUTPUTS[phase]
    reference = json.loads(path.read_text(encoding='utf-8'))
    validate_rate(reference)
    if report['reference_3s_sha256'] != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ValueError('3s reference changed')
    expected_count = len(reference['matches'])//2
    if report['new_runs'] != expected_count or report['reused_baselines'] != expected_count:
        raise ValueError('New run and reused baseline counts mismatch')
    if report['matches'][::2] != reference['matches'][::2]:
        raise ValueError('Reused baseline differs from the validated reference')
    return validate_rate(report, interval_ms=2500, expected_source_hashes=probe.source_hashes(),
        matrix_factory=probe.matrix)


if __name__ == '__main__':
    for phase, path in probe.OUTPUTS.items():
        print(json.dumps(dict(phase=phase, summary=validate(json.loads(path.read_text(encoding='utf-8')))), ensure_ascii=False))
