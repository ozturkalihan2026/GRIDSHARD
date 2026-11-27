"""Dated System mail released after the server finishes a season rollover."""
from datetime import timedelta, timezone
import json
from pathlib import Path

from .liveops_calendar import load_calendar, utc


PATH = Path(__file__).resolve().parents[1] / 'data/season_transition_notices_v1.json'
TURKIYE_TIME = timezone(timedelta(hours=3))
TR_MONTHS = ('Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz',
             'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık')
EN_MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July',
             'August', 'September', 'October', 'November', 'December')


def load_notices():
    document = json.loads(PATH.read_text(encoding='utf-8'))
    if document['schema_version'] != 1:
        raise ValueError('Unsupported season transition notice schema')
    seen = set()
    for item in document['notices']:
        if item['notice_id'] in seen or item['status'] not in {'draft', 'published', 'withdrawn'}:
            raise ValueError('Invalid season transition notice identity or status')
        utc(item['publish_at'])
        for language in ('tr', 'en'):
            if not item[f'rewards_{language}'].strip():
                raise ValueError('Season transition notice needs a bilingual reward summary')
        seen.add(item['notice_id'])
    return tuple(document['notices'])


CATALOG = load_notices()


def active_season_transition_notices(moment, read_settlements):
    due = [item for item in CATALOG if item['status'] == 'published' and utc(item['publish_at']) <= moment]
    if not due:
        return []
    periods = load_calendar().periods
    settlements = read_settlements()
    notices = []
    for item in due:
        settled_at = settlements.get(item['finished_season_id'])
        upcoming = periods.get(item['next_season_id'])
        if not settled_at or not upcoming or upcoming['status'] != 'published':
            continue
        sent_at = max(utc(item['publish_at']), utc(settled_at))
        if sent_at > moment:
            continue
        start = utc(upcoming['starts_at'])
        local_start = start.astimezone(TURKIYE_TIME)
        next_number = upcoming['season_number']
        finished_number = next_number - 1
        notices.append(dict(
            notice_id=item['notice_id'], kind='announcement', delivery='system_mail', created_at=sent_at.isoformat(),
            title_tr=f'Sezon {finished_number} sona erdi',
            title_en=f'Season {finished_number} has ended',
            body_tr=(f'Kazandığın kapanış ödüllerini mesaj kutundan alabilirsin.\n\n'
                     f'Sezon {next_number} için planlanan başlangıç {local_start.day} {TR_MONTHS[local_start.month - 1]} '
                     f'{local_start.year}, saat {local_start:%H.%M} (Türkiye saati).\n\n{item["rewards_tr"]}'),
            body_en=(f'Any end-of-season rewards you earned are in your inbox.\n\n'
                     f'Season {next_number} is scheduled to start on {EN_MONTHS[start.month - 1]} {start.day}, '
                     f'{start.year} at {start:%H:%M} UTC.\n\n{item["rewards_en"]}'),
        ))
    return sorted(notices, key=lambda item: item['created_at'])
