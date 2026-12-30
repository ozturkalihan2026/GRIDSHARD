const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test('Circuit Expedition opens from Events, resumes its fight and records the next encounter', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_EXPEDITION !== '1', 'Owned S4 expedition fixture only');
  test.setTimeout(100_000);
  const seasonEight = process.env.GRIDSHARD_E2E_EXPEDITION_SEASON_8 === '1';
  const seasonTwelve = process.env.GRIDSHARD_E2E_EXPEDITION_SEASON_12 === '1';
  const routeReward = seasonEight || seasonTwelve;
  const chooseSupply = seasonTwelve && process.env.GRIDSHARD_E2E_EXPEDITION_ROUTE === 'supply';
  const supplyCredits = seasonTwelve ? 45 : 40;
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  const card = page.locator('#s4-expedition-card');
  const navigate = async screen => {
    await page.evaluate(target => document.querySelector(`button[data-open-screen="${target}"]`).click(), screen);
    await expect(page.locator('body')).toHaveAttribute('data-app-screen', screen);
  };
  await page.setViewportSize({width:320,height:700});
  async function openExpedition() {
    await navigate('events');
    await expect(page.locator('button[data-open-screen="activity-expedition"]')).toBeEnabled();
    await navigate('activity-expedition');
  }
  const detail = page.locator('[data-screen-panel="activity-expedition"]');
  await openExpedition();
  await expect(page.locator('#gate-defense-pilot-card')).toBeHidden();
  await expect(card).toBeVisible();
  await expect(detail.getByRole('heading', {name:'Devre Seferi'})).toBeVisible();
  await expect(card.getByRole('listitem')).toHaveCount(4);
  expect(await card.evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
  await card.getByRole('button', {name:'Sefere başla'}).click();
  await expect(card.locator('[aria-current="step"]')).toContainText('Dış Hat');

  async function enter(name) {
    const opening = page.waitForResponse(response => response.url().endsWith('/local-ai/sessions') && response.request().method() === 'POST');
    await card.getByRole('button', {name}).click();
    const response = await opening;
    expect(response.ok()).toBe(true);
    await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'play');
    await expect(page.locator('.deck-module-card')).toHaveCount(6);
    return response.json();
  }
  async function clearEncounter(sessionId, summary) {
    const forced = await page.request.post(`/__e2e/expedition/${sessionId}/win`, {
      headers:{'x-gridshard-e2e':'expedition-local-only'},
    });
    expect(forced.ok()).toBe(true);
    await expect(page.locator('#battle-result-summary')).toContainText(summary);
    await page.locator('#post-match-continue').click();
    await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'activity-expedition');
  }
  const first = await enter('Karşılaşmaya gir');
  expect(first.snapshot.match_type).toBe('pve_expedition');
  if (seasonTwelve) expect(first.snapshot.season_id).toBe('gridshard_2027_12_27');
  const [attacker] = await page.locator('.deck-module-card').all();
  await expect(attacker).toBeEnabled();
  const deployment = page.waitForResponse(response => response.url().endsWith(`/${first.session_id}/commands`)
    && response.request().postDataJSON()?.kind === 'deploy_module');
  await attacker.click();
  expect((await deployment).ok()).toBe(true);
  await expect.poll(() => page.evaluate(async ({session_id, player_id}) => {
    const query = `/local-ai/sessions/${session_id}/snapshot?player_id=${encodeURIComponent(player_id)}`;
    const response = await fetch(query);
    if (!response.ok) return false;
    const {snapshot} = await response.json();
    const enemy = Object.values(snapshot.players).find(player => player.player_id !== player_id);
    return enemy?.modules.some(unit => unit.status === 'active' && unit.hp < unit.max_hp);
  }, {session_id:first.session_id, player_id:first.snapshot.viewer_player_id}), {timeout:10_000}).toBe(true);
  await page.screenshot({path:info.outputPath('expedition-battle-320-tr.png')});

  await page.reload();
  await waitForParticipantReady(page);
  await openExpedition();
  const resumed = await enter('Karşılaşmaya dön');
  expect(resumed.session_id).toBe(first.session_id);

  await clearEncounter(resumed.session_id, 'Durak kaydedildi.');
  await expect(card.locator('[aria-current="step"]')).toContainText('Baskı Hattı');
  await expect(card.locator('[data-expedition="progress"]')).toContainText('1/3');
  await card.screenshot({path:info.outputPath('expedition-320-tr.png')});

  await page.setViewportSize({width:393,height:852});
  await page.evaluate(() => GridshardI18n.apply('en'));
  await navigate('modules');
  await openExpedition();
  await expect(detail.getByRole('heading', {name:'Circuit Expedition'})).toBeVisible();
  await expect(card.locator('[aria-current="step"]')).toContainText('Pressure Line');
  expect(await card.evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
  if (routeReward) {
    await page.setViewportSize({width:320,height:700});
    const supply = card.getByRole('button', {name:/Supply Route/});
    const workshop = card.getByRole('button', {name:/Workshop Route/});
    await expect(supply.getByRole('img', {name:`Circuit Credits +${supplyCredits}`})).toBeVisible();
    await expect(workshop.locator('img.module-emblem')).toBeVisible();
    await expect(card.getByText(/Defeat the Core Vault for the reward/)).toBeVisible();
    expect(await card.evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
    await card.locator('[data-expedition="actions"]').screenshot({path:info.outputPath('expedition-s8-choices.png')});
    await (chooseSupply ? supply : workshop).click();
  } else {
    await card.getByRole('button', {name:'Add Barrier'}).click();
  }
  const next = await enter('Enter encounter');
  expect(next.session_id).not.toBe(first.session_id);
  const own = next.snapshot.players[next.snapshot.viewer_player_id];
  expect(own.battle_pool_ids).toContain(chooseSupply ? 'armor' : 'barrier');
  expect(own.battle_pool_ids).not.toContain(chooseSupply ? 'barrier' : 'armor');
  await clearEncounter(next.session_id, 'Encounter saved.');
  await expect(card.locator('[aria-current="step"]')).toContainText('Core Vault');
  const final = await enter('Enter encounter');
  await clearEncounter(final.session_id, 'Your expedition reward is ready in Events.');
  const rewards = card.getByRole('region', {name:'Expedition rewards'});
  if (routeReward) {
    await expect(rewards.getByRole('heading', {name:'Selected route reward'})).toBeVisible();
    const claim = rewards.getByRole('button', {name:/Claim reward/});
    const rewardIcon = chooseSupply ? rewards.getByRole('img', {name:`Circuit Credits +${supplyCredits}`})
      : rewards.locator('img.module-emblem');
    await expect(rewardIcon).toBeVisible();
    const receiptResponse = seasonTwelve ? page.waitForResponse(response => response.ok()
      && response.url().endsWith('/expedition/rewards/season_12_route_final')) : null;
    await claim.click();
    await expect(rewards).toContainText('Claimed');
    await expect(rewardIcon).toBeVisible();
    await expect(claim).toBeHidden();
    if (receiptResponse) {
      const response = await receiptResponse;
      const {receipt} = await response.json();
      if (chooseSupply) expect(receipt.rewards).toEqual({circuit_credits:45});
      else expect(receipt.rewards).toMatchObject({module_definition_id:expect.any(String), module_shards:12});
      const {authorization} = await response.request().allHeaders();
      const retry = await page.request.post(response.url(), {
        headers: authorization ? {authorization} : {}, data: {option_id:null},
      });
      expect(retry.ok()).toBe(true);
      expect((await retry.json()).receipt).toEqual(receipt);
      await rewards.screenshot({path:info.outputPath(chooseSupply ? 'sezon12-ikmal-odulu.png' : 'sezon12-atolye-odulu.png')});
    }
    return;
  }
  await expect(rewards.getByRole('heading', {name:'First final reward'})).toBeVisible();
  await page.setViewportSize({width:320,height:700});
  await page.evaluate(() => GridshardI18n.apply('tr'));
  await navigate('modules');
  await openExpedition();
  const choices = card.locator('.expedition-reward-options button');
  await expect(choices).toHaveCount(3);
  await expect(choices.locator('img.module-emblem')).toHaveCount(3);
  const confirmation = card.getByRole('button', {name:'Seçimi onayla'});
  await expect(confirmation).toBeDisabled();
  await choices.first().click();
  await expect(choices.first()).toHaveAttribute('aria-pressed', 'true');
  expect(await card.evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
  await card.locator('[data-expedition="rewards"]').screenshot({path:info.outputPath('expedition-reward-320-tr.png')});
  const collectionRefresh = page.waitForResponse(response => response.url().endsWith('/meta-progression') && response.ok());
  await confirmation.click();
  await expect(card.locator('[data-expedition="rewards"]')).toContainText('Alındı');
  await expect(card.locator('[data-expedition="rewards"] .event-reward-visuals img.module-emblem')).toBeVisible();
  await collectionRefresh;

  const bonus = await enter('Karşılaşmaya gir');
  await clearEncounter(bonus.session_id, 'Sefer ödülün Etkinlikler ekranında hazır.');
  await card.getByRole('button', {name:'60 Devre Kredisi al'}).click();
  await expect(card.locator('[data-expedition="rewards"]').getByRole('img', {name:'Devre Kredisi +60'})).toBeVisible();
});
