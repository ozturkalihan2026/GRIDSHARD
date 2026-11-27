const {test,expect}=require('@playwright/test');
const {waitForParticipantReady}=require('./ui-helpers');
const pairs=Object.fromEntries(['magnetic_bridge','copper_weave','broken_ring','reactor_shutter','prism_cradle','turbine_gear'].map(key=>[key,[key+'_frame',key+'_background']]));
test.beforeEach(async({page})=>{
  test.skip(process.env.GRIDSHARD_E2E_SEASON_COSMETICS!=='1','Isolated owned season art fixture only');
  await page.addInitScript(()=>localStorage.setItem('gridshard.tutorial.v1','complete'));
});
async function prepare(page,owned=false,theme='magnetic_bridge'){
  await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
  const seeded=await page.evaluate(async state=>{
    const r=await fetch(`/__e2e/season-cosmetics/${GridshardAuth.session.playerId}/prepare`,{method:'POST',headers:{'x-gridshard-e2e':'season-art-local-only','Content-Type':'application/json'},body:JSON.stringify(state)});
    if(!r.ok)throw Error('Fixture '+r.status);return r.json();
  },{owned,theme});
  await page.reload();await waitForParticipantReady(page,60000);return seeded;
}
async function navigate(page,screen){await page.evaluate(screen=>document.querySelector(`button[data-open-screen="${screen}"]`).click(),screen);await expect(page.locator('body')).toHaveAttribute('data-app-screen',screen);}
async function appearance(page,frame,background,host='#profile-summary-panel .profile-hero',avatar='#profile-hero-avatar'){
  await expect(page.locator(avatar)).toHaveAttribute('data-frame',frame);
  await expect(page.locator(host)).toHaveAttribute('data-profile-background',background);
  expect(await page.locator(avatar).evaluate(n=>getComputedStyle(n,'::after').backgroundImage)).toContain(frame+'.svg');
  expect(await page.locator(host).evaluate(n=>getComputedStyle(n).backgroundImage)).toContain(background+'.svg');
}
for(const width of [320,393])for(const language of ['tr','en'])test(`season cosmetic locked preview ${language} ${width}px`,async({page},info)=>{
  test.setTimeout(120000);await page.setViewportSize({width,height:width===320?568:852});
  const errors=[],mutations=[];page.on('pageerror',e=>errors.push(e.message));page.on('request',r=>{if(['POST','PUT'].includes(r.method())&&/\/cosmetics$/.test(r.url()))mutations.push(r.url());});
  await prepare(page);await page.evaluate(l=>GridshardI18n.apply(l),language);await navigate(page,'avatar');
  if(width===320&&language==='tr'){
    const apertures=await page.evaluate(async(names)=>{
      const result=[];
      for(const name of names){
        const image=new Image();image.src=`/assets/ui/cosmetics-season-v1/${name}.svg`;await image.decode();
        const canvas=document.createElement('canvas');canvas.width=canvas.height=128;const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0,128,128);
        result.push(ctx.getImageData(64,64,1,1).data[3]);
      }
      return result;
    },Object.values(pairs).map(row=>row[0]));expect(apertures).toEqual(Array(Object.keys(pairs).length).fill(0));
    // A wide identity bar and a narrow swatch must both be covered all the way
    // to their edges. Merely checking CSS background-size misses SVG letterboxing.
    const coverage=await page.evaluate(async(names)=>{
      const result=[];
      for(const name of names){
        const raw=await(await fetch(`/assets/ui/cosmetics-season-v1/${name}_background.svg`)).text();
        for(const [width,height] of [[393,64],[256,128]]){
          const svg=new DOMParser().parseFromString(raw,'image/svg+xml').documentElement;
          svg.setAttribute('width',width);svg.setAttribute('height',height);
          const image=new Image();image.src='data:image/svg+xml;base64,'+btoa(new XMLSerializer().serializeToString(svg));await image.decode();
          const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
          const ctx=canvas.getContext('2d');ctx.drawImage(image,0,0,width,height);
          result.push([[1,height/2],[width-2,height/2],[width/2,1],[width/2,height-2]].map(([x,y])=>ctx.getImageData(x,y,1,1).data[3]));
        }
      }
      return result;
    },Object.keys(pairs));
    expect(coverage).toEqual(Array.from({length:Object.keys(pairs).length*2},()=>[255,255,255,255]));
  }
  await page.locator('[data-cosmetic-tab="frame"]').click();
  // Locale application can replace the list while WebKit/Chromium waits for
  // scroll stability. Resolve and scroll the current node in one browser task.
  for(const [frame] of Object.values(pairs)){const b=page.locator(`[data-frame-id="${frame}"]`);await expect(b).toBeDisabled();await expect(b).toHaveAttribute('data-state','locked');await b.evaluate(n=>n.scrollIntoView({block:'nearest'}));}
  await page.locator('[data-cosmetic-tab="background"]').click();
  for(const [,background] of Object.values(pairs))await expect(page.locator(`[data-background-id="${background}"]`)).toBeDisabled();
  await page.locator('#avatar-customization-screen [data-open-cosmetic-collection]').click();
  for(const [theme,[frame,background]] of Object.entries(pairs)){
    await page.locator(`[data-collection-theme="${theme}"]`).click();await expect(page.locator('#cosmetic-collection-items li')).toHaveCount(2);
    await expect(page.locator('#cosmetic-collection-items [data-owned="false"]')).toHaveCount(2);
    await expect(page.locator('#cosmetic-collection-items')).toContainText(language==='en'?'Season and event reward':'Sezon ve etkinlik ödülü');
    await expect(page.locator('#cosmetic-collection-items')).toContainText(language==='en'?'has not opened':'henüz açılmadı');
    await expect(page.locator('#cosmetic-collection-items button')).toHaveCount(0);
    await expect(page.locator('#cosmetic-collection-team')).toBeHidden();
    await appearance(page,frame,background,'#cosmetic-collection-player','#cosmetic-collection-player .profile-avatar');
    expect(await page.locator('#cosmetic-collection-dialog').evaluate(n=>n.scrollWidth<=n.clientWidth)).toBe(true);
    await page.locator('#cosmetic-collection-dialog').screenshot({path:info.outputPath(`preview-${theme}.png`)});
  }
  await page.locator('[data-collection-theme="aurora"]').click();await expect(page.locator('#cosmetic-collection-team')).toBeVisible();await expect(page.locator('#cosmetic-collection-items li')).toHaveCount(5);
  await page.keyboard.press('Escape');await expect(page.locator('#profile-hero-avatar')).toHaveAttribute('data-frame','none');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);expect(mutations).toEqual([]);expect(errors).toEqual([]);
});
test('daily challenge and owned deck lab work at 320 and 393 pixels', async ({page}) => {
  test.skip(process.env.GRIDSHARD_E2E_DAILY_CHALLENGE !== '1', 'Owned S3 clock fixture only');
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page,60000);
  await navigate(page,'events');
  const card = page.locator('#daily-challenge-card');
  await expect(card).toBeVisible();
  for (const [width, lang] of [[320,'tr'],[393,'en']]) {
    await page.setViewportSize({width,height:852});
    await page.evaluate(language=>GridshardI18n.apply(language), lang);
    await navigate(page,'modules');
    await navigate(page,'events');
    await expect(card.locator('[data-challenge="heading"]')).toHaveText(lang==='tr'?'Günlük Devre Deneyi':'Daily Circuit Challenge');
    expect(await card.evaluate(node=>node.scrollWidth<=node.clientWidth)).toBe(true);
  }
  await card.getByRole('button',{name:'Start challenge'}).click();
  await expect(card.locator('[data-challenge="status"]')).toContainText('Choose an opening module');
  await expect(card.locator('[data-challenge="status"]')).toContainText('left');
  await expect(card.locator('[data-challenge="shield-value"]')).toHaveText('24');
  await card.getByRole('button',{name:'Laser',exact:true}).click();
  await expect(card.locator('[data-challenge="shield-value"]')).toHaveText('24 → 19');
  await expect(card.locator('[data-challenge="hp-value"]')).toHaveText('360 → 360');
  await expect(card.locator('[data-challenge="shot-detail"]')).toContainText('periodic block stopped 7 damage');
  await card.getByRole('button',{name:'Try again'}).click();
  await card.getByRole('button',{name:'Shield Breaker'}).click();
  await expect(card.locator('[data-challenge="shield-value"]')).toHaveText('24 → 0');
  await expect(card.locator('[data-challenge="hp-value"]')).toHaveText('360 → 354');
  await expect(card.locator('[data-challenge="status"]')).toContainText('HP damage dealt.');
  await expect(card.locator('[data-challenge="status"]')).toContainText('First success reward added to your wallet.');
  await expect(card.locator('[data-challenge="journal"] li')).toHaveCount(1);
  const started = page.waitForResponse(response => response.url().endsWith('/local-ai/sessions') && response.request().method()==='POST');
  await card.getByRole('button',{name:'Practice deck without rewards'}).click();
  const battle = await started;
  expect(battle.ok()).toBe(true);
  const setup = battle.request().postDataJSON();
  expect(setup.deck_lab).toBe(true);
  const {session_id: sessionId, snapshot} = await battle.json();
  const active = Object.values(snapshot.players).flatMap(player => player.modules).filter(unit => unit.status === 'active');
  expect(active.map(unit => unit.definition_id)).toEqual(['core','core']);
  const attackingCard = setup.battle_pool_ids.includes('ember_launcher') ? 'ember_launcher' : 'laser';
  await expect.poll(() => page.evaluate(async ({sessionId, playerId, definitionId}) => {
    const response = await fetch(`/local-ai/sessions/${sessionId}/commands`, {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({
        player_id:playerId, kind:'deploy_module', payload:{definition_id:definitionId},
      }),
    });
    return response.status;
  }, {sessionId, playerId:setup.player_id, definitionId:attackingCard}), {timeout:10_000}).toBe(200);
  await expect.poll(() => page.evaluate(async ({sessionId, playerId}) => {
    const response = await fetch(`/local-ai/sessions/${sessionId}/snapshot?player_id=${encodeURIComponent(playerId)}`);
    if (!response.ok) return false;
    const {snapshot} = await response.json();
    return Object.values(snapshot.players).flatMap(player => player.modules)
      .some(unit => unit.status === 'active' && unit.hp < unit.max_hp);
  }, {sessionId, playerId:setup.player_id}), {timeout:15_000}).toBe(true);
});
for(const theme of Object.keys(pairs))test(`season cosmetic owned selection and real public visit ${theme}`,async({page},info)=>{
  test.setTimeout(120000);const [frame,background]=pairs[theme];const seeded=await prepare(page,true,theme);await navigate(page,'avatar');
  await page.locator('#avatar-customization-screen [data-open-cosmetic-collection]').click();
  await page.locator(`[data-collection-theme="${theme}"]`).click();
  await expect(page.locator('#cosmetic-collection-items [data-owned="true"]')).toHaveCount(2);
  await expect(page.locator('#cosmetic-collection-items button')).toHaveCount(2);
  await page.locator('#cosmetic-collection-items button').first().click();
  await expect(page.locator('#cosmetic-collection-dialog')).not.toBeVisible();
  await expect(page.locator('body')).toHaveAttribute('data-app-screen','avatar');
  await page.locator('[data-cosmetic-tab="frame"]').click();const f=page.locator(`[data-frame-id="${frame}"]`);await expect(f).toHaveAttribute('data-state','available');await f.click();await expect(f).toHaveAttribute('data-state','selected');
  await page.locator('[data-cosmetic-tab="background"]').click();const b=page.locator(`[data-background-id="${background}"]`);await expect(b).toBeEnabled();await b.click();await expect(b).toHaveAttribute('data-state','selected');
  await navigate(page,'profile');await appearance(page,frame,background);await page.locator('#profile-summary-panel .profile-hero').screenshot({path:info.outputPath(`own-${theme}.png`)});
  for(const width of [320,393])for(const language of ['tr','en']){
    await page.setViewportSize({width,height:852});await page.evaluate(l=>GridshardI18n.apply(l),language);
    await appearance(page,frame,background);expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
    await page.locator('#profile-summary-panel .profile-identity-card').screenshot({path:info.outputPath(`own-${theme}-${language}-${width}.png`)});
  }
  await page.reload();await waitForParticipantReady(page,60000);await navigate(page,'profile');await appearance(page,frame,background);
  await navigate(page,'friends');await page.locator('#friend-search-input').fill(seeded.visitor_name);await page.locator('#friend-search-form').evaluate(form=>form.requestSubmit());
  await page.locator('#friend-search-results .public-player-link').filter({hasText:seeded.visitor_name}).click();
  await expect(page.locator('#public-profile-dialog')).toBeVisible();await appearance(page,frame,background,'#public-profile-identity','#public-profile-avatar');
  await page.locator('#public-profile-dialog').screenshot({path:info.outputPath(`visited-${theme}.png`)});
  for(const width of [320,393])for(const language of ['tr','en']){
    await page.setViewportSize({width,height:852});await page.evaluate(l=>GridshardI18n.apply(l),language);
    await appearance(page,frame,background,'#public-profile-identity','#public-profile-avatar');
    expect(await page.locator('#public-profile-dialog').evaluate(n=>n.scrollWidth<=n.clientWidth)).toBe(true);
    await page.locator('#public-profile-dialog').screenshot({path:info.outputPath(`visited-${theme}-${language}-${width}.png`)});
  }
});
