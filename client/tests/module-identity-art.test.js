const test=require('node:test'),assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const read=file=>fs.readFileSync(path.join(__dirname,'../src',file),'utf8');
function setup(admitted){
  const sandbox={GRIDSHARD_CANON_MODULES:admitted?[
    {id:'recoil_cannon',name_tr:'Geri Tepme Topu',name_en:'Recoil Cannon'},
    {id:'ember_launcher',name_tr:'Kor Fırlatıcı',name_en:'Ember Launcher'},
  ]:[]};
  for(const file of ['module-layer-data.js','battle/recoil-cannon-art-data.js','battle/ember-launcher-art-data.js','module-device-art.js','battle/module-card-view.js'])vm.runInNewContext(read(file),sandbox);
  return sandbox;
}
test('admitted candidate has the same painting for ID and legacy name-only collection/reward callers',()=>{
  const {GridshardModuleCardView:view}=setup(true);
  const expected=view.emblemFor({definition_id:'recoil_cannon'});
  assert.match(expected,/<img/);assert.match(expected,/recoil_cannon-ne\.webp/);
  assert.equal(view.emblemFor({nameTr:'Geri Tepme Topu'}),expected);
  assert.equal(view.emblemFor({name_tr:'Recoil Cannon'}),expected);
});
test('unpublished candidate and explicitly unknown identities cannot inherit an admitted painting',()=>{
  const inactive=setup(false),active=setup(true);
  assert.doesNotMatch(inactive.GridshardModuleCardView.emblemFor({nameTr:'Geri Tepme Topu'}),/<img/);
  assert.equal(active.GridshardModuleDeviceArt.idFor({definition_id:'unknown',nameTr:'Geri Tepme Topu'}),null);
});
test('Ember art resolves identically for results, profile decks and localized request records',()=>{
  const {GridshardModuleCardView:view}=setup(true);
  const expected=view.emblemFor({definition_id:'ember_launcher',name_tr:'Eski kayıt'});
  assert.match(expected,/ember_launcher-y02\.webp/);
  assert.equal(view.emblemFor({definitionId:'ember_launcher'}),expected);
  assert.equal(view.emblemFor({name_tr:'Kor Fırlatıcı'}),expected);
  assert.equal(view.emblemFor({nameTr:'Ember Launcher'}),expected);
  assert.doesNotMatch(setup(false).GridshardModuleCardView.emblemFor({definition_id:'ember_launcher'}),/<img/);
});
