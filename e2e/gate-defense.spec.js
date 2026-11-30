const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

async function openGateBattle(page) {
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width:320,height:700});
  await page.goto('/?e2e=1&gateDefense=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  const entry = page.locator('#gate-defense-pilot-card');
  await expect(entry).toBeVisible();
  const starting = page.waitForResponse(response => response.url().endsWith('/local-ai/gate-defense/sessions')
    && response.request().method() === 'POST');
  await entry.getByRole('button', {name:'Test savaşına gir'}).click();
  const response = await starting;
  expect(response.ok()).toBe(true);
  return response.json();
}

test('Gate Defense moves and opens the first boost inside the actual arena', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_GATE_DEFENSE !== '1', 'Owned loopback pilot only');
  test.setTimeout(90_000);
  const {session_id, snapshot} = await openGateBattle(page);
  const own = snapshot.players[snapshot.viewer_player_id];
  const endpoint = `/local-ai/gate-defense/sessions/${session_id}`;
  await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'play');
  const arena = page.locator('#duel-arena');
  await expect(arena).toHaveClass(/gate-defense-arena/);
  const gate = page.locator('#enemy-board [data-x="0"][data-y="0"] .gate-defense-marker');
  await expect(gate).toHaveText('Kapı');
  await expect(page.locator('#enemy-board [data-x="2"][data-y="1"]')).toHaveAttribute('data-occupied', 'false');
  const cards = page.locator('.deck-module-card');
  await expect(cards).toHaveCount(6);
  expect(own.battle_pool_ids).toEqual(['laser', 'pulse_cannon', 'railgun', 'missile_launcher', 'drone_bay', 'arc_cannon']);
  const hud = page.locator('#gate-defense-hud');
  await expect(hud).toContainText('Seviye 1');
  await expect(hud).toContainText('İhlal 0/3');
  expect(await hud.evaluate(node => new Set([...node.children].map(child => child.offsetTop)).size)).toBe(1);
  await expect(arena.locator('.gate-defense-step:not(.gate-defense-marker)')).toHaveCount(14);
  await expect(page.locator('#enemy-board [data-x="2"][data-y="1"] .gate-defense-step')).toHaveText('8');
  await expect(page.locator('#enemy-board [data-x="3"][data-y="2"] .module-card')).toBeVisible();
  await expect(page.locator('#enemy-board [data-x="4"][data-y="2"] .module-card')).toBeVisible();
  const choices = page.locator('#gate-defense-choice');
  const laser = cards.filter({hasText:'Lazer'});
  const deployLaser = () => laser.evaluate(button => button.click());
  await deployLaser();
  const deployed = page.locator('#board .board-cell:not(.core-cell)[data-occupied="true"]');
  await expect(deployed).toHaveCount(1);
  const [x, y] = await deployed.evaluate(cell => [cell.dataset.x, cell.dataset.y]);
  const vacated = page.locator(`#board .board-cell[data-x="${x}"][data-y="${y}"]`);
  const remove = page.locator('#gate-defense-remove');
  await remove.click();
  await expect(remove).toHaveAttribute('aria-pressed', 'true');
  await vacated.click();
  await expect(vacated).toHaveAttribute('data-occupied', 'false');
  await expect(remove).toHaveText('Yerine bir kart seç');
  await deployLaser();
  await expect(vacated).toHaveAttribute('data-occupied', 'true');
  await expect(remove).toHaveText('Modül sök');
  await expect(laser).toBeEnabled();
  await deployLaser();
  await expect(deployed).toHaveCount(2);
  const merge = page.locator('#gate-defense-merge');
  const mergePanel = page.locator('#gate-defense-merge-panel');
  await merge.click();
  await vacated.click();
  await page.locator(`#board .board-cell[data-occupied="true"]:not(.core-cell):not([data-x="${x}"][data-y="${y}"])`).click();
  await expect(mergePanel).toContainText('Lazer · Sv. 1 → 2 · 3 Akım');
  expect(await mergePanel.evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
  expect(await mergePanel.evaluate(node => Number(getComputedStyle(node).zIndex)
    > Number(getComputedStyle(document.querySelector('#battle-effect-layer')).zIndex))).toBe(true);
  await mergePanel.getByRole('button', {name:'Onayla'}).click();
  await expect(mergePanel).toBeHidden();
  await expect(deployed).toHaveCount(1);
  await expect(vacated.locator('.gate-defense-module-level')).toHaveText('Sv.2');
  const deadline = Date.now() + 32_000;
  let attacks = 0;
  while (!(await choices.isVisible()) && Date.now() < deadline) {
    if (await laser.isEnabled()) {
      await deployLaser();
      attacks += 1;
    }
    await choices.waitFor({state:'visible', timeout:1000}).catch(() => {});
  }
  expect(attacks).toBeGreaterThan(0);
  await expect(choices).toBeVisible();
  await expect(choices.getByRole('button')).toHaveCount(2);
  await expect(hud).toContainText('Seviye 2');
  await expect(hud).toContainText(/İmha [5-9]\/10/);
  await expect(laser).toBeDisabled();
  const read = () => page.evaluate(async path => (await (await fetch(path)).json()).snapshot, `${endpoint}/snapshot`);
  const paused = await read();
  const enemy = Object.values(paused.players).find(player => player.player_id !== snapshot.viewer_player_id);
  const surviving = enemy.modules.filter(unit => unit.status === 'active');
  expect(surviving.length).toBeGreaterThan(0);
  expect(surviving.every(unit => unit.level === 2)).toBe(true);
  await page.screenshot({path:info.outputPath('gate-defense-boost-320-tr.png')});

  await page.setViewportSize({width:393,height:852});
  await page.evaluate(() => GridshardI18n.apply('en'));
  await expect(choices.getByRole('heading')).toHaveText('Choose a boost');
  await expect(gate).toHaveText('Gate');
  await expect(choices.getByRole('button')).toHaveCount(2);
  expect(await choices.evaluate(node => node.scrollWidth <= node.clientWidth)).toBe(true);
  await page.screenshot({path:info.outputPath('gate-defense-boost-393-en.png')});
  expect((await read()).elapsed_ms).toBe(paused.elapsed_ms);
  await choices.getByRole('button', {name:'Gain Current'}).click();
  await expect(choices).toBeHidden();
  await expect.poll(async () => (await read()).elapsed_ms).toBeGreaterThan(paused.elapsed_ms);
  const current = await read();
  expect(current.gate_defense.offers).toEqual([]);
  const before = paused.players[snapshot.viewer_player_id];
  expect(current.players[snapshot.viewer_player_id].current).toBeGreaterThanOrEqual(Math.min(before.current + 2, before.current_cap));

  const forfeited = await page.evaluate(async ({endpoint, owner}) => (await fetch(`${endpoint}/commands`, {
    method:'POST', headers:{'content-type':'application/json'},
    body:JSON.stringify({player_id:owner, kind:'forfeit_battle', payload:{}}),
  })).ok, {endpoint, owner:snapshot.viewer_player_id});
  expect(forfeited).toBe(true);
  await expect(page.locator('#gate-defense-result')).toBeVisible();
  await expect(page.locator('#gate-defense-result-scores')).toContainText(/\d+ kills/);
  await page.locator('#post-match-continue').click();
  await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'events');
  await expect(arena).not.toHaveClass(/gate-defense-arena/);
});

test('Gate Defense ends at three breaches while the core is still alive', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_GATE_DEFENSE !== '1', 'Owned loopback pilot only');
  const {session_id, snapshot} = await openGateBattle(page);
  await expect(page.locator('#gate-defense-result')).toBeVisible({timeout:22_000});
  await expect(page.locator('#gate-defense-result-title')).toHaveText('Kapı üç kez aşıldı');
  await expect(page.locator('#gate-defense-result-scores')).toContainText('3/3 ihlal');
  await expect(page.locator('#post-match-scoreboard')).toBeHidden();
  const final = await page.evaluate(async id => (await (await fetch(`/local-ai/gate-defense/sessions/${id}/snapshot`)).json()).snapshot,
    session_id);
  expect(final.finish_reason).toBe('gate_breach_limit');
  expect(final.players[snapshot.viewer_player_id].modules.find(unit => unit.definition_id === 'core').hp).toBeGreaterThan(0);
  await page.screenshot({path:info.outputPath('gate-defense-three-breaches-320-tr.png')});
});
