const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test('Mirror Circuit opens a fair mobile battle and claims its reward after closing', async ({page}, info) => {
  const seasonTwelve = process.env.GRIDSHARD_E2E_S12_MIRROR === '1';
  test.skip(!seasonTwelve && process.env.GRIDSHARD_E2E_S6_ACCEPTANCE !== '1' && process.env.GRIDSHARD_E2E_S8_MIRROR !== '1',
    'Owned staged calendar only');
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width: 320, height: 568});
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  await page.locator('[data-open-screen="activity-mirror-circuit"]').click();
  const detail = page.locator('[data-screen-panel="activity-mirror-circuit"]');
  const card = page.locator('#mirror-circuit-card');
  await expect(detail.getByRole('heading', {name: 'Ayna Devre'})).toBeVisible();
  await expect(detail).toContainText('aynı altı modülü');
  const joined = page.waitForResponse(response => response.url().endsWith('/local-ai/sessions')
    && response.request().method() === 'POST');
  await card.getByRole('button', {name: 'Savaşa gir'}).click();
  const opening = await joined;
  const {session_id, snapshot, detail:battleError} = await opening.json();
  expect(opening.ok(), battleError).toBe(true);
  expect(snapshot).toMatchObject({match_type: 'mirror_circuit', normalized: true, ranked_eligible: false});
  const season = seasonTwelve ? 'gridshard_2027_12_27'
    : process.env.GRIDSHARD_E2E_S8_MIRROR === '1' ? 'gridshard_2027_08_09' : 'gridshard_2027_05_24';
  expect(snapshot.season_id).toBe(season);
  await expect(page.locator('.deck-module-card')).toHaveCount(6);
  const deck = snapshot.players[snapshot.viewer_player_id].battle_pool_ids;
  expect(Object.values(snapshot.players).every(player => JSON.stringify(player.battle_pool_ids) === JSON.stringify(deck))).toBe(true);
  expect(await page.locator('.deck-module-card').evaluateAll(cards => cards.map(card => card.dataset.definitionId))).toEqual(deck);
  await expect(page.locator('#mirror-circuit-hud')).toContainText('İki tarafta aynı 6 modül');
  await info.attach('ayna-devre-tr-320', {body: await page.screenshot(), contentType: 'image/png'});

  await page.setViewportSize({width: 393, height: 852});
  await page.evaluate(() => GridshardI18n.apply('en'));
  const won = await page.request.post(`/__e2e/s6/mirror/${session_id}/settle`, {
    headers: {'x-gridshard-e2e': 's6-loopback-fixture'},
  });
  expect(won.ok()).toBe(true);
  const reward = page.locator('#mirror-circuit-result');
  await expect(reward.getByRole('heading', {name: 'First win reward'})).toBeVisible();
  await expect(reward.getByRole('button')).toHaveCount(3);
  await expect(reward.locator('.event-reward-choice img.module-emblem')).toHaveCount(3);
  await expect(reward.getByRole('button', {name: /^Defense/})).toHaveText(/^Defense\s*\+\d+$/);
  const claimed = page.waitForResponse(response => response.ok()
    && response.url().endsWith(`/mirror-circuit/rewards/${season}`));
  await reward.getByRole('button', {name: /^Defense/}).click();
  const response = await claimed;
  const data = await response.json();
  expect(data.receipt.option_id).toBe('defense');
  expect(data.receipt.rewards.module_shards).toBeGreaterThan(0);
  await expect(reward.getByRole('heading', {name: 'Reward claimed'})).toBeVisible();
  await expect(reward.locator('img.module-emblem')).toBeVisible();
  const {authorization} = await response.request().allHeaders();
  const retry = await page.request.post(response.url(), {
    headers: authorization ? {authorization} : {}, data: {option_id: 'defense'},
  });
  expect((await retry.json()).receipt).toEqual(data.receipt);
  await info.attach('mirror-circuit-receipt-en-393', {body: await page.screenshot(), contentType: 'image/png'});
});
