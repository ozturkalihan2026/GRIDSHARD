"""Exercise Brace Trial on loopback with the planned Season 10 clock."""
from app import main, weekly_event_calendar
from app.game.brace_trial import SEASON_ID
from app.liveops_calendar import utc


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError('Brace Trial fixtures require isolated development storage.')
    period = dict(id=SEASON_ID, season_number=10, status='published',
                  starts_at='2027-10-18T00:00:00Z', ends_at='2027-11-15T00:00:00Z')
    main.player_profile_service._now_func = lambda: utc('2027-10-25T12:00:00Z')
    main.activity_periods = weekly_event_calendar.activity_periods = lambda: [period]
    weekly_event_calendar._period_content_released = lambda value, _: value == period
