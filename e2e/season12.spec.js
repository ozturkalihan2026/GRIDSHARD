const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

async function openEvent(page, name) {
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.locator('button[data-open-screen="events"]:visible').click();
  const tile = page.locator('.activity-tile.activity-' + name);
  await expect(tile.locator('.activity-schedule-window')).toContainText(/2027|2028/);
  await tile.getByRole('button').click();
}

function opening(page) {
  return page.waitForResponse(response => response.url().endsWith('/local-ai/sessions') &&
    response.request().method() === 'POST');
}

async function deploy(page, id) {
  const card = page.locator(`#module-shelf [data-definition-id="${id}"]`);
  await expect(card).toBeEnabled({timeout:17_000});
  await card.click();
}

function finished(page, session) {
  return page.waitForResponse(async response => {
    if (!response.ok() || !response.url().includes(`/${session}/snapshot`)) return false;
    const state = (await response.json()).snapshot;
    return state.status === 'finished' && !state.result_delivery_pending;
  }, {timeout:105_000}).then(async response => (await response.json()).snapshot);
}

test('Countershot Trial pays once across two completed matches on the same account', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_S12_DAY !== '0', 'Requires the staged first week of Season 12');
  test.setTimeout(160_000);
  await openEvent(page, 'countershot-trial');
  const list = page.locator('#countershot-trial-deck');
  await expect(list.locator('li')).toHaveCount(6);
  const [gun, laser] = await Promise.all(['countershot_cannon', 'laser'].map(id =>
    list.locator(`[data-module-art="${id}"]`).boundingBox()));
  expect(gun.width).toBeCloseTo(laser.width, 0);
  expect(gun.height).toBeCloseTo(laser.height, 0);
  const opened = opening(page);
  await page.locator('#countershot-trial-start').click();
  const response = await opened;
  expect(response.ok(), await response.text()).toBe(true);
  const {session_id, snapshot} = await response.json();
  const {authorization} = await response.request().allHeaders();
  const profileUrl = new URL(`/profile/${encodeURIComponent(snapshot.viewer_player_id)}/meta-progression`, response.url());
  async function wallet() {
    const result = await page.request.get(profileUrl.href, {headers:{authorization}});
    expect(result.ok()).toBe(true);
    const {circuit_credits, flux_shards} = await result.json();
    return {circuit_credits, flux_shards};
  }
  const before = await wallet();
  const completion = finished(page, session_id);
  await deploy(page, 'countershot_cannon');
  await expect(page.locator('#board [data-device="countershot_cannon"]')).toBeVisible();
  await expect(page.locator('#season12-event-hud')).toContainText('Karşı atış yapıldı');
  await page.screenshot({path:info.outputPath('countershot-trial.png')});
  const battle = await completion;
  expect(battle.countershot_trial.countershots).toBeGreaterThan(0);
  expect(battle.event_reward.contents).toEqual({circuit_credits:50, flux_shards:4});
  await expect(page.locator('#fixed-event-result').getByRole('img')).toHaveCount(2);
  const paid = await wallet();
  expect(paid).toEqual({circuit_credits:before.circuit_credits + 50, flux_shards:before.flux_shards + 4});
  await page.locator('#post-match-continue').click();
  await expect(page.locator('#countershot-trial-reward')).toContainText('Ödül alındı');
  const replayOpened = opening(page);
  await page.locator('#countershot-trial-start').click();
  const replayResponse = await replayOpened;
  expect(replayResponse.ok()).toBe(true);
  const {session_id:replayId, snapshot:replayStart} = await replayResponse.json();
  expect(replayId).not.toBe(session_id);
  expect(replayStart.viewer_player_id).toBe(snapshot.viewer_player_id);
  const replayCompletion = finished(page, replayId);
  await deploy(page, 'countershot_cannon');
  const replay = await replayCompletion;
  expect(replay.countershot_trial.countershots).toBeGreaterThan(0);
  expect(replay.event_reward).toBeNull();
  expect(await wallet()).toEqual(paid);
});

test('Deck Relay locks the first deck, restores play on return, and pays the completed run', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_S12_DAY !== '21', 'Requires the staged last week of Season 12');
  test.setTimeout(200_000);
  await openEvent(page, 'deck-relay');
  const decks = page.locator('#deck-relay-decks');
  const deck = name => decks.locator('section').filter({has:page.getByRole('heading', {name, exact:true})});
  await expect(decks.locator('section')).toHaveCount(3);
  const first = opening(page);
  await deck('Baskın').getByRole('button').click();
  const firstResponse = await first;
  expect(firstResponse.ok(), await firstResponse.text()).toBe(true);
  const {session_id} = await firstResponse.json();
  const firstCompletion = finished(page, session_id);
  await deploy(page, 'laser');
  await deploy(page, 'pulse_cannon');
  await deploy(page, 'arc_cannon');
  const firstResult = await firstCompletion;
  expect(firstResult.deck_relay).toMatchObject({stage:1, won:true});
  expect(firstResult.event_reward).toBeNull();
  await expect(page.locator('#season12-event-result button')).toBeVisible();
  await openEvent(page, 'deck-relay');
  await expect(deck('Baskın').getByRole('button')).toBeDisabled();
  await expect(deck('Siper').getByRole('button')).toBeEnabled();
  await page.screenshot({path:info.outputPath('deck-relay-locked.png')});
  const second = opening(page);
  await deck('Siper').getByRole('button').click();
  const response = await second;
  expect(response.ok(), await response.text()).toBe(true);
  const {session_id:secondId, snapshot} = await response.json();
  expect(snapshot.deck_relay).toMatchObject({stage:2, first_won:true});
  const secondCompletion = finished(page, secondId);
  await deploy(page, 'missile_launcher');
  await deploy(page, 'pulse_cannon');
  await deploy(page, 'armor');
  await deploy(page, 'repair');
  await deploy(page, 'shield');
  await deploy(page, 'barrier');
  const secondResult = await secondCompletion;
  expect(secondResult.deck_relay.won).toBe(true);
  expect(secondResult.event_reward.contents).toEqual({circuit_credits:85, flux_shards:4, universal_module_shards:12});
  await expect(page.locator('#fixed-event-result').getByRole('img')).toHaveCount(4);
});
