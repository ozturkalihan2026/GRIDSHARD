const {test,expect}=require('@playwright/test');
const {waitForParticipantReady}=require('./ui-helpers');
test.beforeEach(async({page})=>{
  await page.addInitScript(()=>localStorage.setItem('gridshard.tutorial.v1','complete'));
  await page.goto('/?e2e=1',{waitUntil:'domcontentloaded'});await waitForParticipantReady(page);
});

test('resource plus is a crisp upright gold shape and keeps its shop navigation',async({page},info)=>{
  const plus=page.locator('#app-resource-bar .app-resource-plus');await expect(plus).toHaveCount(2);
  for(const node of await plus.all()){
    await expect(node.locator('svg')).toBeVisible();
    await expect(node.locator('svg')).toHaveCSS('width','20px');
    await expect(node.locator('svg')).toHaveCSS('height','23px');
    await expect(node).toHaveCSS('text-shadow','none');await expect(node).toHaveCSS('filter','none');
    await expect(node.locator('svg')).toHaveCSS('transform','none');
    await expect(node.locator('.resource-plus-face')).toHaveCSS('fill','rgb(255, 204, 69)');
    expect(await node.textContent()).toBe('');
  }
  await page.screenshot({path:info.outputPath('resource-plus.png')});
  await plus.first().locator('..').click();await expect(page.locator('body')).toHaveAttribute('data-app-screen','shop');
});

test('matchmaking opens the battlefield without the stray energy-transfer sound',async({page})=>{
  test.setTimeout(90_000);
  await page.evaluate(()=>{
    window.entrySoundAudit=[];
    const original=GridshardAudioDirector.prototype.triggerCue;
    GridshardAudioDirector.prototype.triggerCue=function(name,...args){
      window.entrySoundAudit.push(name);
      return original.call(this,name,...args);
    };
  });
  await page.locator('#home-battle-button').click();
  await expect(page.locator('body')).toHaveAttribute('data-online-status','battle',{timeout:40_000});
  await expect(page.locator('#board [data-module-id="core-1"]')).toBeVisible();
  expect(await page.evaluate(()=>window.entrySoundAudit.filter(name=>name==='energy_transfer'))).toEqual([]);
});

test('the battle board keeps up when animation frames pause and fresh effects return', async ({page}) => {
  test.setTimeout(120_000);
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.locator('#home-battle-button').click();
  await expect(page.locator('#module-shelf')).toHaveAttribute('data-placement-ready', 'true', {timeout:40000});
  await expect.poll(() => page.evaluate(() => __GRIDSHARD_TEST_API.getOnlineBattleState().elapsedMs)).toBeGreaterThan(0);

  const clockMs = async () => {
    const [minutes, seconds] = (await page.locator('#battle-time').textContent()).split(':').map(Number);
    return minutes * 60_000 + seconds * 1000;
  };
  const initialTime = await clockMs();
  await page.evaluate(() => {
    const request = window.requestAnimationFrame.bind(window);
    const cancel = window.cancelAnimationFrame.bind(window);
    // Hold app frame callbacks only. The WebSocket and browser timers are live.
    const pending = new Map();
    let nextId = 0;
    window.requestAnimationFrame = callback => {
      pending.set(--nextId, callback);
      return nextId;
    };
    window.cancelAnimationFrame = id => id < 0 ? pending.delete(id) : cancel(id);
    window.resumeBattleFrames = () => {
      const resumed = new Map();
      window.requestAnimationFrame = request;
      window.cancelAnimationFrame = id => cancel(resumed.get(id) ?? id);
      for (const [id, callback] of pending) resumed.set(id, request(now => {
        resumed.delete(id);
        callback(now);
      }));
      pending.clear();
    };
    const receive = GridshardModuleVfx.prototype.receive;
    window.battleFxDuringRecovery = [];
    GridshardModuleVfx.prototype.receive = function (events, snapshot) {
      window.battleFxDuringRecovery.push(...events.filter(event => event.type === 'attack_performed'));
      return receive.call(this, events, snapshot);
    };
    const tick = GridshardModuleMotion.prototype.tick;
    window.battleMotionTicks = 0;
    GridshardModuleMotion.prototype.tick = function (now) {
      window.battleMotionTicks += 1;
      return tick.call(this, now);
    };
  });
  const before = await page.evaluate(() => __GRIDSHARD_TEST_API.getOnlineBattleState().elapsedMs);
  await expect.poll(clockMs, {timeout:12000}).toBeGreaterThan(initialTime + 1800);
  await expect.poll(() => page.evaluate(() => __GRIDSHARD_TEST_API.getOnlineBattleState().elapsedMs), {timeout:8000})
    .toBeGreaterThan(before + 1800);
  expect(await page.evaluate(() => battleFxDuringRecovery.length)).toBe(0);
  expect(await page.evaluate(() => battleMotionTicks)).toBeGreaterThanOrEqual(3);

  const resumedAt = await page.evaluate(() => {
    const elapsed = __GRIDSHARD_TEST_API.getOnlineBattleState().elapsedMs;
    resumeBattleFrames();
    __GRIDSHARD_TEST_API.deployModule('laser');
    return elapsed;
  });
  await expect.poll(() => page.evaluate(elapsed =>
    battleFxDuringRecovery.some(event => event.at_ms >= elapsed), resumedAt), {timeout:15000}).toBe(true);
  expect(errors).toEqual([]);
});

test('dead core becomes an opaque wreck without live crystal light and rebirth restores the living sprite',async({page})=>{
  test.setTimeout(90_000);
  await page.locator('#home-battle-button').click();
  await expect(page.locator('body')).toHaveAttribute('data-online-status','battle',{timeout:40_000});
  await expect(page.locator('#battle-start-countdown')).toBeHidden({timeout:6000});
  const card=page.locator('#board [data-module-id="core-1"]');await expect(card).toBeVisible();
  const living=await card.locator('.module-layer-art').getAttribute('src');
  await page.evaluate(async src=>{const img=new Image();img.src=src.replace('cores-physical-v1','cores-wrecked-v1');await img.decode();},living);
  // Read one coherent view update, before the next authoritative LIVE server
  // snapshot restores this visual-only preview to its real, healthy state.
  const preview=(hp,quality='yuksek')=>page.evaluate(({hp,quality})=>{
    const updated=window.__GRIDSHARD_TEST_API.previewCoreState({hp});
    // Auto quality may fall to low on shared CI/mobile runners. Assert each
    // CSS quality contract explicitly in the same coherent preview snapshot.
    document.body.dataset.graphics=quality;
    const card=document.querySelector('#board [data-module-id="core-1"]'),img=card.querySelector('.module-layer-art');
    return {updated,wreck:card.dataset.coreWreck||null,opacity:getComputedStyle(card).opacity,filter:getComputedStyle(card).filter,
      src:img.getAttribute('src'),pulse:card.querySelectorAll('.module-core-pulse').length,
      animation:getComputedStyle(img).animationName,imageOpacity:getComputedStyle(img).opacity};
  },{hp,quality});
  const dead=await preview(0);
  expect(dead.updated).toBe(true);expect(dead.wreck).toBe('true');expect(dead.opacity).toBe('1');expect(dead.filter).toBe('none');
  expect(dead.src).toContain('cores-wrecked-v1');expect(dead.pulse).toBe(0);expect(dead.animation).toBe('gs-core-wreck-reveal');
  await expect(page.locator('#battle-ended-banner')).toHaveCount(0);
  const revived=await preview(300);
  expect(revived.wreck).toBe(null);expect(revived.src).toBe(living);expect(revived.pulse).toBe(1);
  const low=await preview(0,'dusuk');
  expect(low.wreck).toBe('true');expect(low.animation).toBe('none');expect(low.imageOpacity).toBe('1');
  await preview(300);
  await page.emulateMedia({reducedMotion:'reduce'});
  const reduced=await preview(0);expect(reduced.animation).toBe('none');expect(reduced.imageOpacity).toBe('1');
  await preview(300);
});

test('a server-destroyed player core remains on the board through the result screens',async({page},info)=>{
  test.setTimeout(150000);
  await page.locator('#home-battle-button').click();
  await expect(page.locator('body')).toHaveAttribute('data-online-status','battle',{timeout:40000});
  await expect(page.locator('#module-shelf')).toHaveAttribute('data-placement-ready','true',{timeout:30000});
  await expect(page.locator('#battle-start-countdown')).toBeHidden();
  const playerId=await page.evaluate(()=>GridshardAuth.session.playerId);
  const response=await page.request.post(`/__e2e/battle/${encodeURIComponent(playerId)}/defeat-core`,{
    headers:{'x-gridshard-e2e':'terminal-battle-local-only'},
  });
  await expect(response).toBeOK();
  const {core_id}=await response.json();
  const wreck=page.locator('#board [data-core-wreck="true"]');
  await expect(wreck).toHaveCount(1,{timeout:15000});
  await expect(wreck).toHaveAttribute('data-module-id',core_id);
  await expect(page.locator('.post-match-panel')).toBeVisible({timeout:15000});
  await expect(wreck.locator('.module-layer-art')).toHaveAttribute('src',/cores-wrecked-v1/);
  await expect(wreck.locator('.module-core-pulse')).toHaveCount(0);
  expect(await wreck.evaluate(el=>({x:el.closest('.board-cell').dataset.x,y:el.closest('.board-cell').dataset.y}))).toEqual({x:'2',y:'1'});
  await page.locator('#post-match-continue').click();
  await expect(page.locator('#post-match-reward-stage')).toBeVisible();
  await expect(wreck).toHaveCount(1);
  await expect(page.locator('.post-match-reward-header')).toBeVisible();
  const spacing=await page.evaluate(()=>{
    const outcome=document.getElementById('post-match-reward-outcome').getBoundingClientRect();
    const heading=document.getElementById('post-match-reward-heading').getBoundingClientRect();
    const rewards=document.getElementById('post-match-reward-list').getBoundingClientRect();
    return {titles:heading.top-outcome.bottom,rewards:rewards.top-heading.bottom};
  });
  expect(spacing.titles).toBeCloseTo(4,0);expect(spacing.rewards).toBeCloseTo(12,0);
  await page.screenshot({path:info.outputPath('defeat-wreck-and-compact-rewards.png')});
});
