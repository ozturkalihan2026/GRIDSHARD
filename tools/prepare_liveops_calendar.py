"""Prepare an inert followup calendar profile; never writes server/data."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'))
from app.liveops_calendar import propose,LiveopsCalendar

OUTPUT=ROOT/'docs/planning/s2-liveops-calendar-draft-v1.json'

def build():
    draft=json.loads((ROOT/'docs/planning/season-2-reward-draft-v1.json').read_text(encoding='utf-8'))
    value={'schema_version':1,'periods':[propose(draft)]};LiveopsCalendar(value)
    return value

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write',action='store_true');args=p.parse_args()
    expected=build()
    if args.write:OUTPUT.write_text(json.dumps(expected,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    elif json.loads(OUTPUT.read_text(encoding='utf-8'))!=expected:raise SystemExit('Calendar proposal is stale')
    print(json.dumps({'draft':True,'periods':len(expected['periods']),'runtime_activation':False}))
