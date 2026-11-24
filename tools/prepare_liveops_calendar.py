"""Prepare an inert follow-up calendar and its staged reward catalog."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'server'))
from app.cosmetic_releases import CosmeticReleaseRegistry
from app.liveops_calendar import LiveopsCalendar, expected_sources, fingerprint, propose, utc

OUTPUT = ROOT / 'docs/planning/s2-liveops-calendar-draft-v1.json'
DRAFT_PATH = ROOT / 'docs/planning/season-2-reward-draft-v1.json'


def build():
    draft = json.loads(DRAFT_PATH.read_text(encoding='utf-8'))
    value = {'schema_version': 1, 'periods': [propose(draft)]}
    LiveopsCalendar(value)
    return value


def stage_rewards(draft, period, *, now=None):
    registry = CosmeticReleaseRegistry(draft['cosmetic_catalog'])
    for key in expected_sources(utc(period['starts_at'])):
        registry = registry.publish(registry.releases[key]['id'], now=now)
        if fingerprint(registry.releases[key]) != period['source_hashes'][':'.join(key)]:
            raise ValueError('Staged reward does not match the reviewed period')
    return registry.document


def write_document(path, document):
    path.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--write', action='store_true')
    action.add_argument('--stage-rewards', type=Path, help='Write a review bundle under qa_reports')
    args = parser.parse_args()
    expected = build()
    if args.write:
        write_document(OUTPUT, expected)
    elif json.loads(OUTPUT.read_text(encoding='utf-8')) != expected:
        raise SystemExit('Calendar proposal is stale')
    if args.stage_rewards:
        output = args.stage_rewards.resolve()
        if (ROOT / 'qa_reports').resolve() not in output.parents:
            parser.error('The staged bundle must be within qa_reports')
        rewards = stage_rewards(json.loads(DRAFT_PATH.read_text(encoding='utf-8')), expected['periods'][0])
        output.mkdir(parents=True, exist_ok=True)
        write_document(output / 'cosmetic_releases_v1.json', rewards)
        write_document(output / 'liveops_calendar_v1.json', expected)
    print(json.dumps({'draft': True, 'periods': len(expected['periods']), 'runtime_activation': False}))


if __name__ == '__main__':
    main()
