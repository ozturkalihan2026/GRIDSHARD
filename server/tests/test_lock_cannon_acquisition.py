from datetime import timedelta

import pytest

from app import competition_control as control, free_economy_rewards, liveops_calendar as calendar
from app.arena_canon import MODULES, STARTER_IDS, module_stats, unlocked_module_ids
from app.game.battle_pool import BattlePoolValidationError, validate_battle_pool
from app.game.catalog import get_module_definition
from app.game.lock_cannon import IDENTITY, LOCK_DAMAGE, SIGNATURE
from app.game.lock_trial import SEASON_ID
from app.game.models import BattleCommand
from app.game.pvp_session import PvPSessionError, PvPSessionService
from app.game.pvp_setup import InitialModulePlacement, PvPSetupPayload
from app.meta_progression import MetaProgressionService
from app.player_data_store import InMemoryPlayerDataRepository, PlayerDataStoreService
from app.player_profile import PlayerProfileService
from app.player_settings import PlayerSettingsService
from app.player_statistics import PlayerStatisticsService
from app.season_module_releases import FREE_ACQUISITION


START = calendar.utc('2027-09-13T00:00:00Z')
END = START + timedelta(weeks=4)
SECOND = timedelta(seconds=1)
DECK = (IDENTITY, 'laser', 'shield', 'armor', 'repair', 'amplifier')
pytestmark = pytest.mark.skipif(SEASON_ID not in calendar.load_calendar().periods,
                               reason='Run against the staged Season 9 candidate')


@pytest.fixture
def season_clock(monkeypatch):
    """Exercise the launch and acquisition gates with the packaged reward stock."""
    periods = {row['season_number']: row for row in calendar.load_calendar().periods.values()}
    previous, season = periods[8], periods[9]
    assert previous['season_number'] == 8 and START - calendar.utc(previous['ends_at']) == timedelta(days=7)
    assert season['id'] == SEASON_ID
    from app.first_season_profile import PROFILE

    assert IDENTITY in MODULES
    monkeypatch.setenv('GRIDSHARD_FREE_ECONOMY_FROM', free_economy_rewards.POLICY['earliest_effective_at'])
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE', 'production')
    monkeypatch.setenv('GRIDSHARD_SEASON_STARTS_AT', PROFILE['starts_at'])
    monkeypatch.setattr(control, '_s1_closeout_verified', True)
    monkeypatch.setattr(control, '_followup_closeouts', set())
    original_utc = control.utc
    clock = [START - SECOND]
    monkeypatch.setattr(control, 'utc', lambda at=None: original_utc(clock[0] if at is None else at))
    return clock, previous['id']


def test_lock_cannon_is_free_at_peak_1700_after_reviewed_launch_and_stays_owned(season_clock):
    clock, previous = season_clock
    profiles = PlayerProfileService(now_func=lambda: clock[0])
    store = PlayerDataStoreService(profile_service=profiles, statistics_service=PlayerStatisticsService(),
        settings_service=PlayerSettingsService(), repository=InMemoryPlayerDataRepository())
    meta = MetaProgressionService(now_func=lambda: clock[0])
    profile = profiles.get_or_create('lock-owner')
    profile.highest_rating = 1700

    def card(record):
        return next((item for item in meta.view(record)['module_collection'] if item['definition_id'] == IDENTITY), None)

    assert card(profile) is None
    clock[0] = START
    assert not control.launch_status(START)['active']
    assert card(profile) is None
    with pytest.raises(BattlePoolValidationError):
        validate_battle_pool(DECK)
    control.confirm_followup_closeout(previous)
    profile.highest_rating = 1699
    assert not card(profile)['unlocked']
    profile.highest_rating = 1700
    wallet = profile.circuit_credits, profile.flux_shards, dict(profile.module_shards)
    item = card(profile)
    assert item['unlocked'] and item['unlock_arena'] == 6 and item['stats']['level'] == 1
    assert item['acquisition'] == {**FREE_ACQUISITION, 'peak_trophies': 1700}
    assert item['description_en'] and [row['level'] for row in item['talents']] == [8, 11, 14, 15]
    assert wallet == (profile.circuit_credits, profile.flux_shards, profile.module_shards)
    store.save_player(profile.player_id)
    clock[0] = END + SECOND
    profiles._profiles.clear()
    store.load_player(profile.player_id)
    restored = profiles.get(profile.player_id)
    assert restored.rating < 1700 and card(restored)['unlocked']
    assert restored.highest_rating == 1700 and control.launch_status(clock[0])['intermission']


def test_normal_duel_rejects_unowned_lock_then_deploys_at_level_one(season_clock):
    clock, previous = season_clock
    clock[0] = START
    control.confirm_followup_closeout(previous)
    pvp = PvPSessionService(now_func=lambda: 0)
    session = pvp.create_session('lock-ownership', setup_required=True)
    for player in ('a', 'b'):
        pvp.join(session.session_id, player)
    player_deck = PvPSetupPayload(DECK, (InitialModulePlacement('a-core', 'core', 2, 1),))
    enemy_deck = PvPSetupPayload(STARTER_IDS, (InitialModulePlacement('b-core', 'core', 2, 1),))
    session.engine.state.player_unlocked_modules['a'] = unlocked_module_ids(1699)
    with pytest.raises(PvPSessionError, match='açılmamış'):
        pvp.submit_setup(session.session_id, 'a', player_deck)
    session.engine.state.player_unlocked_modules['a'] = unlocked_module_ids(1700)
    pvp.submit_setup(session.session_id, 'a', player_deck)
    pvp.submit_setup(session.session_id, 'b', enemy_deck)
    for player in ('a', 'b'):
        pvp.set_ready(session.session_id, player, True)
    pvp.start(session.session_id)
    engine = session.engine
    engine.enqueue_command(BattleCommand('a', 'deploy_module', {'definition_id': IDENTITY}))
    aim_views = []
    for _ in range(180):
        engine.step()
        if not aim_views and any(event.type == 'lock_cannon_aim_started' for event in engine.state.events):
            for viewer in ('a', 'b'):
                snapshot = pvp.snapshot(session.session_id, viewer)
                gun, = (card for card in snapshot['players']['a']['modules'] if card['definition_id'] == IDENTITY)
                aim_views.append(gun['lock_aim'])
        if any(event.data.get('signature') == SIGNATURE for event in engine.state.events):
            break
    assert len(aim_views) == 2 and aim_views[0] == aim_views[1]
    assert aim_views[0]['target_player_id'] == 'b' and aim_views[0]['windup_ms'] == 1200
    module, = (module for module in engine.state.players['a'].modules.values() if module.definition.id == IDENTITY)
    assert module.definition.max_hp == 155
    assert engine.state.players['a'].total_circuit_credits_spent == 4
    shot, = (event for event in engine.state.events if event.data.get('signature') == SIGNATURE)
    assert shot.data['raw_damage'] == LOCK_DAMAGE


def test_persistent_talent_choices_use_the_reviewed_aim_duration_and_fixed_signature_damage():
    definition = get_module_definition(IDENTITY)
    quick = module_stats(definition, 10, {'1': 'power'})
    reinforced = module_stats(definition, 10, {'1': 'resilience'})
    assert quick['parameters']['lock_aim_ms'] == 1100
    assert reinforced['parameters']['lock_aim_ms'] == 1200
    assert quick['max_hp'] == round(155 * 1.04 ** 10)
    assert reinforced['max_hp'] == round(167 * 1.04 ** 10)
    assert all(next(row['value'] for row in stats['specials'] if row['key'] == 'lock_damage') == LOCK_DAMAGE
               for stats in (quick, reinforced))
