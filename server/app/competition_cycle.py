"""Operator-anchored 28-day cycles. Pure calendar math does not open competitions.

The season and the later team tournament have independent explicit start anchors.
The legacy epoch is only a fallback for reading historical calendar identifiers.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from .competition_control import configured_start, reviewed_followup


CYCLE_WEEKS = 4
CYCLE_LENGTH = timedelta(days=7 * CYCLE_WEEKS)
CYCLE_EPOCH = datetime(2026, 9, 28, tzinfo=timezone.utc)


def _utc(moment: datetime | None) -> datetime:
    value = moment or datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _anchor(team=False):
    return (configured_start(team=True) if team else None) or configured_start() or CYCLE_EPOCH


def _cycle(index: int, *, team=False) -> dict:
    starts_at = _anchor(team) + index * CYCLE_LENGTH
    return {
        "index": index,
        "number": index + 1,
        "id": starts_at.date().isoformat(),
        "starts_at": starts_at,
        "ends_at": starts_at + CYCLE_LENGTH,
    }


def _reviewed_cycle(period, *, team=False):
    start = datetime.fromisoformat(period['team_starts_at' if team else 'starts_at'])
    return {'index': period['season_number'] - 1, 'number': period['season_number'],
            'id': start.date().isoformat(), 'starts_at': start,
            'ends_at': datetime.fromisoformat(period['ends_at'])}


def competition_cycle(moment: datetime | None = None, *, team=False) -> dict:
    """Anı içeren döngü; ``ends_at`` bir sonraki döngünün başlangıcıdır."""
    current = _utc(moment)
    period = reviewed_followup(current)
    if period:
        return _reviewed_cycle(period, team=team)
    return _cycle((current - _anchor(team)) // CYCLE_LENGTH, team=team)


def weekly_cycle(moment: datetime | None = None) -> dict:
    """Seven full days from the operator anchor, retaining stable ISO labels."""
    current = _utc(moment)
    period = reviewed_followup(current)
    anchor = datetime.fromisoformat(period['starts_at']) if period else _anchor()
    start = anchor + ((current - anchor) // timedelta(days=7)) * timedelta(days=7)
    year, week, _ = start.isocalendar()
    return {'id': f'{year}-W{week:02d}', 'starts_at': start, 'ends_at': start + timedelta(days=7)}


def cycle_for_id(cycle_id: str, *, team=False) -> dict:
    """Kimlikten döngü; operatör başlangıcının 28 günlük sınırları kullanılır."""
    try:
        starts_at = datetime.strptime(str(cycle_id), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise ValueError("Geçersiz döngü kimliği.") from exc
    period = reviewed_followup(starts_at, by_date=True)
    if period:
        return _reviewed_cycle(period, team=team)
    # IDs retain ISO dates even when the operator starts mid-day.
    epoch = _anchor(team)
    offset = starts_at.date() - epoch.date()
    if offset.days % CYCLE_LENGTH.days:
        raise ValueError("Geçersiz döngü kimliği.")
    return _cycle(offset.days // CYCLE_LENGTH.days, team=team)
