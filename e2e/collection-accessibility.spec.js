const {test,expect}=require('@playwright/test');
const {waitForParticipantReady}=require('./ui-helpers');
for(const width of [320,393])for(const language of ['tr','en'])test(`collection keyboard, touch and reduced motion ${language} ${width}`,async({page},info)=>{
  test.setTimeout(120000);await page.setViewportSize({width,height:width===320?568:852});
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.addInitScript(()=>localStorage.setItem('gridshard.tutorial.v1','complete'));
  const writes=[];page.on('request',r=>{if(r.method()==='PUT'&&/\/cosmetics$/.test(r.url()))writes.push(r.url());});
  await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
  await page.evaluate(l=>GridshardI18n.apply(l),language);
  await page.evaluate(()=>document.querySelector('[data-open-screen="avatar"]').click());
  const opener=page.locator('#avatar-customization-screen [data-open-cosmetic-collection]');
  await opener.focus();await opener.press('Enter');
  const dialog=page.locator('#cosmetic-collection-dialog');await expect(dialog).toBeVisible();
  await expect(page.locator('#cosmetic-collection-close')).toBeFocused();
  await expect(dialog).toContainText(language==='en'?'Preview does not grant ownership':'Önizleme sahiplik vermez');
  // Presentation-only stress with a valid-length long name; no profile grant.
  await page.locator('#cosmetic-collection-player strong').evaluate(n=>n.textContent='KaranlıkKöprüUstası');
  const geometry=await dialog.evaluate(d=>({fits:d.scrollWidth<=d.clientWidth,
    targets:[...d.querySelectorAll('button')].filter(n=>n.getClientRects().length).map(n=>{
      const r=n.getBoundingClientRect();return {w:r.width,h:r.height};}),
    motion:[...d.querySelectorAll('*')].every(n=>getComputedStyle(n).animationDuration.split(',').every(v=>parseFloat(v)===0))}));
  expect(geometry.fits).toBe(true);expect(geometry.targets.every(r=>r.w>=44&&r.h>=44)).toBe(true);
  expect(geometry.motion).toBe(true);
  for(let i=0;i<12;i++){
    await page.keyboard.press('Tab');
    expect(await dialog.evaluate(d=>d.contains(document.activeElement))).toBe(true);
  }
  await page.locator('#cosmetic-collection-close').focus();
  for(let i=0;i<12;i++){
    await page.keyboard.press('Shift+Tab');
    expect(await dialog.evaluate(d=>d.contains(document.activeElement))).toBe(true);
  }
  for(let i=0;i<12;i++){
    await page.keyboard.press('Shift+Tab');
    expect(await dialog.evaluate(d=>d.contains(document.activeElement))).toBe(true);
  }
  await dialog.screenshot({path:info.outputPath(`keyboard-${language}-${width}.png`)});
  await page.keyboard.press('Escape');await expect(dialog).toBeHidden();await expect(opener).toBeFocused();
  expect(writes).toEqual([]);
  await page.evaluate(()=>document.querySelector('[data-open-screen="daily-missions"]').click());
  const guide=page.locator('#reward-source-guide');await expect(guide).toBeVisible();
  await guide.locator('summary').click();await expect(guide).toHaveAttribute('open','');
  await expect(guide).toContainText(language==='en'?'between seasons':'sezon arasında');
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
});
