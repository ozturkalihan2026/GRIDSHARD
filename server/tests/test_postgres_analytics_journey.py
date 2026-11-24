from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from uuid import uuid4
import os
import pytest
from app import main as gateway
from app.analytics_operations import defer_measurement
from app.postgres_product_analytics import PostgresProductAnalyticsService
from app.player_settings import analytics_enabled
from test_postgres_social_api import social_db  # noqa: F401

@pytest.fixture
def analytics_db(social_db,tmp_path,monkeypatch):
    pool,players,platform,ids=social_db
    service=PostgresProductAnalyticsService(pool,tmp_path/'never-a-json-mirror.json',b'test-only-key',
        lambda owner:bool((p:=players.load(owner)) and analytics_enabled(p.settings)))
    monkeypatch.setattr(gateway,'product_analytics_service',service)
    try:yield service,pool,players,ids
    finally:
        gateway.product_measurement_dispatcher.queue.join()
        for owner in ids:service.erase_player(owner)
        assert not service.path.exists()

def enable(owner):
    return gateway.update_player_settings(owner,gateway.PlayerSettingsRequest(
        analytics_consent=True,analytics_birth_year=datetime.now(timezone.utc).year-30))

def test_actual_pg_consent_cohort_parallel_idempotency_and_erasure(analytics_db):
    service,_,players,(owner,_,_)=analytics_db
    assert not service.begin_cohort(owner,'new_player')
    enable(owner)
    assert [e['dimensions'] for e in service.events_for(owner)]==[{'category':'late_opt_in'}]
    with ThreadPoolExecutor(max_workers=6) as workers:
        recorded=list(workers.map(lambda i:service.transition(owner,'match_requested','arena',transition_id=str(i)),range(12)))
    assert sum(recorded)==1
    gateway.update_player_settings(owner,gateway.PlayerSettingsRequest(analytics_consent=False))
    assert service.events_for(owner)==[]
    assert not service.record(owner,'offer_viewed',{'surface':'shop'})

def test_actual_pg_rollback_does_not_emit_reward_and_commit_emits_once(analytics_db):
    service,_,players,(owner,_,_)=analytics_db;enable(owner)
    @gateway.persistent_operation
    def operation(player_id,fail):
        p=gateway.player_profile_service.get_or_create(player_id);p.circuit_credits+=10
        gateway.persist_player_data(player_id)
        defer_measurement(player_id,'reward_delivered',{'source':'choice'},identity='frozen-entitlement')
        if fail:raise RuntimeError('injected rollback')
        return {'committed':True}
    before=players.load(owner).profile['meta_progression_state']['circuit_credits']
    with pytest.raises(RuntimeError):operation(owner,True)
    gateway.product_measurement_dispatcher.queue.join()
    assert players.load(owner).profile['meta_progression_state']['circuit_credits']==before
    assert not any(e['type']=='reward_delivered' for e in service.events_for(owner))
    assert operation(owner,False)=={'committed':True}
    gateway.product_measurement_dispatcher.queue.join()
    assert sum(e['type']=='reward_delivered' for e in service.events_for(owner))==1

def test_actual_pg_reload_and_read_only_aggregate_use_the_pg_document(analytics_db,tmp_path):
    service,pool,players,(owner,_,_)=analytics_db;enable(owner)
    again=PostgresProductAnalyticsService(pool,tmp_path/'also-not-a-mirror',b'test-only-key',service._consent_provider)
    assert again.events_for(owner)==service.events_for(owner)
    from tools.product_analytics_report import read_postgres
    events=read_postgres(os.environ['GRIDSHARD_TEST_DATABASE_URL'])
    assert any(e['type']=='cohort_started' for e in events)
    assert 'events' not in service.aggregate_snapshot()
    assert not again.path.exists()
