from app.analytics_operations import after_commit,defer_measurement
import pytest

def test_analytics_is_after_commit_and_failure_never_changes_result():
    order=[]
    def action():
        defer_measurement('p','reward_delivered',{'source':'choice'},identity='owned')
        order.append('committed');return 'reward'
    def observe(*event):
        assert order==['committed'];raise OSError('sink unavailable')
    assert after_commit(action,observe)()=='reward'

def test_failed_transaction_and_failed_nested_scope_discard_observations():
    events=[]
    def fail():
        defer_measurement('p','reward_delivered',{'source':'choice'})
        raise ValueError('rollback')
    wrapped=after_commit(fail,lambda *e:events.append(e))
    with pytest.raises(ValueError):wrapped()
    def parent():
        try:wrapped()
        except ValueError:pass
        defer_measurement('p','cosmetic_equipped',{'scope':'player'})
    after_commit(parent,lambda *e:events.append(e))()
    assert len(events)==1 and events[0][1]=='cosmetic_equipped'

def test_nested_success_dispatches_once_only_after_outer_success():
    events=[]
    child=after_commit(lambda:defer_measurement('p','offer_viewed',{'surface':'shop'}),lambda *e:events.append(e))
    def parent():
        child();assert events==[]
    after_commit(parent,lambda *e:events.append(e))()
    assert len(events)==1
