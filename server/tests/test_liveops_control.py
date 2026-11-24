from copy import deepcopy
import pytest
from app.liveops_control import paused,paused_sources,write_control,read_control
from app import reward_choices as choices,shop_offers
from test_reward_choices import profile,earn,battle
from test_shop_transactions import funded,quote,buy
from test_shop_offers import catalog
from test_free_economy_rewards import clock  # noqa: F401

def test_pause_is_explicit_and_unknown_flags_are_rejected(monkeypatch):
    monkeypatch.delenv('GRIDSHARD_PAUSE_NEW_CONTENT',raising=False)
    assert paused_sources()==set()
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT','engineer_case,shop_offers')
    assert paused('engineer_case') and not paused('competitions')
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT','erase_earned_rights')
    with pytest.raises(ValueError):paused_sources()

def test_hot_control_needs_no_restart_and_corruption_only_closes_new_admissions(tmp_path,monkeypatch,clock):
    monkeypatch.setenv('GRIDSHARD_RUNTIME_DATA_DIR',str(tmp_path))
    monkeypatch.delenv('GRIDSHARD_PAUSE_NEW_CONTENT',raising=False)
    p=profile();identity=earn(p,clock[0])
    write_control(tmp_path,pause=['engineer_case'])
    assert paused('engineer_case')
    assert not choices.view(p,moment=clock[0])['earning_enabled']
    assert choices.view(p,moment=clock[0])['pending'][0]['entitlement_id']==identity
    (tmp_path/'liveops_admission_pauses.json').write_text('{damaged')
    assert paused_sources()=={'shop_offers','engineer_case','competitions'}
    receipt=choices.claim(p,identity,'attack',request_id='after-control-damage',moment=clock[0])
    assert receipt['rewards']['module_shards']>0
    with pytest.raises(ValueError):write_control(tmp_path,resume=['engineer_case'])
    write_control(tmp_path,resume=['engineer_case'],replace_corrupt=True)
    assert not paused('engineer_case') and paused('shop_offers')

def test_pause_freezes_new_progress_but_delivers_frozen_case_after_catalog_changes(clock,monkeypatch):
    p=profile();identity=earn(p,clock[0])
    partial=profile('partial');
    for i in range(11):battle(partial,f'partial-{i}',clock[0])
    before=deepcopy(partial.reward_choice_state)
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT','engineer_case')
    assert battle(partial,'new-after-pause',clock[0]) is None
    assert partial.reward_choice_state==before
    view=choices.view(p,moment=clock[0]);assert not view['earning_enabled'] and len(view['pending'])==1
    receipt=choices.claim(p,identity,'attack',request_id='pause-claim',moment=clock[0])
    assert choices.claim(p,identity,'attack',request_id='pause-replay',moment=clock[0])==receipt

def test_paused_offer_blocks_new_purchase_but_existing_receipt_replays(clock,monkeypatch):
    c=catalog();p=funded();q=quote(p,c,clock[0]);receipt=buy(p,c,q,clock[0])
    wallet=p.circuit_credits
    monkeypatch.setenv('GRIDSHARD_PAUSE_NEW_CONTENT','shop_offers')
    assert buy(p,c,q,clock[0])==receipt and p.circuit_credits==wallet
    with pytest.raises(shop_offers.ShopOfferError) as rejected:quote(funded(),c,clock[0])
    assert rejected.value.code=='offer_rollout_closed'
