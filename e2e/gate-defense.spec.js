const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

async function openGateBattle(page, {daily=false} = {}) {
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width:320,height:700});
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  await page.locator('[data-open-screen="activity-gate-defense"]').click();
  const entry = page.locator('#gate-defense-pilot-card');
  await expect(entry).toBeVisible();
  const milestones = entry.getByRole('region', {name:'Ödül Eşikleri'});
  await expect(milestones.getByRole('heading', {name:'60 saniye dayan'})).toBeVisible();
  await expect(milestones.getByRole('heading', {name:'90 saniye dayan'})).toBeVisible();
  const starting = page.waitForResponse(response => response.url().endsWith('/local-ai/gate-defense/sessions')
    && response.request().method() === 'POST');
  const start = daily
    ? page.locator('#gate-daily-card').getByRole('button', {name:'Sıralamalı koşuya gir'})
    : entry.getByRole('button', {name:'Savaşa gir'});
  await start.click();
  const response = await starting;
  expect(response.ok()).toBe(true);
  return response.json();
}

async function dragModule(page, source, destination) {
  let from;
  await expect.poll(async () => Boolean(from = await source.boundingBox())).toBe(true);
  const x = from.x + from.width / 2;
  const y = from.y + from.height / 2;
  const touch = await page.evaluate(() => navigator.maxTouchPoints > 0)
    ? await page.context().newCDPSession(page) : null;
  const send = (type, coordinates = {}) => touch.send('Input.dispatchTouchEvent', {
    type, touchPoints:type === 'touchEnd' ? [] : [coordinates],
  });
  try {
    if (touch) {
      await send('touchStart', {x, y});
      await send('touchMove', {x, y:y - 14});
    } else {
      await page.mouse.move(x, y);
      await page.mouse.down();
      await page.mouse.move(x, y - 14, {steps:3});
    }
    await expect(page.locator('.gate-defense-drag-ghost')).toBeVisible();
    let to;
    await expect.poll(async () => Boolean(to = await destination.boundingBox())).toBe(true);
    const target = {x:to.x + to.width / 2, y:to.y + to.height / 2};
    if (touch) {
      await send('touchMove', target);
      await send('touchEnd');
    } else {
      await page.mouse.move(target.x, target.y, {steps:5});
      await page.mouse.up();
    }
  } finally {
    await touch?.detach();
  }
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
  await expect(cards.locator('.gate-defense-module-level[data-level="1"]')).toHaveCount(6);
  expect(new Set(own.battle_pool_ids).size).toBe(6);
  const attackCards = await cards.evaluateAll(nodes => nodes.map(card => ({
    definition: card.dataset.definitionId,
    category: card.dataset.category,
    cost: Number(card.querySelector('.current-cost-badge').textContent.replace('ϟ', '').trim()),
  })));
  expect(attackCards.every(card => card.category === 'saldırı')).toBe(true);
  expect(attackCards.map(card => card.definition)).toEqual(own.battle_pool_ids);
  const hud = page.locator('#gate-defense-hud');
  await expect(hud).toContainText('Aşama 1');
  await expect(hud).toContainText('İhlal 0/3');
  expect(await hud.evaluate(node => new Set([...node.children].map(child => child.offsetTop)).size)).toBe(1);
  await expect(arena.locator('.gate-defense-step:not(.gate-defense-marker)')).toHaveCount(14);
  await expect(page.locator('#enemy-board [data-x="2"][data-y="1"] .gate-defense-step')).toHaveText('8');
  await expect(page.locator('#enemy-board .gate-defense-module-level').first()).toHaveText('Sv.1');
  const choices = page.locator('#gate-defense-choice');
  const cheapest = attackCards.reduce((first, next) => next.cost < first.cost ? next : first);
  const attackCard = page.locator(`.deck-module-card[data-definition-id="${cheapest.definition}"]`);
  const waitForMergeCurrent = () => expect.poll(async () => Number(await page.locator('#battle-current-bar').getAttribute('aria-valuenow')))
    .toBeGreaterThanOrEqual(cheapest.cost);
  const deployAttack = async () => {
    await expect(attackCard).toHaveAttribute('data-playable', 'true');
    await attackCard.evaluate(button => button.click());
  };
  await deployAttack();
  const deployed = page.locator('#board .board-cell:not(.core-cell)[data-occupied="true"]');
  await expect(deployed).toHaveCount(1);
  await expect(deployed.locator('.gate-defense-module-level')).toHaveText('Sv.1');
  const [x, y] = await deployed.evaluate(cell => [cell.dataset.x, cell.dataset.y]);
  const vacated = page.locator(`#board .board-cell[data-x="${x}"][data-y="${y}"]`);
  await expect(arena.getByRole('button', {name:'Modül sök'})).toHaveCount(0);
  await expect(arena.getByRole('button', {name:'Birleştir'})).toHaveCount(0);
  await dragModule(page, vacated.locator('.module-card'), page.locator('#gate-defense-removal-zone'));
  await expect(vacated).toHaveAttribute('data-occupied', 'false');
  await expect(vacated).toHaveClass(/gate-defense-replacement/);
  await deployAttack();
  await expect(vacated).toHaveAttribute('data-occupied', 'true');
  await waitForMergeCurrent();
  await dragModule(page, attackCard, vacated);
  await expect(vacated.locator('.gate-defense-upgrade-arrow')).toBeVisible();
  await expect(vacated.locator('.gate-defense-module-level')).toHaveText('Sv.2');
  await expect(deployed).toHaveCount(1);
  await deployAttack();
  await expect(deployed).toHaveCount(2);
  const second = deployed.filter({has:page.locator('.gate-defense-module-level[data-level="1"]')});
  await waitForMergeCurrent();
  await dragModule(page, attackCard, second);
  await expect(second).toHaveCount(0);
  const source = page.locator(`#board .board-cell[data-occupied="true"]:not(.core-cell):not([data-x="${x}"][data-y="${y}"])`);
  await waitForMergeCurrent();
  await dragModule(page, source.locator('.module-card'), vacated);
  await expect(deployed).toHaveCount(1);
  await expect(vacated.locator('.gate-defense-module-level')).toHaveText('Sv.3');
  await expect(vacated.locator('.gate-defense-upgrade-arrow')).toBeVisible();
  const deadline = Date.now() + 32_000;
  while (!(await choices.isVisible()) && Date.now() < deadline) {
    if (await attackCard.getAttribute('data-playable') === 'true') {
      await deployAttack();
    }
    await choices.waitFor({state:'visible', timeout:1000}).catch(() => {});
  }
  await expect(choices).toBeVisible();
  await expect(choices.getByRole('button')).toHaveCount(2);
  await expect(hud).toContainText(/Aşama \d+/);
  await expect(cards.locator('.gate-defense-module-level[data-level="1"]')).toHaveCount(6);
  await expect(attackCard).toBeDisabled();
  const read = () => page.evaluate(async path => (await (await fetch(path)).json()).snapshot, `${endpoint}/snapshot`);
  const paused = await read();
  expect(paused.elapsed_ms).toBe(20_000);
  const enemy = Object.values(paused.players).find(player => player.player_id !== snapshot.viewer_player_id);
  const surviving = enemy.modules.filter(unit => unit.status === 'active');
  expect(surviving.length).toBeGreaterThan(0);
  expect(surviving.every(unit => unit.category === 'savunma'
    && unit.level === paused.gate_defense.level)).toBe(true);
  expect(surviving.some(unit => unit.x === 4 && unit.y === 2)).toBe(true);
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
  await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'activity-gate-defense');
  await expect(arena).not.toHaveClass(/gate-defense-arena/);
});

test('Gate Defense ends at three breaches while the core is still alive', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_GATE_DEFENSE !== '1', 'Owned loopback pilot only');
  test.setTimeout(150_000);
  const {session_id, snapshot} = await openGateBattle(page);
  const choices = page.locator('#gate-defense-choice');
  await expect(choices).toBeVisible({timeout:45_000});
  await choices.getByRole('button').first().click();
  await expect(choices).toBeHidden();
  await expect(page.locator('#gate-defense-result')).toBeVisible({timeout:45_000});
  await expect(page.locator('#gate-defense-result-title')).toHaveText('Kapı üç kez aşıldı');
  await expect(page.locator('#gate-defense-result-scores')).toContainText('3/3 ihlal');
  await expect(page.locator('#gate-defense-result-scores')).toContainText('32 sn dayanma');
  await expect(page.locator('#post-match-scoreboard')).toBeHidden();
  const final = await page.evaluate(async id => (await (await fetch(`/local-ai/gate-defense/sessions/${id}/snapshot`)).json()).snapshot,
    session_id);
  expect(final.finish_reason).toBe('gate_breach_limit');
  expect(final.elapsed_ms).toBe(32_000);
  expect(final.players[snapshot.viewer_player_id].modules.find(unit => unit.definition_id === 'core').hp).toBeGreaterThan(0);
  await page.screenshot({path:info.outputPath('gate-defense-three-breaches-320-tr.png')});
});

test('Daily Run shows the real ranked result and the three podium rewards', async ({page}) => {
  test.skip(process.env.GRIDSHARD_E2E_GATE_DEFENSE !== '1', 'Owned loopback pilot only');
  test.setTimeout(150_000);
  const {snapshot} = await openGateBattle(page, {daily:true});
  expect(snapshot.gate_defense.daily_day).toBe('2027-05-31');
  const choices = page.locator('#gate-defense-choice');
  await expect(choices).toBeVisible({timeout:45_000});
  await choices.getByRole('button').first().click();
  await expect(page.locator('#gate-defense-result-scores')).toContainText('32 sn dayanma', {timeout:45_000});
  await page.locator('#post-match-continue').click();
  await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'activity-gate-defense');
  const daily = page.locator('#gate-daily-card');
  await expect(daily.getByRole('heading', {name:'Günün Koşusu'})).toBeVisible();
  await expect(daily.locator('[data-gate-daily-position]')).toHaveText('Sıran 1');
  await expect(daily.locator('[data-gate-daily-rows] .is-current-player')).toContainText('32 sn');
  await daily.getByText('Sıralama Ödülleri', {exact:true}).click();
  for (const amount of [150, 100, 75]) {
    await expect(daily.getByRole('img', {name:`Devre Kredisi +${amount}`})).toBeVisible();
  }
  await expect(daily.getByRole('img', {name:/Kapı Nöbetçisi/})).toBeVisible();
});
