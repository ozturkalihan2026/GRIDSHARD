"""Use a packaged season calendar at a selected day of the local QA run."""
from datetime import timedelta

from app import competition_control, free_economy_rewards, main
from app.game.signal_line import SEASON_ID
from app.liveops_calendar import load_calendar, utc
import os


def install(day, season_id=SEASON_ID):
    if main.RUNTIME_STRICT or not 0 <= day <= 27:
        raise RuntimeError('Season fixtures require isolated development storage and a valid season day.')
    calendar = load_calendar()
    season = calendar.periods[season_id]
    if season['status'] != 'published':
        raise RuntimeError('Use a packaged calendar containing the season for QA.')
    moment = utc(season['starts_at']) + timedelta(days=day, hours=1)
    os.environ['GRIDSHARD_FREE_ECONOMY_FROM'] = free_economy_rewards.POLICY['earliest_effective_at']
    os.environ['GRIDSHARD_EXPEDITION_LOCAL'] = '1'
    clock = competition_control.utc
    competition_control.utc = lambda at=None: clock(moment if at is None else at)
    main.player_profile_service._now_func = main.meta_progression_service._now_func = lambda: moment
    competition_control.confirm_s1_closeout()
    for period in calendar.periods.values():
        if period['season_number'] < season['season_number']:
            competition_control.confirm_followup_closeout(period['id'])
    if not competition_control.launch_status(moment)['active']:
        raise RuntimeError('The packaged season failed its opening gates.')
