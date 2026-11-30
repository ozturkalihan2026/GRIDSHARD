"""Dated System mail released after the server finishes a season rollover."""
from datetime import timedelta, timezone
import json
from pathlib import Path

from .liveops_calendar import expected_sources, load_calendar, utc
from .first_season_profile import PROFILE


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


def _reward_summary(upcoming):
    from .cosmetic_releases import REGISTRY

    labels = {
        'season_road': ('Sezon Yolu', 'Season Road'),
        'season_leaderboard': ('Sezon lider panosu', 'Season leaderboard'),
        'team_tournament': ('Takımlar Arası Turnuva', 'Team Tournament'),
        'weekly_tournament': ('Haftalık Devre Turnuvası', 'Weekly Circuit Tournament'),
    }
    parts = [[], []]
    for key in expected_sources(utc(upcoming['starts_at'])):
        release = REGISTRY.releases.get(key)
        if not release or release['status'] not in {'published', 'retired'}:
            return None
        if release.get('reward_kind') == 'resource_only':
            names = [['Devre Kredisi, Akı ve modül parçaları'], ['Circuit Credits, Flux and module shards']]
        else:
            identities = dict.fromkeys(identity for placement in release['placements']
                                       for identity in placement['cosmetics'].values())
            names = [[REGISTRY.items[identity][f'name_{lang}'] for identity in identities] for lang in ('tr', 'en')]
        for index, label in enumerate(labels[key[0]]):
            entry = f'{label} · {", ".join(names[index])}'
            if entry not in parts[index]:
                parts[index].append(entry)
    return '\n'.join(parts[0]), '\n'.join(parts[1])


def active_season_transition_notices(moment, read_settlements):
    periods = load_calendar().periods
    current_periods = {row['season_number']: row for row in periods.values() if row['status'] in {'published', 'retired'}}
    templates = {item['next_season_id']: item for item in CATALOG}
    due = []
    for upcoming in current_periods.values():
        number = upcoming['season_number']
        previous = current_periods.get(number - 1)
        if number == 2:
            finished_id = PROFILE['season_id']
            ends_at = utc(PROFILE['starts_at']) + timedelta(days=28)
        elif previous:
            finished_id = previous['id']
            ends_at = utc(previous['ends_at'])
        else:
            continue
        if utc(upcoming['starts_at']) < ends_at:
            continue
        item = templates.get(upcoming['id'])
        if item and (item['status'] != 'published' or item['finished_season_id'] != finished_id):
            continue
        send_after = max(ends_at, utc(item['publish_at'])) if item else ends_at
        if moment >= send_after:
            due.append((upcoming, item, finished_id, ends_at, send_after))
    if not due:
        return []

    settlements = read_settlements()
    notices = []
    for upcoming, item, finished_id, ends_at, send_after in due:
        settled_at = settlements.get(finished_id)
        if not settled_at:
            continue
        delivered_at = utc(settled_at)
        if delivered_at < ends_at or delivered_at > moment:
            continue
        sent_at = max(send_after, delivered_at)
        start = utc(upcoming['starts_at'])
        local_start = start.astimezone(TURKIYE_TIME)
        next_number = upcoming['season_number']
        finished_number = next_number - 1
        if item:
            notice_id = item['notice_id']
            rewards = item['rewards_tr'], item['rewards_en']
        else:
            notice_id = f'season-transition-{finished_number}-{next_number}'
            rewards = _reward_summary(upcoming)
            if rewards is None:
                continue
        notices.append(dict(
            notice_id=notice_id, kind='announcement', delivery='system_mail', created_at=sent_at.isoformat(),
            title_tr=f'Sezon {finished_number} sona erdi',
            title_en=f'Season {finished_number} has ended',
            body_tr=(f'Kazandığın kapanış ödüllerini mesaj kutundan alabilirsin.\n\n'
                     f'Sezon {next_number} için planlanan başlangıç {local_start.day} {TR_MONTHS[local_start.month - 1]} '
                     f'{local_start.year}, saat {local_start:%H.%M} (Türkiye saati).\n\n{rewards[0]}'),
            body_en=(f'Any end-of-season rewards you earned are in your inbox.\n\n'
                     f'Season {next_number} is scheduled to start on {EN_MONTHS[start.month - 1]} {start.day}, '
                     f'{start.year} at {start:%H:%M} UTC.\n\n{rewards[1]}'),
        ))
    return sorted(notices, key=lambda item: item['created_at'])
