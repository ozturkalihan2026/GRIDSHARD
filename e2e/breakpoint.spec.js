const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test('Breakpoint mobile battle supports both routes and pays the first clear once', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_BREAKPOINT !== '1', 'Owned staged Season 7 slot only');
  test.setTimeout(150_000);
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width:320, height:700});
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  await page.locator('[data-open-screen="activity-breakpoint"]').click();

  const start = page.locator('#breakpoint-start');
  const hud = page.locator('#breakpoint-hud');
  const push = page.locator('#breakpoint-push');
  const laser = page.locator('.deck-module-card[data-definition-id="laser"]');
  const coreCell = page.locator('#enemy-board [data-x="2"][data-y="1"]');
  const shieldCell = page.locator('#enemy-board [data-x="2"][data-y="0"]');
  const reward = page.locator('#fixed-event-result');

  const fightUntil = async (target, timeout = 32_000) => {
    const deadline = Date.now() + timeout;
    while (!(await target.isVisible()) && Date.now() < deadline) {
      await laser.evaluate(button => {
        if (button.dataset.playable === 'true') button.click();
      }, undefined, {timeout:3000});
      await target.waitFor({state:'visible', timeout:1000}).catch(() => {});
    }
    await expect(target).toBeVisible();
  };

  await expect(page.locator('#breakpoint-entry-reward img.module-emblem')).toBeVisible();
  for (const waitForShield of [false, true]) {
    const joined = page.waitForResponse(response => response.url().endsWith('/local-ai/sessions')
      && response.request().method() === 'POST');
    await start.click();
    const opening = await joined;
    expect(opening.ok(), await opening.text()).toBe(true);
    const {session_id, snapshot} = await opening.json();
    expect(snapshot).toMatchObject({match_type:'breakpoint', normalized:true, ranked_eligible:false});
    expect(snapshot.players[snapshot.viewer_player_id].display_name).not.toBe(snapshot.viewer_player_id);
    await expect(hud).toHaveAttribute('data-phase', 'outer');
    await expect(page.locator('#enemy-deck-preview')).toBeHidden();
    await expect(coreCell).toHaveAttribute('data-occupied', 'false');
    await expect(page.locator('.deck-module-card')).toHaveCount(6);
    await fightUntil(push);
    await expect(hud.locator('span')).toHaveText(/^[1-6] sn$/);
    await expect(coreCell).toHaveAttribute('data-occupied', 'false');
    if (!waitForShield) {
      const bounds = await push.boundingBox();
      expect(bounds.x).toBeGreaterThanOrEqual(0);
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(320);
      expect(bounds.height).toBeGreaterThanOrEqual(44);
      await info.attach('kirilmaya-hazirlik-320', {body:await page.screenshot(), contentType:'image/png'});
      await push.click();
    }
    await expect(hud).toHaveAttribute('data-phase', 'inner');
    await expect(coreCell).toHaveAttribute('data-occupied', 'true');
    await expect(shieldCell).toHaveAttribute('data-occupied', String(waitForShield));
    const outcome = page.waitForResponse(async response => {
      if (!response.ok() || !response.url().includes(`/${session_id}/snapshot`)) return false;
      const state = (await response.json()).snapshot;
      return state?.status === 'finished' && !state.result_delivery_pending;
    }, {timeout:42_000});
    await fightUntil(page.locator('#post-match-continue'));
    const final = (await (await outcome).json()).snapshot;
    expect(final.winner_player_id).toBe(snapshot.viewer_player_id);
    if (waitForShield) {
      expect(final.event_reward).toBeNull();
      await expect(reward).toBeHidden();
    } else {
      expect(final.event_reward.contents.module_shards).toBe(10);
      await expect(reward.locator('img.module-emblem')).toBeVisible();
      await info.attach('ilk-galibiyet-odulu-320', {body:await page.screenshot(), contentType:'image/png'});
    }
    await page.locator('#post-match-continue').click();
    await expect(page.locator('#breakpoint-entry-status')).toHaveText('İlk galibiyet ödülü alındı.');
  }
});
