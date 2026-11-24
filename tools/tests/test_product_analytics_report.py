import json
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
import product_analytics_report as report

def test_missing_source_never_becomes_a_zero_player_report(tmp_path,capsys):
    assert report.main(['--source','json','--path',str(tmp_path/'missing')])==2
    output=capsys.readouterr();assert output.out=='' and 'unavailable' in output.err

def test_production_refuses_a_json_substitute(tmp_path,monkeypatch):
    monkeypatch.setenv('GRIDSHARD_RUNTIME_MODE','production')
    with pytest.raises(SystemExit):report.main(['--source','json','--path',str(tmp_path/'missing')])

def test_json_report_is_aggregate_and_without_raw_events(tmp_path,capsys):
    path=tmp_path/'a.json';path.write_text(json.dumps({'schema_version':1,'events':[]}))
    assert report.main(['--source','json','--path',str(path)])==0
    result=json.loads(capsys.readouterr().out);assert result['backend']=='json'
    assert result['retention']==[] and 'events' not in result

def test_postgres_is_read_only_and_never_uses_a_json_file(monkeypatch):
    import psycopg
    queries=[]
    class C:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def execute(self,query):queries.append(query);return self
        def fetchone(self):return ([],)
    monkeypatch.setattr(psycopg,'connect',lambda dsn:C())
    assert report.read_postgres('local-synthetic-connection')==[]
    assert queries[0]=='SET TRANSACTION READ ONLY'
    assert len(queries)==2 and 'product_analytics_document' in queries[1]
