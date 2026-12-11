"""Build the offline 2.10.0 source candidate with the verified Season 7 calendar."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from prepare_s7_calendar_review import ROOT, VERSION, prepare_documents, read, verify, write_document
from app.release_announcements import validate as validate_announcements
from package_release import release_files
from prepare_s2_release import patch_identity
from prepare_s4_candidate import CONTINUITY_FILES, iso


RELEASE_ON = datetime(2027, 6, 28, tzinfo=timezone.utc)
NOTES_TR = 'Kırılma Noktası, Takım İkmali hafta sonu hedefi ve Sezon 7 ödülleri takvimleriyle açılır.'
NOTES_EN = 'Breakpoint, the Team Supply weekend goal and Season 7 rewards open on their scheduled dates.'


def stage_notes(destination, opening):
    data = destination / 'server/data'
    updates_path = data / 'game_updates.json'
    updates = read(updates_path)
    updates.append(dict(version=VERSION, release_date=RELEASE_ON.date().isoformat(), publish_at=iso(RELEASE_ON),
                        body_tr=NOTES_TR, body_en=NOTES_EN))
    write_document(updates_path, updates)

    announcement_path = data / 'release_announcements_v1.json'
    announcements = read(announcement_path)
    announcements['announcements'].append(dict(
        notice_id='preview-2-10-0-update', target_version=VERSION, min_server_version='2.9.0',
        status='published', delivery='system_mail', publish_at=iso(RELEASE_ON - timedelta(days=3)),
        expires_at=opening, target_release_on=RELEASE_ON.date().isoformat(), season_starts_on=opening[:10],
        title_tr='2.10.0 güncellemesi yaklaşıyor', title_en='Update 2.10.0 is coming',
        body_tr='2.10.0 güncellemesi 28 Haziran, Sezon 7 açılışı 5 Temmuz için planlandı.',
        body_en='Update 2.10.0 is planned for June 28. Season 7 opens July 5.',
        released_title_tr='Sezon 7 açılışı', released_title_en='Season 7 opening',
        released_body_tr=NOTES_TR, released_body_en=NOTES_EN))
    write_document(announcement_path, validate_announcements(announcements))


SMOKE = """
from datetime import timedelta
from app import competition_control as control, breakpoint_event, liveops_calendar, team_shared_goal
from app.client_compatibility import health_release_fields
from app.version import VERSION

periods = list(liveops_calendar.load_calendar().periods.values())
assert [period['season_number'] for period in periods] == list(range(2, 8))
assert VERSION == '2.10.0'
assert '2.9.0' in health_release_fields(VERSION)['compatible_client_releases']
for period in periods:
    opens = liveops_calendar.utc(period['starts_at'])
    assert liveops_calendar.content_ready(opens, opens), period['id']
s6, s7 = periods[-2:]
first_day = liveops_calendar.utc(s7['starts_at'])
control.confirm_s1_closeout()
assert not control.launch_status(first_day)['active']
control.confirm_followup_closeout(s6['id'])
assert control.launch_status(first_day)['active']
assert breakpoint_event.open_period(first_day + timedelta(days=7)) == s7['id']
assert team_shared_goal.weekend_period(first_day + timedelta(days=18)) == s7['id']
assert not control.launch_status(liveops_calendar.utc(s7['ends_at']))['active']
print('2.10.0 staged sources, 2.9.0 compatibility, and S2–S7 production launch logic verified')
"""


def prepare(previous, destination, version_code):
    if not destination.is_relative_to(ROOT / 'qa_reports') or destination == ROOT / 'qa_reports':
        raise ValueError('Candidate output must stay within a qa_reports subdirectory')
    published_code = read(previous / 'package.json')['gridshard']['androidVersionCode']
    if version_code <= published_code:
        raise ValueError('Candidate version code must be newer than the 2.9.0 package')
    documents, budget = prepare_documents(previous)
    with TemporaryDirectory(prefix='gridshard-s7-candidate-') as runtime:
        report = verify(previous, documents, budget, Path(runtime).resolve())
        destination.mkdir(parents=True, exist_ok=False)
        for path in release_files():
            target = destination / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        for name in CONTINUITY_FILES:
            if Path(name).name not in documents:
                shutil.copyfile(previous / name, destination / name)
        for name, document in documents.items():
            write_document(destination / 'server/data' / name, document)
        patch_identity(destination, VERSION, version_code)
        guard = destination / 'tools/release_guard.py'
        previous_guard = guard.read_text(encoding='utf-8')
        baseline = f'EXPECTED_VERSION="{read(ROOT / "package.json")["version"]}"'
        if previous_guard.count(baseline) != 1:
            raise ValueError('Unexpected source validation version')
        guard.write_text(previous_guard.replace(baseline, f'EXPECTED_VERSION="{VERSION}"'), encoding='utf-8')
        stage_notes(destination, documents['liveops_calendar_v1.json']['periods'][-1]['starts_at'])
        s1_start = read(destination / 'server/data/first_season_launch_v1.json')['starts_at']
        env = dict(os.environ, PYTHONPATH=str(destination / 'server'), GRIDSHARD_RUNTIME_MODE='production',
                   GRIDSHARD_RUNTIME_DATA_DIR=runtime, GRIDSHARD_SEASON_STARTS_AT=s1_start,
                   GRIDSHARD_TEAM_TOURNAMENT_STARTS_AT=s1_start, GRIDSHARD_SEASON_AUTO_CYCLES='1',
                   GRIDSHARD_FREE_ECONOMY_FROM=documents['free_economy_rewards_v1.json']['earliest_effective_at'],
                   GRIDSHARD_PAUSE_NEW_CONTENT='')
        for command in (['tools/prepare_liveops_rewards.py', 'sync'], ['tools/release_guard.py'], ['-c', SMOKE]):
            subprocess.run([sys.executable, *command], cwd=destination, env=env, check=True)
    report.update(source_guard='passed', production_calendar_smoke='passed', android_version_code=version_code)
    write_document(destination.parent / f'{destination.name}-verification.json', report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reviewed_source', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--version-code', type=int, required=True)
    arguments = parser.parse_args()
    prepare(arguments.reviewed_source.resolve(), arguments.destination.resolve(), arguments.version_code)
