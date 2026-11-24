const {test,expect}=require('@playwright/test');
const {waitForParticipantReady}=require('./ui-helpers');
const densityAudit=require('./recoil-density-audit');
const fs=require('node:fs');
const {sampleMotion}=require('../tools/check_recoil_motion_on_phone.cjs');

test.beforeEach(async({page})=>{
  test.skip(process.env.GRIDSHARD_E2E_RECOIL_CANNON!=='1','Owned future-card fixture only');
  await page.addInitScript(()=>localStorage.setItem('gridshard.tutorial.v1','complete'));
  // The disposable server admits the future card; its matching compiled
  // browser roster is patched in memory, never in repository/package files.
  await page.route('**/src/canon-data.js',async route=>{
    const [original,card]=await Promise.all([
      route.fetch(),page.request.get('/__e2e/recoil/catalog',{headers:{'x-gridshard-e2e':'recoil-local-only'}}),
    ]);
    if(!card.ok())throw Error('Candidate fixture unavailable');
    await route.fulfill({response:original,body:(await original.text())+
      '\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,'+JSON.stringify(await card.json())+']);\n'});
  });
});

async function scenario(page,kind){
  return page.evaluate(async kind=>{
    const response=await fetch(`/__e2e/recoil/${GridshardAuth.session.playerId}/scenario`,{method:'POST',headers:{'x-gridshard-e2e':'recoil-local-only','Content-Type':'application/json'},body:JSON.stringify({kind})});
    if(!response.ok)throw Error('Scenario '+response.status);return response.json();
  },kind);
}
async function start(page,graphics=null){
  await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
  await page.evaluate(async()=>{
    const r=await fetch(`/__e2e/recoil/${GridshardAuth.session.playerId}/prepare`,{method:'POST',headers:{'x-gridshard-e2e':'recoil-local-only'}});
    if(!r.ok)throw Error('Prepare '+r.status);
  });
  await page.reload();await waitForParticipantReady(page,60000);
  if(graphics)await page.evaluate(value=>{
    const control=document.getElementById('settings-graphics');control.value=value;
    control.dispatchEvent(new Event('change',{bubbles:true}));
  },graphics);
  await page.evaluate(()=>{
    window.recoilAudit={sounds:[],wear:[],projectiles:[]};
    const play=GridshardAudioDirector.prototype.triggerCue;
    GridshardAudioDirector.prototype.triggerCue=function(name,...args){
      const result=play.call(this,name,...args);
      if(['module_recoil_cannon','recoil_cannon_hit'].includes(name)){
        const row={name,played:result.played,playback:null};recoilAudit.sounds.push(row);
        result.playback?.then(ok=>row.playback=ok);
      }return result;
    };
    new MutationObserver(records=>{
      for(const record of records)for(const node of record.addedNodes)if(node.nodeType===1){
        if(node.matches('.battle-floating-feedback.recoil'))recoilAudit.wear.push(node.textContent);
        if(node.matches('.module-vfx-projectile-track[data-weapon="recoil_cannon"]'))recoilAudit.projectiles.push({x:node.style.left,y:node.style.top});
      }
    }).observe(document.body,{childList:true,subtree:true});
  });
  await page.locator('#home-battle-button').click();
  await expect(page.locator('body')).toHaveAttribute('data-online-status','battle',{timeout:40000});
  await expect(page.locator('#module-shelf')).toHaveAttribute('data-placement-ready','true',{timeout:30000});
  await expect.poll(()=>page.evaluate(()=>__GRIDSHARD_TEST_API.getBattleState().elapsed_ms)).toBeGreaterThan(0);
  await expect(page.locator('#battle-start-countdown')).toBeHidden();
  await scenario(page,'normal');
  await expect.poll(()=>page.evaluate(()=>__GRIDSHARD_TEST_API.deployModule('recoil_cannon')),{timeout:14000}).toBe(true);
  await expect(page.locator('#board [data-device="recoil_cannon"]')).toBeVisible({timeout:14000});
}

test('real battle uses painted heading, own wear, projectile and decoded shot/hit audio',async({page},info)=>{
  test.setTimeout(120000);
  await page.setViewportSize({width:393,height:852});
  const errors=[];page.on('pageerror',error=>errors.push(error.message));
  await start(page);
  const rig=page.locator('#board [data-device="recoil_cannon"]');
  await expect(rig).toHaveAttribute('data-heading',/^(e|ne|n|nw|w|sw|s|se)$/);
  await expect(rig.locator('.module-layer-head')).toHaveAttribute('src',/module-candidates-v1\/recoil_cannon-\w+\.webp$/);
  await expect(rig.locator('.module-recoil-pedestal')).toHaveCount(1);
  await expect.poll(()=>page.evaluate(()=>recoilAudit.wear.length),{timeout:16000}).toBeGreaterThan(0);
  await expect.poll(()=>page.evaluate(()=>recoilAudit.projectiles.length),{timeout:16000}).toBeGreaterThan(0);
  await expect.poll(()=>page.evaluate(()=>recoilAudit.sounds.some(s=>s.name==='module_recoil_cannon'&&s.playback===true)),{timeout:16000}).toBe(true);
  await expect.poll(()=>page.evaluate(()=>recoilAudit.sounds.some(s=>s.name==='recoil_cannon_hit'&&s.playback===true)),{timeout:16000}).toBe(true);
  expect(await page.evaluate(()=>recoilAudit.wear.every(t=>/−16 CAN/.test(t)))).toBe(true);
  expect(errors).toEqual([]);
  await page.screenshot({path:`qa_reports/card01-real-battle-${info.project.name}.png`,fullPage:true});
});

test('EMP silences real shots and own wear; reduced motion keeps the pedestal still',async({page})=>{
  test.setTimeout(120000);
  await page.setViewportSize({width:320,height:852});
  await page.emulateMedia({reducedMotion:'reduce'});
  await start(page);
  await scenario(page,'emp');
  const rig=page.locator('#board [data-device="recoil_cannon"]');
  await expect(rig).toHaveAttribute('data-disabled','true',{timeout:6000});
  const before=await page.evaluate(()=>({wear:recoilAudit.wear.length,shots:recoilAudit.sounds.filter(s=>s.name==='module_recoil_cannon').length}));
  await page.waitForTimeout(1200);
  const after=await page.evaluate(()=>({wear:recoilAudit.wear.length,shots:recoilAudit.sounds.filter(s=>s.name==='module_recoil_cannon').length}));
  expect(after).toEqual(before);
  expect(await rig.locator('.module-recoil-pedestal').evaluate(n=>getComputedStyle(n).translate)).toBe('none');
  expect(await rig.locator('.module-layer-head').evaluate(n=>getComputedStyle(n).animationName)).toBe('none');
});

test('phase preserves own wear in English without playing a damaging impact',async({page})=>{
  test.setTimeout(120000);
  await page.setViewportSize({width:393,height:852});
  await start(page);
  await page.evaluate(()=>GridshardI18n.apply('en'));
  await scenario(page,'phase');
  await page.waitForTimeout(800); // Drain the previous real normal-shot arrival.
  await page.evaluate(()=>{recoilAudit.wear=[];recoilAudit.sounds=[];});
  await expect.poll(()=>page.evaluate(()=>recoilAudit.wear.length),{timeout:10000}).toBeGreaterThan(0);
  await expect.poll(()=>page.evaluate(()=>recoilAudit.sounds.some(s=>s.name==='module_recoil_cannon')),{timeout:6000}).toBe(true);
  await page.waitForTimeout(500);
  expect(await page.evaluate(()=>recoilAudit.wear.every(t=>/−16 HP/.test(t)))).toBe(true);
  expect(await page.evaluate(()=>recoilAudit.sounds.filter(s=>s.name==='recoil_cannon_hit'))).toEqual([]);
});

test('thirty real units keep candidate effects, audio and cleanup bounded',async({page},info)=>{
  test.setTimeout(120000);
  await page.setViewportSize({width:393,height:852});
  const errors=[];page.on('pageerror',e=>errors.push(e.message));
  await start(page);
  await densityAudit.install(page);
  await scenario(page,'dense');
  await expect(page.locator('#board .module-card,#enemy-board .module-card')).toHaveCount(30);
  await expect(page.locator('.vertical-circuit-arena [data-device="recoil_cannon"]')).toHaveCount(12);
  await page.waitForTimeout(12000);
  const busy=await densityAudit.evidence(page);
  expect(busy.geometry.cards).toBe(30);expect(busy.geometry.recoil).toBe(12);
  expect(busy.geometry.healthBars).toBe(30);expect(busy.geometry.bodyFits).toBe(true);
  expect(busy.geometry.imagesLoaded).toBe(true);expect(busy.geometry.canvases).toBeLessThanOrEqual(1);
  expect(busy.peaks.effects||0).toBeLessThanOrEqual(24);
  expect(busy.peaks.actions||0).toBeLessThanOrEqual(30);
  expect(busy.peaks.routineStartsInWindow).toBeLessThanOrEqual(3);
  expect(busy.candidateSoundAttempts).toBeGreaterThan(0);
  expect(busy.rigReads).toBe(0);
  for(const [key,cap] of Object.entries({parts:520,rings:64,beams:48,shots:96,arcs:64,timers:1024})){
    expect(busy.peaks[key]||0).toBeLessThanOrEqual(cap);
  }
  await page.screenshot({path:`qa_reports/card01-dense-${info.project.name}.png`,animations:'disabled'});
  await scenario(page,'dense-clear');
  await expect(page.locator('#board .module-card,#enemy-board .module-card')).toHaveCount(2);
  await page.waitForTimeout(2500);
  const cleared=await densityAudit.evidence(page);
  fs.writeFileSync(`qa_reports/card01-dense-${info.project.name}.json`,JSON.stringify({busy,cleared},null,2)+'\n');
  expect(cleared.current.effects).toBe(0);expect(cleared.current.strikes).toBe(0);expect(cleared.current.actions).toBe(0);
  // Two living cores still emit up to 3 dots/220ms, each lasting <=1000ms.
  expect(cleared.current.coreIdleOnly).toBe(true);
  expect(cleared.current.canvasQueues.parts||0).toBeLessThanOrEqual(30);
  expect(Object.entries(cleared.current.canvasQueues).filter(([k])=>k!=='parts').every(([,n])=>n===0)).toBe(true);
  await page.evaluate(()=>recoilDensity.active=false);
  expect(errors).toEqual([]);
});

test('normal enemy fire destroys the worn cannon; no extra shot follows destruction',async({page})=>{
  test.setTimeout(120000);
  await start(page);
  await scenario(page,'counter-laser');
  await expect(page.locator('#board [data-device="recoil_cannon"]')).toHaveCount(0,{timeout:8000});
  await page.waitForTimeout(800);
  const shots=await page.evaluate(()=>recoilAudit.sounds.filter(s=>s.name==='module_recoil_cannon').length);
  await page.waitForTimeout(1500);
  expect(await page.evaluate(()=>recoilAudit.sounds.filter(s=>s.name==='module_recoil_cannon').length)).toBe(shots);
});

test('target changes select painted headings and each shot moves only the upper sled',async({page},info)=>{
  test.setTimeout(120000);
  await page.emulateMedia({reducedMotion:'no-preference'});
  await start(page,'yuksek');
  await scenario(page,'aim-left');
  const motion=await sampleMotion(page);
  await info.attach('recoil-motion-sample',{body:JSON.stringify(motion),contentType:'application/json'});
  expect(motion.quality).toBe('yuksek');expect(motion.reduced).toBe(false);
  expect(motion.samples.some(s=>s.phase==='work')).toBe(true);
  expect(motion.samples.some(s=>!['none','0px','0px 0px','0% 0%'].includes(s.translate))).toBe(true);
  expect(motion.samples.every(s=>['none','0px','0px 0px','0% 0%'].includes(s.pedestal))).toBe(true);
  const rig=page.locator('#board [data-device="recoil_cannon"]');
  const headingEvidence=()=>page.evaluate(()=>{
    const math=GridshardLaserAim;
    const source=document.querySelector('#board [data-device="recoil_cannon"]');
    const target=document.querySelector('#enemy-board [data-device="repair"]');
    const plane=rig=>math.plane([...rig.querySelectorAll(':scope > .laser-plane-point')].map(n=>{
      const r=n.getBoundingClientRect();return{x:r.left+r.width/2,y:r.top+r.height/2};
    }));
    const aimed=math.aim(plane(source),math.project(plane(target),math.PIVOT));
    const delta=yaw=>Math.abs(Math.atan2(Math.sin(aimed.angle-yaw),Math.cos(aimed.angle-yaw)));
    const headings=Object.keys(GridshardModuleLayerData.recoil_cannon.heads);
    return {angle:aimed.angle,heading:source.dataset.heading,
      error:delta(GridshardModuleDeviceArt.groundYaw[source.dataset.heading]),
      nearest:Math.min(...headings.map(h=>delta(GridshardModuleDeviceArt.groundYaw[h]))),
      src:source.querySelector('.module-layer-head').getAttribute('src')};
  });
  const left=await headingEvidence();
  await scenario(page,'aim-right');
  await page.waitForTimeout(3500); // One authoritative firing cycle at the new target.
  const right=await headingEvidence();
  // Narrow portrait views can legitimately put both targets in the same
  // 45-degree sector. Verify the real projected aim instead of forcing a turn.
  expect(Math.abs(left.angle-right.angle)).toBeGreaterThan(.01);
  for(const h of [left,right]){
    expect(h.error).toBeLessThanOrEqual(h.nearest+4*Math.PI/180+.01);
    expect(h.src).toMatch(new RegExp('recoil_cannon-'+h.heading+'\\.webp$'));
  }
  motion.targetHeadings={left,right};
  // The idle-watch rule is server-side; one project covers this long wait.
  if(info.project.name==='desktop-chromium')await expect.poll(()=>page.evaluate(()=>__GRIDSHARD_TEST_API.getBattleState().elapsed_ms),{timeout:60000}).toBeGreaterThan(46000);
  expect(await page.evaluate(()=>__GRIDSHARD_TEST_API.getOnlineBattleState().phase)).not.toBe('finished');
  expect(await page.evaluate(()=>__GRIDSHARD_TEST_API.getOnlineBattleState().connected)).toBe(true);
  fs.writeFileSync(`qa_reports/card01-motion-${info.project.name}.json`,JSON.stringify(motion,null,2)+'\n');
});
