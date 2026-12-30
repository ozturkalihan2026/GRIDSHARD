"""Reviewed finite periods. This file never opens a date or grants a reward."""
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
PATH=ROOT/'server/data/liveops_calendar_v1.json'
BUDGET_SOURCES=('server/data/reward_definitions_v1.json','server/data/free_economy_rewards_v1.json',
                'server/app/season_competition.py','server/app/player_profile.py')
EVENT_OPENING_MIN_VERSIONS = {7: '2.10.0', 8: '2.11.0', 9: '2.12.0', 10: '2.13.0', 11: '2.14.0', 12: '2.15.0'}
EVENT_OPENING_MODULES = {9: 'lock_cannon', 10: 'impact_brace', 12: 'countershot_cannon'}

def fingerprint(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

@lru_cache(maxsize=1)
def budget_sources():
    return {p:sha256((ROOT/p).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in BUDGET_SOURCES}

def utc(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00'))
    if d.tzinfo is None or d.utcoffset()!=timedelta(0):raise ValueError('Period requires explicit UTC')
    return d

def seal(profile):
    p=deepcopy(profile);p.pop('content_hash',None);return {**p,'content_hash':fingerprint(p)}

def expected_sources(start):
    season='gridshard_'+start.strftime('%Y_%m_%d')
    keys=[('season_road',season),('season_leaderboard',season),('team_tournament',start.date().isoformat())]
    for i in range(4):
        y,w,_=(start+timedelta(days=7*i)).isocalendar();keys.append(('weekly_tournament',f'{y}-W{w:02d}'))
    return keys

def resources(releases):
    result={k:0 for k in ('circuit_credits','flux_shards','module_shards')}
    for release in releases:
        for placement in release['placements']:
            for k in result:
                result[k] += placement.get('resources', {}).get(k, 0) + placement.get('currency_bonus', {}).get(k, 0)
            result['module_shards'] += placement.get('module_shard_bonus_ope', 0)
    return result


def _opening_events(profile):
    from .reward_definitions import _version

    events = profile['opening_events']
    minimum_version = EVENT_OPENING_MIN_VERSIONS.get(profile['season_number'])
    module = EVENT_OPENING_MODULES.get(profile['season_number'])
    if (minimum_version is None or profile['new_module_ids'] != ([module] if module else [])
            or _version(profile['minimum_server_version']) < _version(minimum_version)
            or not isinstance(events, list) or not (len(events) == 4 if module else 2 <= len(events) <= 4)):
        raise ValueError('Invalid reviewed season opening')
    by_week = {}
    identities = set()
    for item in events:
        if not isinstance(item, dict) or set(item) != {'week', 'event'}:
            raise ValueError('Invalid season opening event')
        week, identity = item['week'], item['event']
        if (type(week) is not int or not 1 <= week <= 4 or week in by_week
                or not isinstance(identity, str) or not identity or identity in identities):
            raise ValueError('Invalid or duplicate season opening event')
        by_week[week] = (identity, 'ready')
        identities.add(identity)
    return by_week


def propose(draft):
    from .cosmetic_releases import CosmeticReleaseRegistry
    registry=CosmeticReleaseRegistry(draft['cosmetic_catalog'])
    start=utc(draft['starts_at_proposed']);keys=expected_sources(start)
    releases={(r['source'],r['period_id']):r for r in draft['cosmetic_catalog']['releases']}
    if not set(keys)<=set(releases):raise ValueError('Missing source in offline proposal')
    # This is a prospective hash of reviewed publication, not a status mutation.
    selected=[{**releases[k],'status':'published'} for k in keys]
    for r in selected:r['content_hash']=registry.release_hash(r)
    profile = dict(id=draft['season_id'],season_number=draft['season_number'],status='draft',
        starts_at=draft['starts_at_proposed'],ends_at=draft['ends_at_proposed'],team_starts_at=draft['starts_at_proposed'],
        minimum_server_version='2.5.0',free_economy_revision=1,
        source_hashes={f'{r["source"]}:{r["period_id"]}':fingerprint(r) for r in selected},
        resource_budget=resources(selected),budget_sources=budget_sources())
    if 'opening_events' in draft:
        minimum_version = EVENT_OPENING_MIN_VERSIONS.get(profile['season_number'])
        module = draft.get('planned_module_id')
        profile.update(opening_events=deepcopy(draft['opening_events']), new_module_ids=[module] if module else [],
                       minimum_server_version=draft.get('minimum_server_version', minimum_version))
        _opening_events(profile)
    else:
        profile['new_module_ids'] = [draft['planned_module_id']]
    return seal(profile)

class LiveopsCalendar:
    def __init__(self,document):
        if (set(document) - {'next_season'} != {'schema_version', 'periods'}
                or document['schema_version'] != 1 or not isinstance(document['periods'], list)):
            raise ValueError('Invalid finite calendar')
        self.periods={};numbers=set();windows=[]
        for p in document['periods']:
            keys={'id','season_number','status','starts_at','ends_at','team_starts_at','minimum_server_version',
                  'new_module_ids','free_economy_revision','source_hashes','resource_budget','budget_sources','content_hash'}
            if set(p)-{'opening_events'}!=keys or seal(p)!=p or p['status'] not in {'draft','published','retired'}:raise ValueError('Unsealed period profile')
            start=utc(p['starts_at']);end=utc(p['ends_at'])
            if end-start!=timedelta(days=28) or utc(p['team_starts_at'])!=start or any((start.hour,start.minute,start.second,start.microsecond)):
                raise ValueError('Season and tournaments require four aligned full UTC weeks')
            if p['id']!='gridshard_'+start.strftime('%Y_%m_%d') or p['id'] in self.periods or type(p['season_number']) is not int or p['season_number']<2 or p['season_number'] in numbers:
                raise ValueError('Duplicate or non-followup season')
            if set(p['source_hashes'])!={f'{a}:{b}' for a,b in expected_sources(start)}:raise ValueError('Missing period source adapter')
            if 'opening_events' in p:
                _opening_events(p)
            elif p['season_number'] in EVENT_OPENING_MODULES:
                raise ValueError('Season module release requires the reviewed event weeks')
            elif (not isinstance(p['new_module_ids'], list) or not p['new_module_ids']
                  or any(not isinstance(identity, str) or not identity for identity in p['new_module_ids'])
                  or len(set(p['new_module_ids'])) != len(p['new_module_ids'])):
                raise ValueError('A followup requires fresh modules')
            if p['free_economy_revision']!=1 or set(p['resource_budget'])!={'circuit_credits','flux_shards','module_shards'} or any(type(x)is not int or x<0 for x in p['resource_budget'].values()):raise ValueError('Missing reviewed budget')
            if any(start<old_end and end>old_start for old_start,old_end in windows):raise ValueError('Overlapping periods')
            windows.append((start,end));numbers.add(p['season_number']);self.periods[p['id']]=deepcopy(p)

        self.next_season = deepcopy(document.get('next_season'))
        if self.next_season is not None:
            planned = self.next_season
            if (not isinstance(planned, dict) or set(planned) != {'number', 'starts_at', 'intermission_days'}
                    or type(planned['number']) is not int or planned['number'] < 3
                    or not isinstance(planned['starts_at'], str)
                    or type(planned['intermission_days']) is not int or not 7 <= planned['intermission_days'] <= 14):
                raise ValueError('Invalid next season plan')
            start = utc(planned['starts_at'])
            if start != start.replace(hour=0, minute=0, second=0, microsecond=0):
                raise ValueError('Planned season opening must be at midnight UTC')
            previous = next((p for p in self.periods.values() if p['season_number'] == planned['number'] - 1), None)
            scheduled = next((p for p in self.periods.values() if p['season_number'] == planned['number']), None)
            if ((previous and start - utc(previous['ends_at']) != timedelta(days=planned['intermission_days']))
                    or (scheduled and utc(scheduled['starts_at']) != start)):
                raise ValueError('Planned season date differs from the approved intermission')

    def upcoming_start(self, moment):
        starts = [p['starts_at'] for p in self.periods.values()
                  if p['status'] == 'published' and utc(p['starts_at']) > moment]
        planned = self.next_season
        if planned and moment < utc(planned['starts_at']) and any(
            p['season_number'] == planned['number'] - 1 and p['status'] == 'published'
            and utc(p['ends_at']) <= moment for p in self.periods.values()
        ):
            starts.append(planned['starts_at'])
        return min(starts, key=utc, default='')

    def ready(self,identity,*,registry,runtime_specs,module_manifest,economy_policy,server_version):
        p=self.periods.get(identity)
        if not p or p['status']!='published':return False
        try:
            from .reward_definitions import _version
            if _version(server_version)<_version(p['minimum_server_version']) or p['budget_sources']!=budget_sources():return False
            if identity not in economy_policy['approved_seasons']:return False
            if utc(p['starts_at'])<utc(economy_policy['earliest_effective_at']):return False
            if _version(server_version)<_version(economy_policy['minimum_server_version']):return False
            if not self._opening_content_ready(p, runtime_specs, module_manifest):
                return False
            selected=[]
            for key in expected_sources(utc(p['starts_at'])):
                r=registry.releases.get(key)
                if not r or r['status']!='published' or fingerprint(r)!=p['source_hashes'][f'{key[0]}:{key[1]}']:return False
                cap={'season_road':40,'season_leaderboard':10,'weekly_tournament':3,'team_tournament':3}[key[0]]
                if any(not 1<=a['slot']<=cap for a in r['placements']):return False
                selected.append(r)
            if resources(selected)!=p['resource_budget']:return False
            return True
        except (KeyError,TypeError,ValueError):return False

    @staticmethod
    def _opening_content_ready(profile, runtime_specs, module_manifest):
        if 'opening_events' in profile:
            from .weekly_event_calendar import SLOTS

            configured = {week: slot for (season, week), slot in SLOTS.items()
                          if season == profile['season_number']}
            if configured != _opening_events(profile):
                return False
            if not profile['new_module_ids']:
                return not any(row.get('status') == 'published' and row.get('season_number') == profile['season_number']
                               for row in module_manifest['roadmap'])

        from .season_module_releases import validate_season_release

        release = next((row for row in module_manifest['roadmap'] if row.get('season_id') == profile['id']
                        and row.get('season_number') == profile['season_number']), None)
        if not release or release.get('status') != 'published':
            return False
        expected = set(profile['new_module_ids'])
        ids = validate_season_release(release, existing_ids=set(runtime_specs) - expected)
        return set(ids) == expected and expected <= set(runtime_specs)

@lru_cache(maxsize=1)
def load_calendar():
    return LiveopsCalendar(json.loads(PATH.read_text(encoding='utf-8')))


def published_period(moment, *, after):
    return next((period for period in load_calendar().periods.values()
                 if period['status'] == 'published'
                 and after <= utc(period['starts_at']) <= moment < utc(period['ends_at'])), None)


def published_period_for_date(start, *, after):
    identity = 'gridshard_' + start.strftime('%Y_%m_%d')
    period = load_calendar().periods.get(identity)
    if period and period['status'] == 'published' and after <= utc(period['starts_at']):
        return period

def content_ready(moment,start):
    from .cosmetic_releases import REGISTRY
    from .module_roster import MODULE_SPECS
    from .season_module_releases import MANIFEST
    from .free_economy_rewards import POLICY,cutover
    from .version import VERSION
    effective = cutover()
    if effective is None or moment < effective:return False
    offset=(moment-start).days//28
    current=start+timedelta(days=28*offset)
    identity='gridshard_'+current.strftime('%Y_%m_%d')
    return load_calendar().ready(identity,registry=REGISTRY,runtime_specs=MODULE_SPECS,module_manifest=MANIFEST,
        economy_policy=POLICY,server_version=VERSION)
