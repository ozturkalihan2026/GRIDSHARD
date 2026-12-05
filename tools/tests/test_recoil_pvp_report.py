"""Stale or contradictory integration records cannot become release acceptance."""
from copy import deepcopy
import json
import pytest
from tools.report_recoil_pvp import OUTPUT, validate

pytestmark = pytest.mark.usefixtures('archived_recoil_pvp_sources')


@pytest.fixture
def report():
    return json.loads(OUTPUT.read_text(encoding='utf-8'))


def test_recorded_clients_match_archived_source(report):
    validate(report)


def test_old_source_cannot_be_relabelled(report):
    report['projects']['desktop-chromium']['source_sha256']['client/src/app.js'] = 'old'
    with pytest.raises(ValueError, match='stale'):
        validate(report)


@pytest.mark.parametrize('flag', ['release_accepted', 'human_balance_accepted', 'production_changed'])
def test_automation_does_not_grant_external_acceptance(report, flag):
    report[flag] = True
    with pytest.raises(ValueError, match='Integration evidence'):
        validate(report)


def test_reconnect_replay_is_rejected(report):
    for observation in report['projects']['desktop-chromium']['observations']:
        observation['events'].insert(1, deepcopy(observation['events'][0]))
    with pytest.raises(ValueError, match='Replayed'):
        validate(report)


def test_client_disagreement_is_rejected(report):
    report['projects']['desktop-chromium']['observations'][1]['events'][0]['data']['hp_loss'] += 1
    with pytest.raises(ValueError, match='identical'):
        validate(report)


def test_partial_fee_preserves_one_hp_and_full_fee_at_low_hp_fails(report):
    for observation in report['projects']['desktop-chromium']['observations']:
        observation['events'][0]['data'].update(hp_before=12, hp_after=1, hp_loss=11)
    validate(report)
    for observation in report['projects']['desktop-chromium']['observations']:
        observation['events'][0]['data'].update(hp_after=-4, hp_loss=16)
    with pytest.raises(ValueError, match='one-HP floor'):
        validate(report)


def test_post_destruction_shot_fails(report):
    for observation in report['projects']['desktop-chromium']['observations']:
        event = deepcopy(observation['events'][0])
        event['cursor'] = observation['events'][-1]['cursor'] + 1
        observation['events'].append(event)
    with pytest.raises(ValueError, match='destruction ordering'):
        validate(report)


def test_result_disagreement_fails(report):
    report['projects']['desktop-chromium']['finals'][1]['reason'] = 'core_destroyed'
    with pytest.raises(ValueError, match='real result'):
        validate(report)
