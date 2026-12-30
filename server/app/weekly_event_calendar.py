"""Week slots driven by the reviewed season calendar and the UTC server clock."""
from datetime import timedelta
from pathlib import Path
import json
import re

from .competition_control import configured_start, launch_status, released_season_content
from .game.breakpoint import MATCH_TYPE as BREAKPOINT
from .game.brace_trial import MATCH_TYPE as BRACE_TRIAL
from .game.current_storm import MATCH_TYPE as STORM
from .game.eight_deployments import MATCH_TYPE as EIGHT_DEPLOYMENTS
from .game.lock_trial import MATCH_TYPE as LOCK_TRIAL
from .game.season12_events import TRIAL as COUNTERSHOT_TRIAL, RELAY as DECK_RELAY
from .game.signal_line import MATCH_TYPE as SIGNAL_LINE
from .liveops_calendar import load_calendar, utc
from .liveops_control import paused

EVENT_IDS = {'random_deck_event': 'random-deck', 'pve_expedition': 'circuit-expedition',
             STORM: 'current-storm', 'mirror_circuit': 'mirror-circuit', 'gate_defense': 'gate-defense',
             BREAKPOINT: 'breakpoint', EIGHT_DEPLOYMENTS: 'eight-deployments', LOCK_TRIAL: 'lock-trial',
             BRACE_TRIAL: 'brace-trial', SIGNAL_LINE: 'signal-line',
             COUNTERSHOT_TRIAL: 'countershot-trial', DECK_RELAY: 'deck-relay'}
PATH = Path(__file__).resolve().parents[1] / 'data/weekly_events_v1.json'
WEEK = timedelta(days=7)
TEAM_SUPPLY = 'team-supply'


def load_slots(document):
    if document.get('schema_version') != 1:
        raise ValueError('Unknown weekly event calendar schema')
    slots = {}
    for row in document['windows']:
        season, week, identity, status = row['season'], row['week'], row['event'], row['status']
        key = season, week
        if (type(season) is not int or season < 1 or type(week) is not int or not 1 <= week <= 4
                or not isinstance(identity, str) or not re.fullmatch(r'[a-z][a-z0-9-]{1,62}', identity)
                or status not in {'ready', 'planned'} or key in slots
                or (status == 'ready' and identity != TEAM_SUPPLY and identity not in EVENT_IDS.values())):
            raise ValueError('Invalid or conflicting weekly event slot')
        slots[key] = (identity, status)
    return slots


def load_season_windows(document):
    windows = {}
    for row in document.get('season_windows', []):
        season, event_id, status = row['season'], row['event'], row['status']
        key = season, event_id
        if (type(season) is not int or season < 2 or event_id != 'team-supply'
                or status not in {'ready', 'planned'} or key in windows):
            raise ValueError('Invalid or conflicting season-wide event window')
        windows[key] = status
    return windows


DOCUMENT = json.loads(PATH.read_text(encoding='utf-8'))
SLOTS = load_slots(DOCUMENT)
SEASON_WINDOWS = load_season_windows(DOCUMENT)


def open_now(kind, moment, *, local_window=None):
    return in_window(kind, moment, local_window=local_window) and not paused(kind)


def in_window(kind, moment, *, local_window=None):
    if local_window is not None:
        return local_window[0] <= moment < local_window[1]
    return current_period(kind, moment) is not None


def current_period(kind, moment):
    expected = EVENT_IDS.get(kind)
    if expected is None:
        return None
    return active_activity_period(expected, moment)


def activity_periods():
    from .first_season_profile import PROFILE

    followups = tuple(load_calendar().periods.values())
    if PROFILE['status'] != 'published':
        return followups
    start = utc(PROFILE['starts_at'])
    first = {'id': PROFILE['season_id'], 'season_number': 1, 'status': PROFILE['status'],
             'starts_at': PROFILE['starts_at'], 'ends_at': (start + 4 * WEEK).isoformat()}
    return (first, *followups)


def _period_content_released(period, moment):
    if period['season_number'] != 1:
        return released_season_content(period['id'], moment)
    start = utc(period['starts_at'])
    return configured_start() == start and start <= moment and launch_status(start)['active']


def activity_occurrences(event_id, periods):
    for period in periods:
        if period['status'] != 'published':
            continue
        start, end = utc(period['starts_at']), utc(period['ends_at'])
        number = period['season_number']
        season_status = SEASON_WINDOWS.get((number, event_id))
        if season_status:
            yield period, start, end, season_status
        for week in range(1, 5):
            slot = SLOTS.get((number, week))
            if slot and slot[0] == event_id:
                window_start = start + (week - 1) * WEEK
                window_end = min(window_start + WEEK, end)
                if event_id == TEAM_SUPPLY:
                    window_start += timedelta(days=4)
                if window_start < window_end:
                    yield period, window_start, window_end, slot[1]


def active_activity_period(event_id, moment):
    occurrences = activity_occurrences(event_id, activity_periods())
    return next((period for period, start, end, status in occurrences
                 if status == 'ready' and start <= moment < end
                 and _period_content_released(period, moment)), None)


def activity_window(event_id, moment, periods, *, active):
    """Return the active or next dated occurrence without opening an unready slot."""
    windows = [(start, end, status) for _, start, end, status in activity_occurrences(event_id, periods)]
    current = next(((start, end, status) for start, end, status in windows if start <= moment < end), None)
    upcoming = min(((start, end, status) for start, end, status in windows if start > moment), default=None)
    window = (current or upcoming) if active else (
        current if current and current[2] == 'planned' else upcoming or current
    )
    return {
        'active': active,
        'starts_at': window[0].isoformat() if window else None,
        'ends_at': window[1].isoformat() if window else None,
        'planned': bool(window and window[2] == 'planned'),
        'refresh_at': (current[1] if current else upcoming[0]).isoformat() if current or upcoming else None,
    }


def introduced(kind, moment):
    numbers = [season for (season, _), slot in SLOTS.items() if slot == (EVENT_IDS.get(kind), 'ready')]
    if not numbers:
        return False
    return any((period['status'] == 'retired' and utc(period['ends_at']) <= moment)
               or (period['status'] == 'published' and _period_content_released(period, moment))
               for period in activity_periods() if period['season_number'] in numbers)
