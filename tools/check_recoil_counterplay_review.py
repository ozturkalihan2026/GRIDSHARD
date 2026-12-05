"""Check targeted balance evidence without turning AI results into release approval."""
import hashlib
import json
from pathlib import Path
import statistics
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.recoil_counterplay_review import ROOT,OUTPUT,SOURCES,matrix,ledger,picks


def source_hashes():
    return {p:hashlib.sha256((ROOT/p).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in SOURCES}


def summarize(report):
    rows=report['matches'];groups={}
    for axis in sorted({r['case']['axis'] for r in rows}):
        part=[r for r in rows if r['case']['axis']==axis]
        groups[axis]=dict(matches=len(part),finished=sum(r['finished'] for r in part),
            slot_wins=sum(r['slot_won'] for r in part),
            median_seconds=statistics.median(r['seconds'] for r in part),
            both_cores_unchanged_last_300s=sum(not r['finished'] and min(r['core_unchanged_seconds'].values())>=300 for r in part))
    return groups


def validate(report):
    if report.get('release_accepted') is not False or report.get('human_win_rate') is not False:
        raise ValueError('AI diagnostics cannot approve a release or claim human win rates')
    rows=report['matches']
    if [r['case'] for r in rows]!=matrix():raise ValueError('Incomplete balance matrix')
    if report['source_hashes']!=source_hashes():raise ValueError('Balance review sources changed')
    pairs={}
    for row in rows:
        case=row['case']
        if not 0<row['seconds']<=900:raise ValueError('Invalid observation length')
        if row['slot_won']!=(row['winner']==case['side']):raise ValueError('Winner summary mismatch')
        if row['finished']:
            if row['reason']!='core_destroyed' or row['winner'] not in ('a','b'):
                raise ValueError('Unexpected finished battle outcome')
            loser='b' if row['winner']=='a' else 'a'
            if row['core_hp'][loser]!=0:raise ValueError('Finished battle still has a living losing core')
        elif row['seconds']!=900 or row['winner'] is not None or row['reason'] is not None:
            raise ValueError('Unfinished observation is not a full censored match')
        for key,value in row['tail_from_600s'].items():
            if not 0<=value<=row['total'].get(key,0):raise ValueError('Tail counters exceed full observation')
        if any(not 0<=seconds<=row['seconds'] for seconds in row['core_unchanged_seconds'].values()):
            raise ValueError('Invalid core inactivity observation')
        for owner,deck in row['decks'].items():
            expected_selections={key:picks(key,case['level'],case['full']) for key in deck}
            if owner==case['side'] and case['signature']:
                expected_selections[case['slot']]['1']=case['signature']
            if row['selected'][owner]!=expected_selections:
                raise ValueError('Selections changed outside the isolated signature choice')
            expected_cost=ledger(deck,{key:case['level'] for key in deck},row['selected'][owner])
            if row['module_costs'][owner]!=expected_cost:raise ValueError('Module ledger mismatch')
        if case['signature']:
            key=json.dumps({k:v for k,v in case.items() if k!='signature'},sort_keys=True)
            pairs.setdefault(key,{})[case['signature']]=row
    for pair in pairs.values():
        if set(pair)!={'power','resilience'}:raise ValueError('Missing matched signature branch')
        if pair['power']['module_costs']!=pair['resilience']['module_costs']:
            raise ValueError('Signature branches do not have equal resource costs')
        if pair['power']['core_skills']!=pair['resilience']['core_skills']:
            raise ValueError('Signature branches changed core skills')
        if pair['power']['decks']!=pair['resilience']['decks']:
            raise ValueError('Signature branches changed decks')
    return summarize(report)


def main():
    print(json.dumps(validate(json.loads(OUTPUT.read_text(encoding='utf-8'))),ensure_ascii=False))


if __name__=='__main__':main()
