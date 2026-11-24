const {test}=require('node:test');const assert=require('node:assert/strict');
const {itemState}=require('../src/collection-view.js');
const item={id:'f',nameTr:'Çerçeve',nameEn:'Frame',field:'avatar_frame_id',inventoryPool:'competition',releases:[]};
test('unpublished preview never manufactures ownership or a dated release',()=>{
  const v=itemState({...item,releases:[{status:'draft',source:'season_road',periodId:'future'}]});
  assert.equal(v.owned,false);assert.equal(v.equipped,false);assert.deepEqual(v.archive,[]);assert.match(v.state,/henüz açılmadı/);
});
test('ownership and selection are independent of retired reward availability',()=>{
  const v=itemState({...item,releases:[{status:'retired',source:'season_leaderboard',periodId:'S1'}]},
    {language:'en',cosmetics:{unlockedAvatarFrameIds:['f'],selected_avatar_frame_id:'f'}});
  assert.equal(v.equipped,true);assert.match(v.track,/prestige/);assert.deepEqual(v.archive,['Season standings · S1']);
});
test('team ownership is from the actual team, never the player preview',()=>{
  const t={...item,field:'team_frame_id'};
  assert.equal(itemState(t,{cosmetics:{unlockedAvatarFrameIds:['f']}}).owned,false);
  assert.equal(itemState(t,{team:{team_id:'t',appearance_unlocked:{frame_id:['f']},appearance:{frame_id:'f'}}}).equipped,true);
});
