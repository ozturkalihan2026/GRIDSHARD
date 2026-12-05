"""Validate historical measurements against their recorded source revisions in tests."""

from hashlib import sha256
import json
from pathlib import Path

import pytest


ARCHIVE = Path(__file__).resolve().parents[2] / 'docs/planning'
# Evidence bytes verified against Git commit 11523eaf. Current-source CLI checks
# still read the working tree and refuse to treat these measurements as current.
ARCHIVE_HASHES = {
    'current-bonus-rate-fresh-v1': '4e38f16aa35dae4ec6c0f438b5f0e22fc41135ffabcb7a4fc9d94fe90d5c279e',
    'current-bonus-rate-late-v1': '7439a80fbade204d83e822d2feb4e64eefe7cd679ed1002ac32f76f27bcf9da5',
    'current-bonus-rate-2500-fresh-v1': 'd88921177ad6d9061b99f540ee3f24e2ce583b565058d7cdbf448078a3123902',
    'current-bonus-rate-2500-late-v1': 'f71f6de2103bb2b3aacc76e0d196851713596e17eab1504e71f857bf71c204a3',
    'long-battle-investigation-v1': 'a9ea6f364cf235284f8e0a3cec925c8c397713f5c38bb674ab5cd40082f5df37',
    'long-battle-income-pilots-v1': 'eed646bbdac5b1dca2e240990bdaefd3d3a9d9e0ff53712e21a3443c65b64c09',
    'module-balance-250-v1': '05af8a369877a76ef1db68f27b3743b7f70bb086ebdd302ed0819caa634dcbf3',
    'recoil-cannon-balance-v2': '34845a8774f78cf2c95ec8d4758451bf9c02bb985b028f92076be16074ef0596',
    'recoil-cannon-rare-reference-v1': 'e0ea4aa6d4243f8b51763b1f798519f9c791e39d8184e80382f83472311c9371',
    'recoil-cannon-counterplay-v1': 'ac2b6b8cdc11cf06364978c48e52d7b81bd2ccaa8e1510db1ee82bea91b7f0cc',
    'recoil-cannon-density-v1': 'e200b6b887e129a6c6fc406f595fa0e6d848d3f614b4a73fb53cccee5ae29065',
    'recoil-cannon-pvp-250-v1': '79f5819322e56dc33a3b3f05b5cc70b1272b1c03419f8b0473532986a00347c5',
}


def archived_measurement(name):
    raw = (ARCHIVE / f'{name}.json').read_bytes().replace(b'\r\n', b'\n')
    assert sha256(raw).hexdigest() == ARCHIVE_HASHES[name], f'Historical evidence was modified: {name}'
    return json.loads(raw)


@pytest.fixture
def archived_long_battle_sources(monkeypatch):
    from tools import check_long_battle_investigation as investigation
    from tools import check_long_battle_income as income
    import check_long_battle_investigation as cli_investigation

    recorded = archived_measurement('long-battle-investigation-v1')['source_hashes']
    for validator in (investigation, cli_investigation):
        monkeypatch.setattr(validator, 'source_hashes', lambda: recorded)
    pilot = archived_measurement('long-battle-income-pilots-v1')['source_hashes']
    monkeypatch.setattr(income, 'source_hashes', lambda: pilot)


@pytest.fixture
def archived_bonus_sources(monkeypatch, archived_long_battle_sources):
    from tools import check_current_bonus_rate as rate, check_current_bonus_2500 as shorter

    for suffix, variant in (('', rate), ('-2500', shorter)):
        late = archived_measurement(f'current-bonus-rate{suffix}-late-v1')['source_hashes']
        fresh = archived_measurement(f'current-bonus-rate{suffix}-fresh-v1')['source_hashes']
        assert late == fresh
        monkeypatch.setattr(variant.probe, 'source_hashes', lambda hashes=late: hashes)


@pytest.fixture
def archived_module_balance_sources(monkeypatch):
    from tools import report_module_balance as report

    recorded = archived_measurement('module-balance-250-v1')['source_hashes']
    monkeypatch.setattr(report, 'sources', lambda: recorded)


@pytest.fixture
def archived_recoil_balance_sources(monkeypatch):
    from tools import check_recoil_balance as balance

    normal = archived_measurement('recoil-cannon-balance-v2')['source_hashes']
    rare = archived_measurement('recoil-cannon-rare-reference-v1')['source_hashes']

    def recorded_hashes(paths):
        recorded = rare if set(paths) == set(rare) else normal
        assert set(paths) == set(recorded)
        return {name: {digest} for name, digest in recorded.items()}

    monkeypatch.setattr(balance, 'source_hashes', recorded_hashes)


@pytest.fixture
def archived_recoil_counterplay_sources(monkeypatch):
    from tools import check_recoil_counterplay_review as review

    recorded = archived_measurement('recoil-cannon-counterplay-v1')['source_hashes']
    monkeypatch.setattr(review, 'source_hashes', lambda: recorded)


@pytest.fixture
def archived_recoil_density_sources(monkeypatch):
    from tools import report_recoil_density as density

    recorded = archived_measurement('recoil-cannon-density-v1')['current_browser_source_hashes']
    monkeypatch.setattr(density, 'hashes', lambda paths: {name: recorded[name] for name in paths})


@pytest.fixture
def archived_recoil_pvp_sources(monkeypatch):
    from tools import report_recoil_pvp as pvp

    projects = archived_measurement('recoil-cannon-pvp-250-v1')['projects']
    records = [row['source_sha256'] for row in projects.values()]
    assert records[0] == records[1]
    monkeypatch.setattr(pvp, 'hashes', lambda: records[0])
