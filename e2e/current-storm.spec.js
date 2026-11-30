const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test('Current Storm warns and pulses in the normal battle screen', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_CURRENT_STORM_PREVIEW !== '1', 'Owned loopback preview only');
  test.setTimeout(105_000);
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width:320, height:568});
  await page.goto('/?e2e=1&currentStorm=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  const card = page.locator('#current-storm-preview-card');
  await expect(card).toBeVisible();
  const opening = page.waitForResponse(response => response.ok() && response.url().endsWith('/local-ai/sessions')
    && response.request().method() === 'POST');
  await card.getByRole('button').click();
  const {snapshot} = await (await opening).json();
  expect(snapshot.match_type).toBe('current_storm');
  expect(snapshot.ranked_eligible).toBe(false);
  expect(snapshot.normalized).toBe(true);
  await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'play');

  const hud = page.locator('#current-storm-hud');
  await expect(hud).toHaveAttribute('data-phase', 'calm');
  const cards = page.locator('.deck-module-card');
  await expect(cards).toHaveCount(6);
  // Play the opening so the AI is not attacking an undefended core.
  await cards.filter({hasText:'Kalkan'}).click();
  await cards.filter({hasText:'Onarım'}).click();
  await cards.filter({hasText:'Lazer'}).click();
  await cards.filter({hasText:'Darbe Topu'}).click();
  await expect(page.locator('#board .board-cell:not(.core-cell)[data-occupied="true"]').first()).toBeVisible();
  await expect(hud).toHaveAttribute('data-phase', 'warning', {timeout:40_000});
  await expect(hud).toContainText(/Fırtınaya [1-5] sn/);
  const warning = await hud.boundingBox();
  expect(warning.x).toBeGreaterThanOrEqual(0);
  expect(warning.x + warning.width).toBeLessThanOrEqual(320);
  await info.attach('storm-warning-tr-320', {body:await page.screenshot(), contentType:'image/png'});

  await page.setViewportSize({width:393, height:852});
  await page.evaluate(() => GridshardI18n.apply('en'));
  await expect(hud).toHaveAttribute('data-phase', 'active');
  await expect(hud).toContainText('+1 Current every 5s');
  const active = await hud.boundingBox();
  expect(active.x).toBeGreaterThanOrEqual(0);
  expect(active.x + active.width).toBeLessThanOrEqual(393);
  await info.attach('storm-active-en-393', {body:await page.screenshot(), contentType:'image/png'});
  await expect(hud).toHaveAttribute('data-phase', 'calm', {timeout:15_000});
});

test('A Storm win completed after the weekly boundary still delivers one choice', async ({page}) => {
  test.skip(process.env.GRIDSHARD_E2E_S5_ACCEPTANCE !== '1', 'Owned staged Season 5 calendar only');
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('#lobby-profile-button').click());
  const mastery = page.locator('#repair-mastery-card');
  await expect(mastery.getByRole('heading', {name:'Onarım Ustalığı'})).toBeVisible();
  await expect(mastery.getByRole('listitem')).toHaveCount(3);
  async function events() {
    await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  }
  await events();
  const card = page.locator('#current-storm-preview-card');
  await expect(card).toContainText('30 Devre Kredisi veya 3 Akı');
  const joined = page.waitForResponse(response => response.ok() && response.url().endsWith('/local-ai/sessions')
    && response.request().method() === 'POST');
  await card.getByRole('button', {name:'Savaşa gir'}).click();
  const battle = await (await joined).json();
  expect(battle.session_id).toMatch(/^local-ai-storm-2027-04-25_/);
  const result = await page.request.post(`/__e2e/s5/storm/${battle.session_id}/settle`, {
    headers:{'x-gridshard-e2e':'s5-loopback-fixture'},
  });
  expect(result.ok()).toBe(true);
  await expect(page.locator('#post-match-continue')).toBeVisible();
  await page.locator('#post-match-continue').click();
  const credit = card.getByRole('button', {name:'30 Devre Kredisi'});
  await expect(credit).toBeVisible();
  await expect(card.getByRole('button', {name:'Savaşa gir'})).toBeHidden();
  const delivered = page.waitForResponse(response => response.ok() && response.url().endsWith('/current-storm/rewards/2027-04-25')
    && response.request().method() === 'POST');
  await credit.click();
  expect((await (await delivered).json()).receipt.rewards).toEqual({circuit_credits:30});
  await expect(card).toBeHidden();
  await page.reload();
  await waitForParticipantReady(page);
  await events();
  await expect(card.getByRole('button', {name:'30 Devre Kredisi'})).toBeHidden();
});
