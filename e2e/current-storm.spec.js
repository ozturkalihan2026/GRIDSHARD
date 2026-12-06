const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test('Takım İkmali hafta sonunda yenilgiler katkı olur ve kapanıştan sonra ödül alınır', async ({page}) => {
  test.skip(process.env.GRIDSHARD_E2E_S7_SUPPLY !== '1', 'Owned staged Season 7 Supply weekend only');
  test.setTimeout(120_000);
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width:393, height:852});
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  const owner = await page.evaluate(() => GridshardAuth.session.playerId);
  const fixture = '/__e2e/s7/supply';
  const headers = {'x-gridshard-e2e':'s7-supply-loopback'};
  await expect(await page.request.post(`${fixture}/${owner}/prepare`, {headers})).toBeOK();
  await page.locator('[data-shell-screen="events"]').click();
  await page.locator('[data-open-screen="activity-team-supply"]').click();
  const card = page.locator('#team-shared-goal-card');
  await expect(card).toContainText('Takım 0/8 · Katkın 0/2');

  for (let count = 1; count <= 2; count++) {
    await card.getByRole('button', {name:'Arena’ya Git'}).click();
    const admission = page.waitForResponse(response => response.ok() && response.url().endsWith('/matchmaking/join'));
    await page.locator('#battle-pool-confirm').click();
    const {session_id} = await (await admission).json();
    await expect(page.locator('#module-shelf')).toHaveAttribute('data-placement-ready', 'true', {timeout:25_000});
    await expect(await page.request.post(`${fixture}/${session_id}/lose`, {headers})).toBeOK();
    await page.locator('#post-match-continue').click();
    await expect(page.locator('#post-match-reward-stage')).toBeVisible();
    await page.locator('#post-match-continue').click();
    await expect(card).toContainText(`Takım ${count}/8 · Katkın ${count}/2`);
  }

  await expect(await page.request.post(`${fixture}/${owner}/close`, {headers})).toBeOK();
  await page.locator('[data-shell-screen="team"]').click();
  const team = page.locator('#team-supply-home-card');
  const claim = team.locator('.team-supply-claim');
  await expect(claim.getByRole('img', {name:'Devre Kredisi +30'})).toBeVisible();
  await expect(claim.getByRole('img', {name:'Akı +2'})).toBeVisible();
  const delivered = page.waitForResponse(response => response.ok() && /\/s5-progress\/team-goal\//.test(response.url()));
  await claim.click();
  const payment = await delivered;
  const {receipt} = await payment.json();
  expect(receipt.rewards).toEqual({circuit_credits:30, flux_shards:2});
  const {authorization} = await payment.request().allHeaders();
  const retry = await page.request.post(payment.url(), {headers:{authorization}});
  expect((await retry.json()).receipt).toEqual(receipt);
  await expect(claim).toBeHidden();
});

test('Takım İkmali Arena rakibi erken oynar ve maçtan sonra katkıyı gösterir', async ({page}) => {
  test.skip(process.env.GRIDSHARD_E2E_S5_ACCEPTANCE !== '1', 'Owned staged Season 5 calendar only');
  test.setTimeout(120_000);
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  const playerId = await page.evaluate(() => GridshardAuth.session.playerId);
  const headers = {'x-gridshard-e2e':'s5-loopback-fixture'};
  await expect(await page.request.post(`/__e2e/s5/supply/${encodeURIComponent(playerId)}/prepare`, {headers})).toBeOK();
  await page.locator('[data-shell-screen="events"]').click();
  await page.locator('[data-open-screen="activity-team-supply"]').click();
  const card = page.locator('#team-shared-goal-card');
  await expect(card).toContainText('Katkın 0/1');
  for (let run = 0; run < 2; run += 1) {
    await card.getByRole('button', {name:'Arena’ya Git'}).click();
    const admission = page.waitForResponse(response => response.url().endsWith('/matchmaking/join'));
    await page.locator('#battle-pool-confirm').click();
    const response = await admission;
    expect(response.request().postDataJSON()).toMatchObject({team_supply:true});
    const match = await response.json();
    expect(match.opponent_type).toBe('ai');
    expect(match.session_id).toMatch(/^local-ai-match-supply-/);
    await expect(page.locator('body')).toHaveAttribute('data-online-status', 'battle', {timeout:25_000});
    await expect(page.locator('#module-shelf')).toHaveAttribute('data-placement-ready', 'true', {timeout:20_000});
    await expect(page.locator('#enemy-board .module-device-rig:not([data-core="true"])').first()).toBeVisible({timeout:9_000});
    const win = await page.request.post(`/__e2e/s5/supply/${match.session_id}/win`, {headers});
    await expect(win).toBeOK();
    expect((await win.json()).elapsed_ms).toBeLessThan(15_000);
    const continueButton = page.locator('#post-match-continue');
    await continueButton.click();
    await expect(page.locator('#post-match-reward-stage')).toBeVisible();
    await continueButton.click();
    await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'activity-team-supply');
    await expect(card).toContainText('Takım 1/5 · Katkın 1/1');
  }
  await page.locator('[data-shell-screen="team"]').click();
  const teamSupply = page.locator('#team-supply-home-card');
  await expect(teamSupply.getByRole('heading', {name:'Takım İkmali'})).toBeVisible();
  await expect(teamSupply.getByRole('progressbar')).toHaveAttribute('value', '1');
  await expect(teamSupply.getByRole('progressbar')).toHaveAttribute('max', '5');
  await expect(teamSupply).toContainText('Katkın 1 / 1');
  await expect(teamSupply.getByRole('button', {name:'Ödülü Al'})).toHaveCount(0);
  await expect(await page.request.post(`/__e2e/s5/supply/${encodeURIComponent(playerId)}/complete`, {headers})).toBeOK();
  await teamSupply.getByRole('button', {name:'Etkinliğe Git'}).click();
  await card.getByRole('button', {name:'Ödül İçin Takım Sayfasına Git'}).click();
  await expect(teamSupply.getByRole('progressbar')).toHaveAttribute('value', '5');
  await expect(teamSupply.getByRole('img', {name:'Devre Kredisi +120'})).toBeVisible();
  await expect(teamSupply.getByRole('img', {name:'Akı +6'})).toBeVisible();
  const delivered = page.waitForResponse(response => /\/s5-progress\/team-goal\//.test(response.url()));
  await teamSupply.getByRole('button', {name:'Ödülü Al'}).click();
  expect((await (await delivered).json()).receipt.rewards).toEqual({circuit_credits:120, flux_shards:9});
  await expect(teamSupply).toContainText('Ödül alındı');
  await expect(teamSupply.getByRole('button', {name:'Ödülü Al'})).toHaveCount(0);
});

test('Current Storm warns and pulses in the normal battle screen', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_CURRENT_STORM_PREVIEW !== '1', 'Owned loopback preview only');
  test.setTimeout(105_000);
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width:320, height:568});
  await page.goto('/?e2e=1&currentStorm=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  await page.locator('[data-open-screen="activity-current-storm"]').click();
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
  await expect(page.locator('[data-storm-side] .current-storm-pulse strong')).toHaveCount(2, {timeout:6500});
  const active = await hud.boundingBox();
  expect(active.x).toBeGreaterThanOrEqual(0);
  expect(active.x + active.width).toBeLessThanOrEqual(393);
  await info.attach('storm-active-en-393', {body:await page.screenshot(), contentType:'image/png'});
  await expect.poll(async () => await hud.isVisible()
    ? await hud.getAttribute('data-phase') === 'calm'
    : await page.locator('#post-match-continue').isVisible(), {timeout:15_000}).toBe(true);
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
    await page.locator('[data-open-screen="activity-current-storm"]').click();
  }
  await events();
  const card = page.locator('#current-storm-preview-card');
  await expect(card.getByRole('img', {name:'Devre Kredisi +45'})).toBeVisible();
  await expect(card.getByRole('img', {name:'Akı +5'})).toBeVisible();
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
  const reward = page.locator('#current-storm-result');
  await expect(reward.locator('[data-token="credit"]')).toBeVisible();
  await expect(reward.locator('[data-token="flux"]')).toBeVisible();
  await page.locator('#post-match-continue').click();
  const credit = card.getByRole('button', {name:'45 Devre Kredisi'});
  await expect(credit).toBeVisible();
  await expect(credit.locator('[data-token="credit"]')).toBeVisible();
  await expect(card.getByRole('button', {name:'Savaşa gir'})).toBeHidden();
  const delivered = page.waitForResponse(response => response.ok() && response.url().endsWith('/current-storm/rewards/2027-04-25')
    && response.request().method() === 'POST');
  await credit.click();
  expect((await (await delivered).json()).receipt.rewards).toEqual({circuit_credits:45});
  await expect(card).toBeHidden();
  await page.reload();
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  await expect(page.locator('[data-open-screen="activity-current-storm"]')).toBeDisabled();
  await expect(card.getByRole('button', {name:'45 Devre Kredisi'})).toBeHidden();
});
