"""Set the loopback test clock and exercise the normal Gate Defense routes."""
from datetime import datetime, timezone

from app import main, weekly_event_calendar


def install():
    if main.RUNTIME_STRICT:
        raise RuntimeError('Gate Defense browser fixtures need isolated development storage')
    opens = datetime(2027, 5, 31, tzinfo=timezone.utc)
    main.player_profile_service._now_func = lambda: opens
    period = dict(id='gridshard_2027_05_24', season_number=6, status='published',
                  starts_at='2027-05-24T00:00:00Z', ends_at='2027-06-21T00:00:00Z')
    weekly_event_calendar.activity_periods = lambda: [period]
    weekly_event_calendar._period_content_released = lambda value, moment: value == period
