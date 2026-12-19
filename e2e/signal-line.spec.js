const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test('Sinyal Hattı plays all three zones with tap and explicit drop, then remembers both rewards', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_S10_DAY !== '21', 'Requires the staged Season 10 fourth week');
  test.setTimeout(100_000);
  const touch = info.project.name === 'android-chrome-emulated';
  await page.setViewportSize({width:touch ? 320 : 393, height:740});
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.locator('button[data-open-screen="events"]:visible').click();
  const tile = page.locator('.activity-tile.activity-signal-line');
  await expect(tile.locator('.activity-schedule-window')).toContainText('2027');
  await tile.getByRole('button').click();
  await expect(page.locator('#signal-line-deck li')).toHaveCount(6);
  await expect(page.locator('#signal-line-rewards').getByRole('img')).toHaveCount(3);
  await expect(page.locator('#signal-line-rewards')).toContainText('35 saniye içinde tamamla');
  await page.screenshot({path:info.outputPath('sinyal-hatti-etkinlik.png')});
  await page.locator('#signal-line-start').click();
  const shelf = module => page.locator('#module-shelf [data-definition-id="' + module + '"]');
  const cell = (x,y) => page.locator('#board [data-x="'+x+'"][data-y="'+y+'"]');
  await shelf('barrier').click();
  await expect(cell(1,0).locator('[data-device="barrier"]')).toBeVisible();
  const second = cell(4,1);
  await expect(second).toHaveAttribute('data-signal-state', /next|active/, {timeout:25_000});
  const card = await shelf('armor').boundingBox();
  const target = await second.boundingBox();
  const from = {x:card.x+card.width/2,y:card.y+card.height/2};
  const to = {x:target.x+target.width/2,y:target.y+target.height/2};
  if (touch) {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[from]});
    for (let step=1; step<=10; step++) {
      const point = {x:from.x+(to.x-from.x)*step/10,y:from.y+(to.y-from.y)*step/10};
      await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[point]});
    }
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  } else {
    await page.mouse.move(from.x,from.y);
    await page.mouse.down();
    await page.mouse.move(to.x,to.y,{steps:10});
    await page.mouse.up();
  }
  await expect(second.locator('[data-device="armor"]')).toBeVisible();
  await page.screenshot({path:info.outputPath('sinyal-hatti-devre.png')});
  await expect(cell(1,2)).toHaveAttribute('data-signal-state', /next|active/, {timeout:25_000});
  await shelf('shield').click();
  await expect(cell(1,2).locator('[data-device="shield"]')).toBeVisible();
  await expect(page.locator('#signal-line-result')).toContainText('3/3', {timeout:25_000});
  await expect(page.locator('#fixed-event-result').getByRole('img')).toHaveCount(3);
  await expect(page.locator('#fixed-event-result')).toContainText('65');
  await page.screenshot({path:info.outputPath('sinyal-hatti-odul.png')});
  await page.locator('#post-match-continue').click();
  await expect(page.locator('#signal-line-rewards').getByText('Ödül alındı')).toHaveCount(2);
});
