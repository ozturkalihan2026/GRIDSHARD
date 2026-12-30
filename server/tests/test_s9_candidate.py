"""Verify 2.12.0 against its assembled calendar and actual reward catalog."""
from copy import deepcopy
from datetime import timedelta
from uuid import uuid4

import pytest

from app import competition_control as control, free_economy_rewards, liveops_calendar as calendar, main as gateway
from app import eight_deployments_event as eight, lock_trial_event as lock_trial, mirror_circuit_event as mirror
from app import random_deck_event as random_deck, version, weekly_event_calendar as weekly
from app.arena_canon import MODULES, reward_shards_for_rarity
from app.cosmetic_releases import REGISTRY
from app.game.lock_trial import SEASON_ID
from app.game.models import BattleState, BattleStatus
from app.meta_progression import MetaProgressionService
from app.player_data_store import JsonFilePlayerDataRepository, PlayerDataStoreService
from app.player_profile import PlayerProfileService, SEASON_REWARD_TRACK
from app.player_settings import PlayerSettingsService
from app.player_statistics import PlayerStatisticsService
from app.premium_reward_recovery import wallet_snapshot
from app.reward_delivery import collect_chest
from app.season_transition_notices import active_season_transition_notices
from app.team_service import JsonTeamRepository, TeamService
from app.team_tournament import registration_open, tournament_calendar, tournament_phase
from test_lock_cannon_acquisition import season_clock, START, END, SECOND  # noqa: F401


S8_START = calendar.utc('2027-08-09T00:00:00Z')
REST = START - timedelta(days=7)
NEXT = END + timedelta(days=7)
EVENTS = (
    ('random-deck', lambda at: random_deck.available(at, scheduled=True)),
    ('lock-trial', lock_trial.open_period),
    ('mirror-circuit', mirror.open_period),
    ('eight-deployments', eight.open_period),
)
pytestmark = pytest.mark.skipif(SEASON_ID not in calendar.load_calendar().periods,
                               reason='Run against the staged Season 9 candidate')


def test_packaged_season_9_calendar_checks_each_week_and_both_intermissions(season_clock, monkeypatch):
    clock, previous = season_clock
    monkeypatch.setattr(gateway, 'RUNTIME_STRICT', True)
    monkeypatch.setattr(gateway.player_profile_service, '_now_func', lambda: clock[0])
    control.confirm_followup_closeout('gridshard_2027_07_05')
    assert not control.launch_status(START)['active']
    assert not any(available(START) for _, available in EVENTS)
    control.confirm_followup_closeout(previous)
    assert calendar.content_ready(START, START)
    assert not control.launch_status(NEXT)['active']
    with monkeypatch.context() as broken:
        broken.setattr(version, 'VERSION', '2.11.0')
        assert not control.launch_status(START)['active']
    with monkeypatch.context() as broken:
        broken.setitem(weekly.SLOTS, (9, 4), ('eight-deployments', 'planned'))
        assert not control.launch_status(START)['active']
    with monkeypatch.context() as broken:
        broken.delitem(REGISTRY.releases, ('weekly_tournament', '2027-W40'))
        assert not control.launch_status(START)['active']

    boundaries = [REST, *(START + i * weekly.WEEK for i in range(5)), NEXT]
    samples = {REST + timedelta(days=i) for i in range(43)}
    samples.update(point + shift for point in boundaries for shift in (-SECOND, timedelta(0), SECOND))
    assert len(samples) == 57
    team_period = '2027-09-13'
    team_calendar = tournament_calendar(team_period)
    registration_ends = START + timedelta(days=3)
    assert registration_open(team_period, START)
    assert registration_open(team_period, registration_ends - SECOND)
    assert not registration_open(team_period, registration_ends)
    for index in range(4):
        opens = START + index * weekly.WEEK + timedelta(days=4)
        closes = START + (index + 1) * weekly.WEEK
        assert tournament_phase(team_calendar, opens - SECOND)[0] == 'paired'
        assert tournament_phase(team_calendar, opens) == ('matches', index + 1)
        assert tournament_phase(team_calendar, closes - SECOND) == ('matches', index + 1)
        assert tournament_phase(team_calendar, closes)[0] != 'matches'
    periods = weekly.activity_periods()
    event_ids = {*weekly.EVENT_IDS.values(), weekly.TEAM_SUPPLY}
    for moment in sorted(samples):
        clock[0] = moment
        api_cards = gateway._event_activity_calendar(moment)['entries']
        season = 8 if moment < REST else 9 if START <= moment < END else None
        for is_team in (False, True):
            status = control.launch_status(moment, team=is_team)
            assert status['active'] == bool(season), moment
            if season:
                assert status['season_number'] == season
        if REST <= moment < START:
            assert calendar.utc(control.launch_status(moment)['starts_at']) == START
        if END <= moment < NEXT:
            assert calendar.utc(control.launch_status(moment)['starts_at']) == NEXT
        for index, (event, admission) in enumerate(EVENTS):
            # Sekiz Hamle also has the final S8 week, one second before REST.
            opens, closes = boundaries[index + 1:index + 3]
            if moment >= REST:
                allowed = opens <= moment < closes
                assert bool(admission(moment)) == allowed, (event, moment)
                card = weekly.activity_window(event, moment, periods, active=allowed)
                assert all(api_cards[event][key] == value for key, value in card.items()), (event, moment)
                if moment < closes:
                    assert (calendar.utc(card['starts_at']), calendar.utc(card['ends_at'])) == (opens, closes)
                    assert not card['planned']
        if START <= moment < END:
            active = [key for key in event_ids if weekly.active_activity_period(key, moment)]
            assert active == [EVENTS[(moment - START).days // 7][0]]
        elif moment >= REST:
            assert not any(weekly.active_activity_period(key, moment) for key in event_ids)


def _store(profiles, repository):
    return PlayerDataStoreService(profile_service=profiles, statistics_service=PlayerStatisticsService(),
                                  settings_service=PlayerSettingsService(), repository=repository)


@pytest.mark.parametrize('earlier', [8, 9, 10, 11])
def test_consecutive_seasons_persist_and_open_every_road_and_competition_reward_once(
    season_clock, monkeypatch, tmp_path, earlier,
):
    clock, _ = season_clock
    periods = {row['season_number']: row for row in calendar.load_calendar().periods.values()}
    if earlier + 1 not in periods:
        pytest.skip('Run against the next staged season')
    older, newer = periods[earlier], periods[earlier + 1]
    previous, upcoming = older['id'], newer['id']
    old_start, old_end, new_start, new_end = map(calendar.utc, (
        older['starts_at'], older['ends_at'], newer['starts_at'], newer['ends_at']))
    clock[0] = old_start
    history = [period for number, period in periods.items() if number < earlier]
    profiles = PlayerProfileService(now_func=lambda: clock[0])
    repository = JsonFilePlayerDataRepository(tmp_path / 'players.json')
    data = _store(profiles, repository)
    teams = TeamService(JsonTeamRepository(tmp_path / 'teams.json'))
    monkeypatch.setattr(gateway, 'player_profile_service', profiles)
    monkeypatch.setattr(gateway, 'player_data_store_service', data)
    monkeypatch.setattr(gateway, 'player_data_repository', repository)
    monkeypatch.setattr(gateway, 'persist_player_data', data.save_player)
    monkeypatch.setattr(gateway, 'team_service', teams)
    monkeypatch.setenv('GRIDSHARD_WEEKLY_MIN_PLAYERS', '2')
    monkeypatch.setenv('GRIDSHARD_TEAM_MIN_TEAMS', '2')
    for period in history:
        control.confirm_followup_closeout(period['id'])
        for source, identity in calendar.expected_sources(calendar.utc(period['starts_at']))[1:]:
            teams.close_competition_period(source, identity, [], [], minimum_met=False)
        teams.record_competition_season_settlement(period['id'], calendar.utc(period['ends_at']))

    owner, ally, rival = ('season-nine-pilot', 'season-nine-wing', 'season-nine-rival')
    first_team = teams.create_team(owner, 'Quartz Works', 'season-nine-team')['team_id']
    teams.join_team(ally, first_team, 'season-nine-join')
    teams.review_application(team_id=first_team, owner_id=owner, applicant_id=ally,
                             accept=True, request_id='season-nine-admit')
    other_team = teams.create_team(rival, 'Copper Crew', 'season-nine-rivals')['team_id']
    standings = [
        dict(position=1, team_id=first_team, is_ai=False, members=[
            dict(player_id=owner, contribution_points=10), dict(player_id=ally, contribution_points=4)]),
        dict(position=2, team_id=other_team, is_ai=False, members=[dict(player_id=rival, contribution_points=4)]),
    ]
    monkeypatch.setattr(gateway, '_team_tournament_final_standings', lambda _: standings)
    meta = MetaProgressionService(now_func=lambda: clock[0])
    for index, player_id in enumerate((owner, ally, rival)):
        record = profiles.get_or_create(player_id)
        record.rating = record.highest_rating = 1800 - 50 * index
        data.save_player(player_id)

    def close_and_claim(start, end, season, frames, team_sigil):
        clock[0] = start
        pilot = profiles.get_or_create(owner)
        assert pilot.active_meta_season_id == season
        pilot.season_xp = SEASON_REWARD_TRACK[-1]['required_xp']
        profiles.get_or_create(owner)
        request = f'{season}-tier-20'
        profiles.claim_season_tier(owner, 20, request_id=request)
        wallet = wallet_snapshot(pilot)
        profiles.claim_season_tier(owner, 20, request_id=request)
        assert wallet_snapshot(pilot) == wallet
        if season in (SEASON_ID, 'gridshard_2027_12_27'):
            receipt = pilot.engagement_claim_receipts[request]
            tier = SEASON_REWARD_TRACK[19]
            assert receipt['module_shards'] == reward_shards_for_rarity(
                tier['module_shards'] + 15, MODULES[receipt['module_definition_id']]['rarity'])
        if season == 'gridshard_2027_10_18':
            receipt = pilot.engagement_claim_receipts[request]
            baseline = free_economy_rewards.currency_reward(pilot, 'season_road', season, 20, SEASON_REWARD_TRACK[19])
            assert receipt['circuit_credits'] == baseline['circuit_credits'] + 120
        if season == 'gridshard_2027_11_22':
            receipt = pilot.engagement_claim_receipts[request]
            baseline = free_economy_rewards.currency_reward(pilot, 'season_road', season, 20, SEASON_REWARD_TRACK[19])
            assert receipt['flux_shards'] == baseline['flux_shards'] + 12
        for index, (_, week) in enumerate(calendar.expected_sources(start)[3:], 1):
            clock[0] = start + index * weekly.WEEK - SECOND
            for player_id, points in ((owner, 60), (rival, 25)):
                record = profiles.get_or_create(player_id)
                record.weekly_tournament_registered_period = record.weekly_tournament_period = week
                record.weekly_tournament_matches = record.weekly_tournament_wins = 2
                record.weekly_tournament_trophies_earned = points
                data.save_player(player_id)
            clock[0] += SECOND
            gateway._scheduled_followup_pass(clock[0])
        assert clock[0] == end
        assert teams.competition_season_settlements()[season] == end.isoformat()
        closure = deepcopy(teams.competition_reward_state())
        gateway._scheduled_followup_pass(clock[0])
        assert teams.competition_reward_state() == closure
        assert not control.launch_status(clock[0])['active']

        # Reload the same account from disk before claiming its closed season.
        profiles._profiles.clear()
        for player_id in (owner, ally):
            data.load_player(player_id)
        pilot = profiles.get_or_create(owner)
        assert pilot.active_meta_season_id == 'gridshard_waiting'
        assert sum(item['season_id'] == season for item in pilot.season_archives) == 1
        reward_ids = calendar.expected_sources(start)
        messages = [next(item for item in pilot.reward_inbox
                         if item['message_id'] == f'season-road:{season}:{owner}:free:40')]
        messages.extend(next(item for item in pilot.reward_inbox if item['message_id'] == f'{source}:{period}:{owner}')
                        for source, period in reward_ids[1:])
        assert len({item['message_id'] for item in messages}) == 7
        for recipient, message in [(pilot, item) for item in messages] + [
            (profiles.get(ally), next(item for item in profiles.get(ally).reward_inbox
                                     if item['message_id'] == f'team_tournament:{reward_ids[2][1]}:{ally}'))
        ]:
            key = message['message_id']
            collected = collect_chest(recipient, message, f'collect:{key}', end.isoformat())
            receipt = meta.open_chest(recipient, collected['chest']['chest_id'], f'open:{key}')
            gateway._complete_chest_team_rewards(receipt)
            wallet = wallet_snapshot(recipient)
            team_state = teams.get_team(first_team)['cosmetics']
            assert collect_chest(recipient, message, f'collect:{key}', end.isoformat()) == collected
            replay = meta.open_chest(recipient, collected['chest']['chest_id'], f'open:{key}')
            assert replay['rewards'] == receipt['rewards']
            gateway._complete_chest_team_rewards(replay)
            assert wallet_snapshot(recipient) == wallet
            assert teams.get_team(first_team)['cosmetics'] == team_state
            data.save_player(recipient.player_id)
        for frame in frames:
            assert pilot.unlocked_avatar_frame_ids.count(frame) == 1
            assert pilot.unlocked_profile_background_ids.count(frame.removesuffix('_frame') + '_background') == 1
        cosmetics = teams.get_team(first_team)['cosmetics']
        assert cosmetics['unlocked_appearance']['emblem_id'].count(team_sigil) == 1
        assert sum(reward_ids[2][1] in grant for grant in cosmetics['granted_reward_ids']) == 1
        return pilot

    awards = {
        8: (('broken_prism_frame', 'night_fortress_frame', 'twin_route_stamp_frame'), 'route_union_sigil'),
        9: (('aim_ring_frame', 'crimson_lens_frame', 'single_strike_frame'), 'lock_alliance_sigil'),
        10: (('steel_bond_frame', 'brace_crown_frame', 'bulwark_line_frame'), 'linked_shields_sigil'),
        11: (('resonance_ring_frame', 'vibration_crown_frame', 'final_strike_frame'), 'resonance_union_sigil'),
        12: (('reverse_current_frame', 'counter_impact_frame', 'winter_workshop_frame'), 'polar_circuit_sigil'),
    }
    first = close_and_claim(old_start, old_end, previous, *awards[earlier])
    notice, = (item for item in active_season_transition_notices(old_end, teams.competition_season_settlements)
               if item['notice_id'] == f'season-transition-{earlier}-{earlier + 1}')
    if earlier == 8:
        assert '13 Eylül 2027, saat 03.00' in notice['body_tr'] and 'Nişan Halkası' in notice['body_tr']
        assert 'September 13, 2027 at 00:00 UTC' in notice['body_en'] and 'Lock Alliance' in notice['body_en']
    elif earlier == 9:
        assert '18 Ekim 2027, saat 03.00' in notice['body_tr'] and 'Çelik Bağ' in notice['body_tr']
        assert 'October 18, 2027 at 00:00 UTC' in notice['body_en'] and 'Linked Shields' in notice['body_en']
    elif earlier == 10:
        assert '22 Kasım 2027, saat 03.00' in notice['body_tr'] and 'Rezonans Halkası' in notice['body_tr']
        assert 'November 22, 2027 at 00:00 UTC' in notice['body_en'] and 'Resonance Ring' in notice['body_en']
    else:
        assert '27 Aralık 2027, saat 03.00' in notice['body_tr'] and 'Ters Akım' in notice['body_tr']
        assert 'December 27, 2027 at 00:00 UTC' in notice['body_en'] and 'Reverse Current' in notice['body_en']
    assert not control.launch_status(new_start - SECOND)['active']
    second = close_and_claim(new_start, new_end, upcoming, *awards[earlier + 1])
    assert first.player_id == second.player_id and awards[earlier][0][0] in second.unlocked_avatar_frame_ids
    assert {item['season_id'] for item in second.season_archives} == {previous, upcoming}
    assert set(first.chest_receipts) <= set(second.chest_receipts)


def test_s9_event_receipts_survive_close_and_replay(season_clock):
    clock, previous = season_clock
    control.confirm_followup_closeout(previous)
    clock[0] = START
    profile = PlayerProfileService(now_func=lambda: clock[0]).get_or_create('s9-event-pilot')
    owner = profile.player_id
    writes = []
    persist = lambda: writes.append(wallet_snapshot(profile))

    def win(event, prefix, period, result=None):
        return BattleState(battle_id=f'{prefix}{period}_{uuid4()}', match_type=event, season_id=SEASON_ID,
                           account_player_ids=(owner,), status=BattleStatus.FINISHED, winner_player_id=owner,
                           finish_reason='core_destroyed', finished_at_ms=60_000,
                           result_summary={owner: {event: result or {}}})

    for day in range(7):
        clock[0] = START + timedelta(days=day)
        stamp = clock[0].date().isoformat()
        assert random_deck.available(clock[0], scheduled=True)
        battle = win(random_deck.MATCH_TYPE, random_deck.SESSION_PREFIX, stamp)
        receipt = random_deck.settle(profile, battle, persist)
        assert receipt['contents'] == {'circuit_credits': 30, 'flux_shards': 3}
        assert random_deck.settle(profile, battle, persist) == receipt
        assert random_deck.settle(profile, win(random_deck.MATCH_TYPE, random_deck.SESSION_PREFIX, stamp), persist) is None
    assert len(writes) == 7
    clock[0] = START + 2 * weekly.WEEK
    assert lock_trial.open_period(clock[0]) is None
    battle = win('lock_trial', lock_trial.SESSION_PREFIX, SEASON_ID, {'lock_hit': True})
    receipt = lock_trial.settle(profile, battle, persist)
    assert receipt['contents'] == {'circuit_credits': 40, 'flux_shards': 4}
    assert lock_trial.settle(profile, battle, persist) == receipt
    clock[0] += weekly.WEEK
    assert mirror.open_period(clock[0]) is None
    battle = win(mirror.MATCH_TYPE, mirror.SESSION_PREFIX, SEASON_ID)
    right = mirror.settle(profile, battle, clock[0], persist)
    option = right['options'][0]['option_id']
    receipt = mirror.claim(profile, SEASON_ID, option, clock[0], persist)
    assert mirror.claim(profile, SEASON_ID, option, clock[0], persist) == receipt
    clock[0] = END
    assert eight.open_period(clock[0]) is None
    battle = win('eight_deployments', eight.SESSION_PREFIX, SEASON_ID, {'used': 6})
    receipt = eight.settle(profile, battle, persist)
    assert receipt['contents']['circuit_credits'] == 85 and receipt['contents']['flux_shards'] == 4
    assert eight.settle(profile, battle, persist) == receipt
    assert {record['key'] for record in eight.reward_status(profile, SEASON_ID) if record['claimed']} == {'win', 'efficient'}
    assert len(writes) == 11
