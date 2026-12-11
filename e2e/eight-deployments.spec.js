const {test: base, chromium, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

const nativeEndpoint = process.env.GRIDSHARD_EIGHT_DEPLOYMENTS_NATIVE_CDP;
const test = base.extend({
  battlePage: async ({page}, use) => {
    if (!nativeEndpoint) return use(page);
    const browser = await chromium.connectOverCDP(nativeEndpoint, {noDefaults:true});
    try {
      const findWebview = () => browser.contexts().flatMap(context => context.pages())
        .find(tab => /^https?:\/\/localhost(?:[/:?#]|$)/.test(tab.url()));
      await expect.poll(() => Boolean(findWebview()), {message:'Opened test APK WebView', timeout:30_000}).toBe(true);
      const webview = findWebview();
      expect(await webview.evaluate(() => window.Capacitor?.getPlatform())).toBe('android');
      await expect(webview.locator('#boot-version')).toHaveAttribute('data-version', '2.11.0');
      await use(webview);
    } finally {
      await browser.close();
    }
  },
});

test('Sekiz Hamle shows its limits and delivers both reward thresholds', async ({battlePage: page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_EIGHT_DEPLOYMENTS !== '1', 'Uses the isolated Season 8 opening');
  test.setTimeout(150_000);
  if (nativeEndpoint) {
    await page.evaluate(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  } else {
    await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
    await page.setViewportSize({width:320, height:700});
    await page.goto('/?e2e=1');
  }
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  const tile = page.locator('.activity-tile.activity-eight-deployments');
  await expect(tile).toBeVisible();
  await expect(tile.locator('.activity-schedule-window')).toContainText('2027');
  await tile.getByRole('button').click();
  const rewards = page.locator('#eight-deployments-rewards');
  const start = page.locator('#eight-deployments-start');
  await expect(page.locator('#eight-deployments-deck li')).toHaveCount(6);
  await expect(page.locator('#eight-deployments-defense li')).toHaveCount(4);
  await expect(rewards.getByRole('img')).toHaveCount(4);
  await expect(rewards).toContainText('En fazla 6 hamleyle ilk galibiyet');
  await info.attach('etkinlik-sayfasi', {body:await page.screenshot(), contentType:'image/png'});
  const opened = page.waitForResponse(response => response.url().endsWith('/local-ai/sessions') &&
    response.request().method() === 'POST');
  await start.click();
  const response = await opened;
  expect(response.ok(), await response.text()).toBe(true);
  const {session_id, snapshot} = await response.json();
  expect(snapshot).toMatchObject({match_type:'eight_deployments', normalized:true, ranked_eligible:false});
  const hud = page.locator('#eight-deployments-hud');
  const count = hud.locator('[data-eight="count"]');
  await expect(count).toHaveText('Kalan hamle 8/8');
  await expect(hud.locator('i[data-left="true"]')).toHaveCount(8);
  await expect(hud.locator('[data-eight="time"]')).toHaveText(/\d+ sn/);
  await expect(page.locator('#enemy-deck-preview')).toBeHidden();
  await expect(page.locator('#core-power-button')).toHaveText('Kapalı');
  const bounds = await hud.boundingBox();
  expect(bounds.x).toBeGreaterThanOrEqual(0);
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(await page.evaluate(() => innerWidth));
  expect(bounds.height).toBeLessThanOrEqual(30);
  expect(await hud.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true);
  expect(bounds.y + bounds.height).toBeLessThan((await page.locator('.shelf-panel').boundingBox()).y);
  expect(await hud.evaluate(element => {
    const {x, y, width, height} = element.getBoundingClientRect();
    element.style.pointerEvents = 'auto';
    const unobstructed = element.contains(document.elementFromPoint(x + width / 2, y + height / 2));
    element.style.removeProperty('pointer-events');
    return unobstructed;
  })).toBe(true);
  await info.attach('arena-sayaci', {body:await page.screenshot(), contentType:'image/png'});

  const finalResponse = page.waitForResponse(async result => {
    if (!result.ok() || !result.url().includes(`/${session_id}/snapshot`)) return false;
    const battle = (await result.json()).snapshot;
    return battle?.status === 'finished' && !battle.result_delivery_pending;
  }, {timeout:110_000});
  const route = ['shield_breaker', 'laser', 'pulse_cannon', 'laser', 'shield_breaker', 'laser'];
  for (const [index, definition] of route.entries()) {
    const card = page.locator(`.deck-module-card[data-definition-id="${definition}"]`);
    await expect(card).toHaveAttribute('data-playable', 'true', {timeout:20_000});
    await card.click();
    await expect(count).toHaveText(`Kalan hamle ${7 - index}/8`);
  }
  await expect(hud).toHaveAttribute('data-low', 'true');
  const final = (await (await finalResponse).json()).snapshot;
  expect(final.winner_player_id).toBe(snapshot.viewer_player_id);
  expect(final.eight_deployments.used).toBe(6);
  expect(final.event_reward.contents).toMatchObject({circuit_credits:85, flux_shards:4});
  expect(final.event_reward.contents.module_shards).toBeGreaterThan(0);
  await expect(page.locator('#eight-deployments-result')).toHaveText('Kullanılan hamle 6/8');
  await expect(page.locator('#fixed-event-result').getByRole('img')).toHaveCount(3);
  await info.attach('mac-sonu-odulleri', {body:await page.screenshot(), contentType:'image/png'});
  await page.locator('#post-match-continue').click();
  await expect(rewards.getByText('Ödül alındı', {exact:false})).toHaveCount(2);
});
