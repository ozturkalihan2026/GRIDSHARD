const {test,expect}=require('@playwright/test');
const {waitForParticipantReady}=require('./ui-helpers');

test.beforeEach(async({page})=>{
  test.skip(process.env.GRIDSHARD_E2E_RECOIL_CANNON!=='1','Owned future-card fixture only');
  await page.addInitScript(()=>localStorage.setItem('gridshard.tutorial.v1','complete'));
  await page.route('**/src/canon-data.js',async route=>{
    const original=await route.fetch();
    const response=await page.request.get('/__e2e/recoil/catalog',{headers:{'x-gridshard-e2e':'recoil-local-only'}});
    expect(response.ok()).toBe(true);
    await route.fulfill({response:original,body:(await original.text())+
      '\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'+JSON.stringify(await response.json())+']);\n'});
  });
});

async function prepare(page,config,language){
  await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
  await page.evaluate(async config=>{
    const r=await fetch(`/__e2e/recoil/${GridshardAuth.session.playerId}/prepare`,{
      method:'POST',headers:{'x-gridshard-e2e':'recoil-local-only','Content-Type':'application/json'},body:JSON.stringify(config)});
    if(!r.ok)throw Error('Prepare '+r.status);
  },config);
  const ready=page.waitForResponse(r=>/\/meta-progression$/.test(new URL(r.url()).pathname)&&r.status()===200);
  await page.reload();await waitForParticipantReady(page,60000);
  const payload=await (await ready).json();
  await page.evaluate(lang=>GridshardI18n.apply(lang),language);
  await page.locator('[data-shell-screen="modules"]').click();
  await page.locator('[data-card-page="modules"]').click();
  const tile=page.locator('#module-collection-grid [data-module-definition-id="recoil_cannon"]');
  await expect(tile.locator('img.module-device-icon')).toHaveCount(1);
  await expect.poll(()=>tile.locator('img.module-device-icon').evaluate(img=>img.complete&&img.naturalWidth>0)).toBe(true);
  await tile.click();
  await page.locator('#module-quick-info').click();
  await expect(page.locator('#module-detail-dialog')).toBeVisible();
  return payload.module_collection.find(m=>m.definition_id==='recoil_cannon');
}

async function fit(page){
  for(const tab of ['overview','stats','talents']){
    await expect(page.locator(`[data-module-detail-tab="${tab}"]`)).toBeInViewport({ratio:0.99});
  }
  expect(await page.locator('#module-detail-dialog').evaluate(n=>{
    const r=n.getBoundingClientRect();
    return r.left>=0&&r.right<=innerWidth+1&&r.top>=0&&r.bottom<=innerHeight+1&&n.scrollWidth<=n.clientWidth+1;
  })).toBe(true);
  expect(await page.locator('#module-detail-tab-content').evaluate(n=>n.scrollWidth<=n.clientWidth+1)).toBe(true);
  if(await page.locator('#module-detail-dialog').getAttribute('data-detail-tab')==='overview'){
    expect(await page.locator('#module-detail-tab-content').evaluate(n=>n.getBoundingClientRect().height)).toBeGreaterThanOrEqual(80);
  }
  expect(await page.locator('#module-detail-art img').evaluateAll(nodes=>nodes.length>0&&nodes.every(n=>n.complete&&n.naturalWidth>0))).toBe(true);
  if(await page.evaluate(()=>document.documentElement.lang==='en')){
    expect(await page.locator('#module-detail-dialog').innerText()).not.toMatch(/[çğıöşüÇĞİÖŞÜ]|SIFIRLA/);
  }
}

test('locked card explains free peak unlock and previews all eight talents in TR/EN without spending',async({page},info)=>{
  test.setTimeout(180000);
  const mutations=[],errors=[];
  page.on('request',r=>{if(r.method()==='POST'&&/\/modules\/recoil_cannon\//.test(r.url()))mutations.push(r.url());});
  page.on('pageerror',e=>errors.push(e.message));
  for(const [language,width] of [['tr',320],['en',393]]){
    await page.setViewportSize({width,height:width===320?568:852});
    const item=await prepare(page,{peak:599},language);
    expect(item.unlocked).toBe(false);
    await expect(page.locator('#module-detail-name')).toHaveText(language==='en'?'Recoil Cannon':'Geri Tepme Topu');
    await expect(page.locator('#module-detail-art')).toHaveAttribute('aria-label',language==='en'?'Recoil Cannon artwork':'Geri Tepme Topu görseli');
    await expect(page.locator('.module-acquisition-note')).toContainText(language==='en'?'600 peak trophies':'600 zirve kupası');
    await expect(page.locator('.module-acquisition-note')).toContainText(language==='en'?'stays unlocked':'tekrar kilitlenmez');
    await expect(page.locator('.module-counterplay-note')).toContainText('EMP');
    await expect(page.locator('#module-detail-status')).toContainText(language==='en'?'for free':'ücretsiz');
    await expect(page.locator('#module-detail-upgrade')).toBeDisabled();
    await expect(page.locator('#module-detail-select')).toBeDisabled();
    await fit(page);
    await page.screenshot({path:`qa_reports/card01-collection-lock-${language}-${info.project.name}.png`});
    await page.locator('[data-module-detail-tab="stats"]').click();
    await expect(page.locator('[data-stat="special-recoil_hp"] dt')).toHaveText(language==='en'?'Self HP lost per shot':'Atış başına kendi CAN kaybı');
    await expect(page.locator('[data-stat="special-recoil_hp"] dd')).toHaveText('16');
    await expect(page.locator('.module-stat-signature')).toContainText(language==='en'?'Recoil':'Geri tepme');
    await fit(page);
    await page.locator('[data-module-detail-tab="talents"]').click();
    const buttons=page.locator('.module-talent-choices button');
    await expect(buttons).toHaveCount(8);
    for(let i=0;i<8;i++){
      const choice=item.talents[Math.floor(i/2)].choices[i%2];
      await expect(buttons.nth(i)).toHaveAttribute('data-selectable','false');
      await buttons.nth(i).click();
      await expect(page.locator('#module-detail-tab-content .module-detail-tab-intro')).toHaveText(language==='en'?choice.description_en:choice.description_tr);
    }
    expect(await page.locator('.module-talent-level strong').allTextContents()).toEqual((language==='en'?['LV 6','LV 9','LV 12','LV 15']:['SV 6','SV 9','SV 12','SV 15']));
    await fit(page);
    await page.screenshot({path:`qa_reports/card01-collection-talents-${language}-${info.project.name}.png`});
  }
  expect(mutations).toEqual([]);expect(errors).toEqual([]);
});

test('owned card retains peak ownership, correct upgrade deltas and selected max-level branches in TR/EN',async({page},info)=>{
  test.setTimeout(180000);
  const mutations=[];
  page.on('request',r=>{if(r.method()==='POST'&&/\/modules\/recoil_cannon\//.test(r.url()))mutations.push(r.url());});
  for(const language of ['tr','en']){
    await page.setViewportSize({width:320,height:568});
    let item=await prepare(page,{peak:600,rating:0,level:1},language);
    expect(item.unlocked).toBe(true);expect(item.level).toBe(0);
    await expect(page.locator('.module-acquisition-note strong')).toHaveText(language==='en'?'PERMANENTLY OWNED':'KALICI KOLEKSİYONUNDA');
    await page.locator('[data-module-detail-tab="stats"]').click();
    await expect(page.locator('[data-stat="hp"] dd')).toContainText('240');
    await expect(page.locator('[data-stat="special-recoil_hp"] .stat-next-gain')).toHaveText('+1');
    await expect(page.locator('[data-stat="special-recoil_hp"] .stat-next-gain')).toHaveClass(/is-cost-increase/);
    item=await prepare(page,{peak:600,rating:0,level:15,talents:{0:'power',1:'resilience',2:'power',3:'resilience'}},language);
    await expect(page.locator('#module-detail-level')).toHaveText(language==='en'?'LEVEL 15':'SEVİYE 15');
    await expect(page.locator('#module-detail-upgrade')).toBeDisabled();
    await page.locator('[data-module-detail-tab="stats"]').click();
    await expect(page.locator('[data-stat="hp"] dd')).toHaveText(String(item.stats.max_hp));
    await expect(page.locator('[data-stat="special-recoil_hp"] dd')).toHaveText('21');
    await expect(page.locator('.stat-next-gain')).toHaveCount(0);
    await page.locator('[data-module-detail-tab="talents"]').click();
    await expect(page.locator('.module-talent-choices .is-selected')).toHaveCount(4);
    await expect(page.locator('.module-talent-reset .cost-chip b')).toHaveText('100');
    await expect(page.locator('.module-talent-reset')).toBeDisabled();
    await expect(page.locator('.module-talent-reset')).toContainText(language==='en'?'RESET':'SIFIRLA');
    await expect(page.locator('.module-talent-reset-panel')).toContainText(language==='en'?'4 selections':'4 seçim');
    for(let i=0;i<8;i++){
      await page.locator('.module-talent-choices button').nth(i).click();
      const choice=item.talents[Math.floor(i/2)].choices[i%2];
      await expect(page.locator('#module-detail-tab-content .module-detail-tab-intro')).toHaveText(language==='en'?choice.description_en:choice.description_tr);
    }
    await fit(page);
    await page.screenshot({path:`qa_reports/card01-collection-max-${language}-${info.project.name}.png`});
  }
  expect(mutations).toEqual([]);
});
