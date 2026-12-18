const {test: base, chromium, expect} = require('@playwright/test');
const {completeFirstLaunch, waitForParticipantReady} = require('./ui-helpers');

const nativeEndpoint = process.env.GRIDSHARD_BREAKPOINT_NATIVE_CDP;
const physicalAndroid = process.env.GRIDSHARD_BREAKPOINT_PHYSICAL === '1';
const test = base.extend({
  battlePage: async ({page}, use) => {
    if (!nativeEndpoint) return use(page);
    const browser = await chromium.connectOverCDP(nativeEndpoint, {noDefaults:true});
    try {
      const webview = browser.contexts().flatMap(context => context.pages())
        .find(tab => tab.url().startsWith('https://localhost/'));
      expect(webview, 'Opened test APK WebView').toBeDefined();
      const runtime = await webview.evaluate(() => ({
        platform: window.Capacitor?.getPlatform(),
        api: window.GRIDSHARD_API_BASE_URL,
      }));
      expect(runtime).toEqual({platform:'android', api:'http://127.0.0.1:8918'});
      await use(webview);
    } finally {
      await browser.close();
    }
  },
});

test('Breakpoint mobile battle supports both routes and pays earned time tiers once', async ({battlePage: page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_BREAKPOINT !== '1', 'Owned staged Season 7 slot only');
  test.setTimeout(210_000);
  let touch;
  if (nativeEndpoint) {
    await page.evaluate(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
    await completeFirstLaunch(page);
    if (physicalAndroid) {
      await expect(page.locator('#boot-version')).toHaveAttribute('data-version', '2.10.0');
      touch = await page.context().newCDPSession(page);
    }
  } else {
    await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
    await page.setViewportSize({width:320, height:700});
    await page.goto('/?e2e=1');
  }
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  await page.locator('[data-open-screen="activity-breakpoint"]').click();

  const start = page.locator('#breakpoint-start');
  const hud = page.locator('#breakpoint-hud');
  const shieldRoute = page.locator('#breakpoint-shield-route');
  const artilleryRoute = page.locator('#breakpoint-artillery-route');
  const objective = page.locator('#breakpoint-objective');
  const instruction = page.locator('#breakpoint-instruction');
  const progress = page.locator('#breakpoint-progress');
  const time = page.locator('#breakpoint-time');
  const entryStatus = page.locator('#breakpoint-entry-status');
  const laser = page.locator('.deck-module-card[data-definition-id="laser"]');
  const coreCell = page.locator('#enemy-board [data-x="2"][data-y="1"]');
  const shieldCell = page.locator('#enemy-board [data-x="2"][data-y="0"]');
  const reward = page.locator('#fixed-event-result');
  const tap = async (button, timeout = 3000) => {
    if (!touch) return button.click({timeout});
    await button.scrollIntoViewIfNeeded({timeout});
    const bounds = await button.boundingBox({timeout});
    expect(bounds, 'Touchable control on the device').not.toBeNull();
    const point = {x:bounds.x + bounds.width / 2, y:bounds.y + bounds.height / 2};
    await touch.send('Input.dispatchTouchEvent', {type:'touchStart', touchPoints:[point]});
    await touch.send('Input.dispatchTouchEvent', {type:'touchEnd', touchPoints:[]});
  };

  const fightUntil = async (target, timeout = 42_000, extraCard = null) => {
    const deadline = Date.now() + timeout;
    let extraPlaced = false;
    while (!(await target.isVisible()) && Date.now() < deadline) {
      const card = extraCard && !extraPlaced ? extraCard : laser;
      if (await card.getAttribute('data-playable', {timeout:3000}) === 'true') {
        if (touch) await tap(card);
        else await card.evaluate(button => button.click());
        if (card === extraCard) extraPlaced = true;
      }
      await target.waitFor({state:'visible', timeout:1000}).catch(() => {});
    }
    await expect(target).toBeVisible();
    if (extraCard) expect(extraPlaced, 'Deployed the counter from the loan deck').toBe(true);
  };

  await expect(entryStatus).toHaveText('Süre ödülleri');
  const tiers = page.locator('#breakpoint-entry-reward');
  await expect(tiers.getByRole('listitem')).toHaveCount(3);
  await expect(tiers.locator('img.module-emblem')).toHaveCount(3);
  await expect(tiers).toContainText('Gümüş · ≤ 75 sn');
  await expect(tiers).toContainText('Altın · ≤ 55 sn');
  const totals = {clear:10, quick:18, expert:25};
  let paid = 0;
  for (const tier of Object.keys(totals)) {
    if ((await tiers.locator(`[data-tier="${tier}"]`).textContent()).includes('Ödül alındı')) paid = totals[tier];
  }
  for (const route of ['shield', 'artillery']) {
    const shieldLine = route === 'shield';
    const joined = page.waitForResponse(response => response.url().endsWith('/local-ai/sessions')
      && response.request().method() === 'POST');
    await tap(start);
    const opening = await joined;
    expect(opening.ok(), await opening.text()).toBe(true);
    const {session_id, snapshot} = await opening.json();
    expect(snapshot).toMatchObject({match_type:'breakpoint', normalized:true, ranked_eligible:false});
    expect(snapshot.players[snapshot.viewer_player_id].display_name).not.toBe(snapshot.viewer_player_id);
    await expect(hud).toHaveAttribute('data-phase', 'outer');
    await expect(objective).toHaveText('Savunma modüllerini yık');
    await expect(instruction).toContainText('Kendiliğinden ateş eder.');
    await expect(progress).toHaveText('Kalan 2/2');
    await expect(time).toHaveText(/\d+ sn/);
    await expect(page.locator('#enemy-board [data-breakpoint-target="defender"]')).toHaveCount(2);
    await expect(page.locator('#enemy-deck-preview')).toBeHidden();
    await expect(coreCell).toHaveAttribute('data-occupied', 'false');
    const deck = page.locator('.deck-module-card');
    await expect(deck).toHaveCount(6);
    expect(await deck.evaluateAll(cards => cards.map(card => card.dataset.definitionId))).toEqual(
      snapshot.players[snapshot.viewer_player_id].battle_pool_ids);
    await fightUntil(shieldRoute);
    await expect(objective).toHaveText('Savunma düştü');
    await expect(shieldRoute).toContainText('Kalkan Kırıcı');
    await expect(artilleryRoute).toContainText('Sönümleyici ve Onarım');
    await expect(progress).toBeHidden();
    await expect(coreCell).toHaveAttribute('data-occupied', 'false');
    await expect(laser).toBeDisabled();
    const width = await page.evaluate(() => innerWidth);
    for (const button of [shieldRoute, artilleryRoute]) {
      const bounds = await button.boundingBox();
      expect(bounds.x).toBeGreaterThanOrEqual(0);
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
      expect(bounds.height).toBeGreaterThanOrEqual(44);
    }
    if (shieldLine) await info.attach('rota-secimi', {body:await page.screenshot(), contentType:'image/png'});
    await tap(shieldLine ? shieldRoute : artilleryRoute, 2000);
    await expect(hud).toHaveAttribute('data-phase', 'inner');
    await expect(objective).toHaveText('Rakip çekirdeğini yık');
    await expect(instruction).toContainText(shieldLine ? 'Kalkan Kırıcı' : 'Sönümleyici ve Onarım');
    await expect(coreCell).toHaveAttribute('data-occupied', 'true');
    await expect(coreCell).toHaveAttribute('data-breakpoint-target', 'core');
    await expect(shieldCell).toHaveAttribute('data-breakpoint-target', shieldLine ? 'shield' : 'defender');
    const outcome = page.waitForResponse(async response => {
      if (!response.ok() || !response.url().includes(`/${session_id}/snapshot`)) return false;
      const state = (await response.json()).snapshot;
      return state?.status === 'finished' && !state.result_delivery_pending;
    }, {timeout:70_000});
    const counter = page.locator(`.deck-module-card[data-definition-id="${shieldLine ? 'shield_breaker' : 'armor'}"]`);
    await fightUntil(page.locator('#post-match-continue'), 60_000, counter);
    const final = (await (await outcome).json()).snapshot;
    expect(final.winner_player_id).toBe(snapshot.viewer_player_id);
    expect(final.breakpoint.route).toBe(route);
    const routeResult = page.locator('#breakpoint-result');
    await expect(routeResult).toBeVisible();
    await expect(routeResult).toContainText('Rakip çekirdeğini yıktın.');
    await expect(routeResult).toContainText(shieldLine ? 'Kalkan Hattı tamamlandı.' : 'Topçu Hattı tamamlandı.');
    const tier = final.finished_at_ms <= 55_000 ? 'expert' : final.finished_at_ms <= 75_000 ? 'quick' : 'clear';
    await expect(page.locator('#breakpoint-result-time')).toHaveText(/Bitirme süresi · [\d,.]+ sn/);
    if (totals[tier] <= paid) {
      expect(final.event_reward).toBeNull();
      await expect(reward).toBeHidden();
    } else {
      expect(final.event_reward).toMatchObject({tier, elapsed_ms:final.finished_at_ms,
        contents:{module_shards:totals[tier] - paid}});
      await expect(reward.locator('img.module-emblem')).toBeVisible();
      await info.attach('sure-odulu', {body:await page.screenshot(), contentType:'image/png'});
      paid = totals[tier];
    }
    await tap(page.locator('#post-match-continue'));
    await expect(tiers.locator('[data-tier="clear"]')).toContainText('Ödül alındı');
  }
});
