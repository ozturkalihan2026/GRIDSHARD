"""Expose the Season 9 time window in isolated browser and Android tests."""
from datetime import timedelta

from app import competition_control, free_economy_rewards, main, weekly_event_calendar
from app.game.lock_trial import SEASON_ID
from app.liveops_calendar import load_calendar, utc
import os


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError('Lock Trial fixtures require isolated development storage.')
    calendar = load_calendar()
    published = calendar.periods.get(SEASON_ID)
    if published and published['status'] == 'published':
        now = utc(published['starts_at']) + timedelta(days=7, hours=12)
        os.environ['GRIDSHARD_FREE_ECONOMY_FROM'] = free_economy_rewards.POLICY['earliest_effective_at']
        clock = competition_control.utc
        competition_control.utc = lambda moment=None: clock(now if moment is None else moment)
        main.player_profile_service._now_func = main.meta_progression_service._now_func = lambda: now
        competition_control.confirm_s1_closeout()
        for period in calendar.periods.values():
            if period['season_number'] < published['season_number']:
                competition_control.confirm_followup_closeout(period['id'])
        if main.lock_trial_event.open_period(now) != SEASON_ID:
            raise RuntimeError('The staged Season 9 profile must open Lock Trial from its packaged calendar.')
        return

    period = dict(id=SEASON_ID, season_number=9, status='published',
                  starts_at='2027-09-13T00:00:00Z', ends_at='2027-10-11T00:00:00Z')
    main.player_profile_service._now_func = lambda: utc('2027-09-20T00:00:00Z')
    main.activity_periods = weekly_event_calendar.activity_periods = lambda: [period]
    weekly_event_calendar._period_content_released = lambda value, now: value == period
