const {test,expect}=require('@playwright/test');
const {waitForParticipantReady}=require('./ui-helpers');
test('consent creates a late-opt-in cohort, preview is not an equip or delivery, opt-out erases all',async({page})=>{
  test.setTimeout(120000);
  await page.addInitScript(()=>localStorage.setItem('gridshard.tutorial.v1','complete'));
  await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
  const read=()=>page.evaluate(async()=>{
    const r=await fetch('/analytics/my-events');if(!r.ok)throw Error('Analytics read '+r.status);return r.json();
  });
  expect((await read()).events).toEqual([]);
  await page.locator('#lobby-menu-button').click();
  await page.locator('#lobby-menu [data-open-screen="settings"]').click();
  await page.locator('[data-settings-tab="account"]').click();
  await page.locator('#settings-analytics-consent').check();
  await page.locator('#analytics-age-year').fill(String(new Date().getUTCFullYear()-30));
  const save=page.waitForResponse(r=>r.request().method()==='PUT'&&/\/settings\//.test(r.url()));
  await page.locator('#analytics-age-confirm').click();
  expect((await (await save).json()).analytics_consent).toBe(true);
  await expect.poll(async()=>((await read()).events||[]).filter(e=>e.type==='cohort_started').length).toBe(1);
  expect((await read()).events.find(e=>e.type==='cohort_started').dimensions).toEqual({category:'late_opt_in'});
  await page.evaluate(()=>document.querySelector('[data-open-screen="avatar"]').click());
  await page.locator('#avatar-customization-screen [data-open-cosmetic-collection]').click();
  await expect.poll(async()=>((await read()).events||[]).some(e=>e.type==='cosmetic_previewed')).toBe(true);
  const events=(await read()).events;
  expect(events.filter(e=>['cosmetic_equipped','reward_delivered'].includes(e.type))).toEqual([]);
  expect(JSON.stringify(events)).not.toMatch(/birth_year|module_definition_id|display_name|email/);
  const forged=await page.evaluate(async()=>{
    const r=await fetch('/analytics/events',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({event_type:'reward_delivered',dimensions:{source:'choice'},request_id:'a'.repeat(32)})});return r.status;
  });expect(forged).toBe(422);
  await page.keyboard.press('Escape');
  await page.evaluate(()=>document.querySelector('[data-open-screen="settings"]').click());
  await page.locator('[data-settings-tab="account"]').click();
  const off=page.waitForResponse(r=>r.request().method()==='PUT'&&/\/settings\//.test(r.url()));
  await page.locator('#settings-analytics-consent').uncheck();
  expect((await (await off).json()).analytics_consent).toBe(false);
  await expect.poll(async()=>(await read()).events).toEqual([]);
});
