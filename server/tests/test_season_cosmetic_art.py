"""Season art is new, locked and separated from shop and already published stock."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import pytest
from app import cosmetic_releases as art
from app.player_profile import PlayerProfileService, PlayerProfileError

ROOT = Path(__file__).resolve().parents[2]


def document():
    return json.loads(art.CATALOG_PATH.read_text(encoding='utf-8'))


def season_rows(data):
    return [r for r in data['items'] if r['look']['pattern'] in art.AUTHORED_SEASON_PATTERNS]


def test_authored_sources_are_approved_competition_art_without_grants():
    registry = art.CosmeticReleaseRegistry(document()); rows = season_rows(registry.document)
    assert {r['look']['pattern'] for r in rows} == set(art.AUTHORED_SEASON_PATTERNS)
    assert len({r['design_id'] for r in rows}) == len({r['look']['asset']['sha256'] for r in rows}) == len(rows)
    assert all(r['status'] == 'approved' and r['inventory_pool'] == 'competition' for r in rows)
    assert sum(r['field'] == 'avatar_frame_id' for r in rows) * 2 == len(rows)
    assert all((ROOT/'client'/r['look']['asset']['path']).stat().st_size < 32768 for r in rows)
    profiles = PlayerProfileService(); p = profiles.get_or_create('s2-art-locked')
    for row in rows:
        with pytest.raises(PlayerProfileError):
            profiles.set_cosmetics(p.player_id, **{row['field']: row['id']})
    assert p.unlocked_avatar_frame_ids == ('none',) and p.unlocked_profile_background_ids == ('default',)


def test_only_owned_pair_can_be_equipped_without_granting_other_five_items():
    profiles = PlayerProfileService(); p = profiles.get_or_create('s2-art-owned')
    frame, background = 'copper_weave_frame', 'copper_weave_background'
    p.unlocked_avatar_frame_ids += (frame,); p.unlocked_profile_background_ids += (background,)
    profiles.set_cosmetics(p.player_id, avatar_frame_id=frame, profile_background_id=background)
    assert p.selected_avatar_frame_id == frame
    assert p.selected_profile_background_id == background
    with pytest.raises(PlayerProfileError): profiles.set_cosmetics(p.player_id, avatar_frame_id='broken_ring_frame')


@pytest.mark.parametrize('mutation', ('pool','field','hash','path'))
def test_season_sources_reject_wrong_pool_field_hash_and_path(mutation):
    data = document(); row = season_rows(data)[0]
    if mutation == 'pool': row['inventory_pool'] = 'shop'
    if mutation == 'field': row['field'] = 'team_frame_id'
    if mutation == 'hash': row['look']['asset']['sha256'] = '0'*64
    if mutation == 'path': row['look']['asset']['path'] = '../outside.svg'
    with pytest.raises(art.CosmeticReleaseError): art.CosmeticReleaseRegistry(data)


def copy_assets(data, destination):
    for row in data['items']:
        if 'asset' not in row['look']: continue
        relative = row['look']['asset']['path']; target = destination/relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/'client'/relative).read_bytes())


def test_color_only_clone_under_another_known_motif_is_not_new_geometry(tmp_path, monkeypatch):
    data = document(); copy_assets(data, tmp_path)
    rows = {r['id']: r for r in season_rows(data)}
    raw = (ROOT/'client'/rows['magnetic_bridge_frame']['look']['asset']['path']).read_bytes()
    raw = raw.replace(b'#a3e2d2', b'#ffdead')
    target = rows['copper_weave_frame']['look']['asset']
    (tmp_path/target['path']).write_bytes(raw); target['sha256'] = sha256(raw).hexdigest()
    monkeypatch.setenv('GRIDSHARD_CLIENT_DIR', str(tmp_path))
    with pytest.raises(art.CosmeticReleaseError, match='Recolor'): art.CosmeticReleaseRegistry(data)


@pytest.mark.parametrize('injection', ('<script>alert(1)</script>', '<image href="https://invalid.example/a.png"/>'))
def test_valid_hash_does_not_permit_active_season_svg(tmp_path, monkeypatch, injection):
    data = document(); copy_assets(data, tmp_path); row = season_rows(data)[0]
    asset = row['look']['asset']; target = tmp_path/asset['path']
    raw = target.read_bytes().replace(b'</svg>', injection.encode()+b'</svg>')
    target.write_bytes(raw); asset['sha256'] = sha256(raw).hexdigest()
    monkeypatch.setenv('GRIDSHARD_CLIENT_DIR', str(tmp_path))
    with pytest.raises(art.CosmeticReleaseError, match='Unsafe'): art.CosmeticReleaseRegistry(data)
