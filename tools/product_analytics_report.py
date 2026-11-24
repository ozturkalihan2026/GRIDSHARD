"""Safe aggregate report. Explicit source; missing data is never an empty cohort."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'server'))
from app.product_analytics import validate_product_events,SCHEMA_VERSION
from app.analytics_journey import aggregate_journeys

def read_postgres(dsn):
    import psycopg
    if not dsn:raise ValueError('PostgreSQL source requires DATABASE_URL')
    with psycopg.connect(dsn) as connection:
        connection.execute('SET TRANSACTION READ ONLY')
        row=connection.execute('SELECT events FROM product_analytics_document WHERE singleton = TRUE').fetchone()
        if row is None or not isinstance(row[0],list):raise ValueError('Analytics document missing')
        return validate_product_events(row[0])

def read_json(path):
    payload=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(payload,dict) or payload.get('schema_version')!=SCHEMA_VERSION or not isinstance(payload.get('events'),list):
        raise ValueError('Invalid analytics document')
    return validate_product_events(payload['events'])

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source',choices=('json','postgres'),required=True)
    p.add_argument('--path',type=Path)
    args=p.parse_args(argv)
    if args.source=='json' and (args.path is None or os.environ.get('GRIDSHARD_RUNTIME_MODE')=='production'):
        p.error('JSON requires an explicit local path and cannot stand in for production PostgreSQL')
    if args.source=='postgres' and args.path is not None:p.error('PostgreSQL does not use a JSON path')
    try:
        events=read_json(args.path) if args.source=='json' else read_postgres(os.environ.get('DATABASE_URL'))
        report=aggregate_journeys(events,now_ms=round(time.time()*1000));report['backend']=args.source
    except Exception as exc:
        print(f'Aggregate source unavailable ({type(exc).__name__}); no retention result.',file=sys.stderr)
        return 2
    print(json.dumps(report,ensure_ascii=False,indent=2));return 0

if __name__=='__main__':raise SystemExit(main())
