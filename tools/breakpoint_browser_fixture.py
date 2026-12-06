"""Stage the Breakpoint calendar slot in the owned loopback server."""
from datetime import datetime, timezone

from app import main, weekly_event_calendar


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError('Breakpoint browser fixtures need isolated development storage')
    opens = datetime(2027, 7, 12, tzinfo=timezone.utc)
    main.player_profile_service._now_func = lambda: opens
    period = dict(id='gridshard_2027_07_05', season_number=7, status='published',
                  starts_at='2027-07-05T00:00:00Z', ends_at='2027-08-02T00:00:00Z')
    weekly_event_calendar.activity_periods = lambda: [period]
    weekly_event_calendar._period_content_released = lambda value, moment: value == period
    weekly_event_calendar.SLOTS[(7, 2)] = ('breakpoint', 'ready')
