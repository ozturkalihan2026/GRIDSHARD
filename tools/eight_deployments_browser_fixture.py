"""Stage the Sekiz Hamle opening on the isolated browser test server."""
from datetime import datetime, timezone

from app import main, weekly_event_calendar


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError('Sekiz Hamle browser fixtures need isolated development storage')
    opens = datetime(2027, 8, 30, tzinfo=timezone.utc)
    main.player_profile_service._now_func = lambda: opens
    period = dict(id='gridshard_2027_08_09', season_number=8, status='published',
                  starts_at='2027-08-09T00:00:00Z', ends_at='2027-09-06T00:00:00Z')
    main.activity_periods = weekly_event_calendar.activity_periods = lambda: [period]
    weekly_event_calendar._period_content_released = lambda value, now: value == period
    weekly_event_calendar.SLOTS[(8, 4)] = ('eight-deployments', 'ready')
