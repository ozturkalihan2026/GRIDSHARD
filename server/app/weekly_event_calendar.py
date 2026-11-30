"""Week slots driven by the reviewed season calendar and the UTC server clock."""
from datetime import timedelta
from pathlib import Path
import json
import re

from .competition_control import released_season_content
from .game.current_storm import MATCH_TYPE as STORM
from .liveops_calendar import load_calendar, utc
from .liveops_control import paused

EVENT_IDS = {'random_deck_event': 'random-deck', 'pve_expedition': 'circuit-expedition', STORM: 'current-storm'}
PATH = Path(__file__).resolve().parents[1] / 'data/weekly_events_v1.json'
WEEK = timedelta(days=7)


def load_slots(document):
    if document.get('schema_version') != 1:
        raise ValueError('Unknown weekly event calendar schema')
    slots = {}
    for row in document['windows']:
        season, week, identity, status = row['season'], row['week'], row['event'], row['status']
        key = season, week
        if (type(season) is not int or season < 2 or type(week) is not int or not 1 <= week <= 4
                or not isinstance(identity, str) or not re.fullmatch(r'[a-z][a-z0-9-]{1,62}', identity)
                or status not in {'ready', 'planned'} or key in slots
                or (status == 'ready' and identity not in EVENT_IDS.values())):
            raise ValueError('Invalid or conflicting weekly event slot')
        slots[key] = (identity, status)
    return slots


SLOTS = load_slots(json.loads(PATH.read_text(encoding='utf-8')))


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
    for period in load_calendar().periods.values():
        if period['status'] != 'published':
            continue
        start, end = utc(period['starts_at']), utc(period['ends_at'])
        if start <= moment < end:
            week = (moment - start) // WEEK + 1
            if (SLOTS.get((period['season_number'], week)) == (expected, 'ready')
                    and released_season_content(period['id'], moment)):
                return period
            break
    return None


def introduced(kind, moment):
    numbers = [season for (season, _), slot in SLOTS.items() if slot == (EVENT_IDS.get(kind), 'ready')]
    if not numbers:
        return False
    first = min(numbers)
    for period in load_calendar().periods.values():
        if period['season_number'] == first:
            if period['status'] == 'retired':
                return utc(period['ends_at']) <= moment
            return released_season_content(period['id'], moment)
    return False
