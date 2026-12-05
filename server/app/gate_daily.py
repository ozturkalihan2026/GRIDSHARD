"""Best runs and once-per-day podium awards for Gate Defense."""
from datetime import date, datetime, timedelta, timezone

from . import gate_defense_event
from .game.models import BattleStatus


SOURCE = 'gate_daily'
STORE = '_gate_daily_v1'
PRIZES = {
    1: {'circuit_credits': 150, 'badge_id': 'gate_keeper'},
    2: {'circuit_credits': 100},
    3: {'circuit_credits': 75},
}


def day_key(moment):
    return moment.astimezone(timezone.utc).date().isoformat()


def day_end(day):
    return datetime.combine(date.fromisoformat(day) + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)


def prepare(service, day, available):
    """Freeze the catalogue for all attempts on this UTC day."""
    with service._lock:
        document = service.repository.load()
        days = document['tournaments'].setdefault(STORE, {})
        if day not in days:
            days[day] = {'pool': list(available), 'scores': {}, 'closed': False}
            service.repository.save(document)
        return tuple(days[day]['pool'])


def _quality(score):
    return score['elapsed_ms'], score['kills'], -score['breaches']


def _standings(scores):
    ordered = sorted(scores.items(), key=lambda item: (-item[1]['elapsed_ms'], -item[1]['kills'], item[1]['breaches'], item[0]))
    rows = []
    previous = None
    for index, (owner, score) in enumerate(ordered, 1):
        quality = _quality(score)
        position = rows[-1]['position'] if quality == previous else index
        rows.append({**score, 'player_id': owner, 'position': score.get('position', position)})
        previous = quality
    return rows


def has_results(service):
    with service._lock:
        days = service.repository.load()['tournaments'].get(STORE, {})
    return any(item['scores'] for item in days.values())


def has_due(service, moment):
    until = day_key(moment)
    with service._lock:
        days = service.repository.load()['tournaments'].get(STORE, {})
    return any(day < until and not item['closed'] for day, item in days.items())


def erase_player(service, player_id):
    with service._lock:
        document = service.repository.load()
        days = document['tournaments'].get(STORE, {})
        removed = [item['scores'].pop(player_id, None) for item in days.values()]
        if any(removed):
            service.repository.save(document)


def record(service, profile, state, completed_at):
    admitted = gate_defense_event.admission(state.battle_id)
    if (admitted is None or admitted != (state.season_id, day_key(completed_at))
            or state.match_type != gate_defense_event.MATCH_TYPE or state.status != BattleStatus.FINISHED
            or state.finish_reason not in {'gate_breach_limit', 'core_destroyed'}
            or state.account_player_ids != (profile.player_id,)):
        return
    score = state.result_summary.get(profile.player_id, {}).get('gate_defense')
    if not score:
        return
    with service._lock:
        document = service.repository.load()
        current = document['tournaments'].get(STORE, {}).get(admitted[1])
        if current is None or current['closed']:
            return
        scores = current['scores']
        previous = scores.get(profile.player_id)
        if previous and _quality(previous) >= _quality(score):
            return
        scores[profile.player_id] = {
            'display_name': profile.display_name,
            **{key: score[key] for key in ('elapsed_ms', 'kills', 'breaches')},
        }
        service.repository.save(document)


def view(service, player_id, moment, *, available):
    current = day_key(moment)
    with service._lock:
        days = service.repository.load()['tournaments'].get(STORE, {})
    previous = max((day for day, stored in days.items() if day < current and stored['closed']), default=None)

    def public_day(day, maximum):
        rows = _standings(days.get(day, {}).get('scores', {}))
        own = next((row['position'] for row in rows if row['player_id'] == player_id), None)
        return {
            'day': day, 'your_position': own,
            'rows': [
                {**{key: value for key, value in row.items() if key != 'player_id'},
                 'you': row['player_id'] == player_id}
                for row in rows[:maximum]
            ],
        }

    return {
        **public_day(current, 20), 'available': available, 'closes_at': day_end(current).isoformat(),
        'previous': public_day(previous, 3) if previous else None,
        'prizes': [{'position': position, 'reward': prize} for position, prize in PRIZES.items()],
    }


def close_due(service, moment, deliver, eligible):
    """The caller owns the result barrier and the shared reward transaction."""
    until = day_key(moment)
    with service._lock:
        document = service.repository.load()
        days = document['tournaments'].get(STORE, {})
        due = [day for day in sorted(days) if day < until and not days[day]['closed']]
        if not due:
            return
        for day in due:
            item = days[day]
            item['scores'] = {owner: score for owner, score in item['scores'].items() if eligible(owner)}
            for row in _standings(item['scores']):
                position = row['position']
                owner = row['player_id']
                item['scores'][owner]['position'] = position
                if position in PRIZES:
                    deliver(owner, day, position, PRIZES[position])
            item['closed'] = True
        closed = sorted(day for day, item in days.items() if item['closed'])
        for old_day in closed[:-7]:
            del days[old_day]
        service.repository.save(document)
