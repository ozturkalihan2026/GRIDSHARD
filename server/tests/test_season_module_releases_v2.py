from copy import deepcopy
import pytest
from app.season_module_releases import MANIFEST, validate_season_release
from app.module_roster import MODULE_SPECS


def test_future_concepts_are_not_live_cards_or_rewards():
    planned=[r for r in MANIFEST['roadmap'] if r['status']=='planned']
    ids=[m['id'] for r in planned for m in r['modules']]
    assert len(ids)==len(set(ids)) and not set(ids).intersection(MODULE_SPECS)
    for release in planned:
        with pytest.raises(ValueError): validate_season_release(release)


def test_release_requires_new_card_and_all_delivery_checks():
    release=deepcopy(MANIFEST['roadmap'][0])
    release['modules'][0]['release_checks']={k:True for k in MANIFEST['policy']['release_requires']}
    assert validate_season_release(release)==('recoil_cannon',)
    with pytest.raises(ValueError):validate_season_release({'modules':[]})
    with pytest.raises(ValueError):validate_season_release(release,existing_ids={'recoil_cannon'})


def test_s2_candidate_is_an_attack_module_and_does_not_activate_the_retired_support_concept():
    module=MANIFEST['roadmap'][0]['modules'][0]
    assert module['id']=='recoil_cannon'
    assert module['category']=='saldırı'
    assert 'echo_relay' not in {m['id'] for r in MANIFEST['roadmap'] for m in r['modules']}
    assert module['id'] not in MODULE_SPECS
    with pytest.raises(ValueError):validate_season_release(MANIFEST['roadmap'][0])
