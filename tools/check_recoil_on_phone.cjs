// Physical Chrome QA, not an installed/release APK acceptance.
// Only this owned loopback tab is inspected; other browser tabs are untouched.
const {chromium,expect}=require('@playwright/test');
const {execFileSync}=require('node:child_process');
const fs=require('node:fs'),path=require('node:path');
const {waitForParticipantReady}=require('../e2e/ui-helpers');
const audit=require('../e2e/recoil-density-audit');
const {sampleMotion}=require('./check_recoil_motion_on_phone.cjs');
const sdk=process.env.ANDROID_SDK_ROOT||process.env.ANDROID_HOME||path.join(process.env.LOCALAPPDATA||path.join(require('node:os').homedir(),'AppData/Local'),'Android/Sdk');
const adb=process.env.GRIDSHARD_QA_ADB||path.join(sdk,'platform-tools/adb.exe');
const base='http://127.0.0.1:8893',url=base+'/__e2e/recoil/phone?e2e=1';
const out=path.resolve(__dirname,'../qa_reports');
const command=(...args)=>execFileSync(adb,args,{encoding:'utf8',windowsHide:true});
async function scenario(page,kind){
  return page.evaluate(async kind=>{
    const r=await fetch(`/__e2e/recoil/${GridshardAuth.session.playerId}/scenario`,{
      method:'POST',headers:{'x-gridshard-e2e':'recoil-local-only','Content-Type':'application/json'},body:JSON.stringify({kind})});
    if(!r.ok)throw Error('QA scenario '+r.status);return r.json();
  },kind);
}
async function main(){
  command('reverse','tcp:8893','tcp:8893');
  const mapping=command('forward','--list').split(/\r?\n/).find(line=>line.includes(' tcp:9235 '));
  if(mapping&&!mapping.endsWith('localabstract:chrome_devtools_remote'))throw Error('QA CDP port is already in use');
  command('forward','tcp:9235','localabstract:chrome_devtools_remote');
  command('shell','am','start','-a','android.intent.action.VIEW','-d',url,'-p','com.android.chrome');
  const browser=await chromium.connectOverCDP('http://127.0.0.1:9235',{timeout:20000});
  try{
    let page;
    for(let i=0;i<30&&!page;i++){
      page=browser.contexts().flatMap(c=>c.pages()).filter(p=>p.url()===url).at(-1);
      if(!page)await new Promise(r=>setTimeout(r,200));
    }
    if(!page)throw Error('Owned QA tab was not found');
    for(const old of browser.contexts().flatMap(c=>c.pages()).filter(p=>p!==page&&p.url()===url))await old.close();
    await page.bringToFront();
    const errors=[];page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(20000);
    await page.addInitScript(()=>localStorage.setItem('gridshard.tutorial.v1','complete'));
    // This origin is exclusively the disposable QA server, never the game site.
    await page.evaluate(()=>localStorage.clear());
    await page.reload();await waitForParticipantReady(page,60000);
    // Explicit QA preference, only on the disposable local profile.
    await page.evaluate(()=>{
      const graphics=document.getElementById('settings-graphics');graphics.value='yuksek';
      graphics.dispatchEvent(new Event('change',{bubbles:true}));
    });
    await page.evaluate(async()=>{
      const r=await fetch(`/__e2e/recoil/${GridshardAuth.session.playerId}/prepare`,{method:'POST',headers:{'x-gridshard-e2e':'recoil-local-only'}});
      if(!r.ok)throw Error('QA prepare '+r.status);
    });
    await page.reload();await waitForParticipantReady(page,60000);
    await page.locator('#home-battle-button').click();
    await expect(page.locator('body')).toHaveAttribute('data-online-status','battle',{timeout:40000});
    await expect(page.locator('#battle-start-countdown')).toBeHidden({timeout:15000});
    await expect.poll(()=>page.evaluate(()=>__GRIDSHARD_TEST_API.getBattleState().elapsed_ms)).toBeGreaterThan(0);
    await audit.install(page);
    if(!process.argv.includes('--demo-only')){
    await scenario(page,'dense');
    await expect(page.locator('#board .module-card,#enemy-board .module-card')).toHaveCount(30);
    await page.waitForTimeout(12000);
    const busy=await audit.evidence(page);
    expect(busy.geometry.recoil).toBe(12);expect(busy.geometry.healthBars).toBe(30);
    expect(busy.peaks.routineStartsInWindow).toBeLessThanOrEqual(3);
    expect(busy.peaks.effects||0).toBeLessThanOrEqual(24);expect(busy.rigReads).toBe(0);
    expect(busy.candidateSoundAttempts).toBeGreaterThan(0);
    await page.screenshot({path:path.join(out,'card01-dense-physical-chrome.png'),animations:'disabled'});
    await scenario(page,'dense-clear');
    await expect(page.locator('#board .module-card,#enemy-board .module-card')).toHaveCount(2);
    await page.waitForTimeout(2500);
    const cleared=await audit.evidence(page);
    expect(cleared.current.effects).toBe(0);expect(cleared.current.actions).toBe(0);
    expect(cleared.current.coreIdleOnly).toBe(true);
    expect(cleared.current.canvasQueues.parts||0).toBeLessThanOrEqual(30);
    expect(Object.entries(cleared.current.canvasQueues).filter(([k])=>k!=='parts').every(([,n])=>n===0)).toBe(true);
    expect(errors).toEqual([]);
    const device=command('shell','getprop','ro.product.model').trim();
    fs.writeFileSync(path.join(out,'card01-dense-physical-chrome.json'),JSON.stringify({
      scope:'Physical Android Chrome / local development source, not packaged WebView or human hearing acceptance',
      device,busy,cleared,errors},null,2)+'\n');
    }
    // Leave a controlled solo target and explicit local-only human controls.
    await page.evaluate(async()=>{
      recoilDensity.active=false;
      const post=async kind=>{
        const r=await fetch(`/__e2e/recoil/${GridshardAuth.session.playerId}/scenario`,{
          method:'POST',headers:{'x-gridshard-e2e':'recoil-local-only','Content-Type':'application/json'},body:JSON.stringify({kind})});
        if(!r.ok)throw Error('Test '+r.status);
      };
      const solo=async()=>{
        await post('dense-clear');await new Promise(r=>setTimeout(r,700));await post('normal');
        for(let i=0;i<30;i++){
          if(__GRIDSHARD_TEST_API.deployModule('recoil_cannon')){await new Promise(r=>setTimeout(r,700));return;}
          await new Promise(r=>setTimeout(r,250));
        }
        throw Error('Test silahı kurulamadı');
      };
      await solo();
      const panel=document.createElement('details');panel.id='card01-phone-controls';
      panel.style.cssText='position:fixed;top:4px;left:4px;z-index:2147483000;max-width:230px;padding:8px;border:1px solid #6dc8d1;border-radius:10px;background:#102b43;color:#f3fbff;font:12px sans-serif;';
      const title=document.createElement('summary');title.textContent='CARD-01 · Yerel Test';panel.append(title);
      const status=document.createElement('p');status.textContent='Tek hedef hazır; gerçek hesap kullanılmaz.';panel.append(status);
      for(const [label,kind] of [['Tek hedef','normal'],['Yoğun savaş (30)','dense'],['Hedef solda','aim-left'],['Hedef sağda','aim-right'],['EMP','emp'],['Faz','phase'],['Aşınmış gövde','low-hp'],['Karşı ateş','counter-laser']]){
        const button=document.createElement('button');button.textContent=label;
        button.style.cssText='margin:3px;padding:8px;border:1px solid #6195b7;border-radius:6px;background:#245778;color:white;';
        button.onclick=async()=>{button.disabled=true;try{
          if(kind!=='dense'&&(!['aim-left','aim-right'].includes(kind)||!document.querySelector('#board [data-device="recoil_cannon"]')))await solo();
          if(kind!=='normal')await post(kind);
          status.textContent=label+' hazır';panel.open=false;
        }catch(e){status.textContent=e.message;}finally{button.disabled=false;}};
        panel.append(button);
      }
      document.body.append(panel);
    });
    const motion=await sampleMotion(page);
    fs.writeFileSync(path.join(out,'card01-phone-motion.json'),JSON.stringify(motion,null,2)+'\n');
    expect(motion.samples.some(s=>s.phase==='work')).toBe(true);
    expect(motion.samples.some(s=>!['none','0px','0px 0px','0% 0%'].includes(s.translate))).toBe(true);
    console.log(JSON.stringify({phases:[...new Set(motion.samples.map(s=>s.phase))],headings:[...new Set(motion.samples.map(s=>s.heading))],
      movingFrames:motion.samples.filter(s=>!['none','0px','0px 0px','0% 0%'].includes(s.translate)).length}));
    console.log(process.argv.includes('--demo-only')?'Live solo replay ready for human hearing/counterplay.':
      'Physical Chrome density and cleanup PASS; local solo scene ready for human hearing/counterplay.');
    if(process.argv.includes('--keep-open'))await new Promise(resolve=>{
      process.once('SIGINT',resolve);process.once('SIGTERM',resolve);
    });
  }finally{
    // Disconnect automation; retain only the owned test tab for the player.
    await browser.close();
  }
}
main().catch(error=>{console.error(error.message);process.exitCode=1;});
