const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test.use({deviceScaleFactor:2});

test('Kilit Denemesi reserves Current before a second shelf tap can spend it', async ({page}) => {
  test.skip(process.env.GRIDSHARD_E2E_LOCK_TRIAL !== '1', 'Uses an isolated Season 9 window');
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.setViewportSize({width:393, height:740});
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.locator('button[data-open-screen="events"]:visible').click();
  await page.locator('.activity-tile.activity-lock-trial button').click();
  await page.locator('#lock-trial-start').click();

  const shelf = id => page.locator(`#module-shelf [data-definition-id="${id}"]`);
  const meter = page.locator('#shelf-credit-value');
  await shelf('shield').click();
  await expect(page.locator('#board [data-device="shield"]')).toBeVisible();
  await expect(meter).toHaveText('4 / 12');
  const pulse = shelf('pulse_cannon');
  await expect(pulse).toBeEnabled();
  let release;
  const waitForRelease = new Promise(resolve => { release = resolve; });
  const commands = [];
  await page.route('**/local-ai/sessions/*/commands', async route => {
    const id = route.request().postDataJSON()?.payload?.definition_id;
    commands.push(id);
    if (id === 'lock_cannon') await waitForRelease;
    await route.continue();
  });
  try {
    const immediate = await page.evaluate(() => {
      const meter = document.getElementById('shelf-credit-value');
      const before = parseInt(meter.textContent, 10);
      document.querySelector('#module-shelf [data-definition-id="lock_cannon"]').click();
      const second = document.querySelector('#module-shelf [data-definition-id="pulse_cannon"]');
      second.click();
      return {before, after:parseInt(meter.textContent, 10), disabled:second.disabled};
    });
    expect(immediate.after).toBe(immediate.before - 4);
    expect(immediate.after).toBeLessThan(3);
    expect(immediate.disabled).toBe(true);
    await expect(pulse).toBeDisabled();
    await expect.poll(() => commands).toEqual(['lock_cannon']);
  } finally {
    release();
  }
  await expect(page.locator('#board [data-device="lock_cannon"]')).toBeVisible();
  await expect(pulse).toBeEnabled({timeout:15_000});
  await pulse.click();
  await expect(page.locator('#board [data-device="pulse_cannon"]')).toBeVisible();
  expect(commands).toEqual(['lock_cannon', 'pulse_cannon']);
});

async function expectSameIconBox(first, second) {
  await expect(first).toBeVisible();
  await expect(second).toBeVisible();
  const [a, b] = await Promise.all([first.boundingBox(), second.boundingBox()]);
  expect(Math.abs(a.width - b.width)).toBeLessThanOrEqual(1);
  expect(Math.abs(a.height - b.height)).toBeLessThanOrEqual(1);
}

test('Kilit Denemesi shows one readable aim and pays its qualifying win', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_LOCK_TRIAL !== '1', 'Uses an isolated Season 9 window');
  test.setTimeout(110_000);
  await page.addInitScript(() => {
    localStorage.setItem('gridshard.tutorial.v1', 'complete');
    let director;
    Object.defineProperty(window, 'GridshardAudioDirector', {
      get: () => director,
      set: value => {
        director = value;
        const trigger = value.prototype.triggerCue;
        window.lockTrialCues = [];
        value.prototype.triggerCue = function (cue, ...args) {
          const result = trigger.call(this, cue, ...args);
          if (String(cue).startsWith('lock_cannon_')) {
            result.playback?.then(played => { if (played) window.lockTrialCues.push(cue); });
          }
          return result;
        };
      },
    });
  });
  const width = info.project.name === 'desktop-chromium' ? 393 : 320;
  await page.setViewportSize({width, height:740});
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.evaluate(() => document.querySelector('button[data-open-screen="events"]').click());
  const tile = page.locator('.activity-tile.activity-lock-trial');
  await expect(tile.locator('.activity-schedule-window')).toContainText('2027');
  await tile.getByRole('button').click();
  const deck = page.locator('#lock-trial-deck');
  const reward = page.locator('#lock-trial-reward');
  await expect(deck.locator('li')).toHaveCount(6);
  await expectSameIconBox(deck.locator('[data-module-art="lock_cannon"]'), deck.locator('[data-module-art="laser"]'));
  await expect(reward.getByRole('img')).toHaveCount(2);
  await info.attach('kilit-denemesi', {body: await page.screenshot({path: info.outputPath('kilit-denemesi.png')}), contentType:'image/png'});

  const opened = page.waitForResponse(response => response.url().endsWith('/local-ai/sessions') &&
    response.request().method() === 'POST');
  await page.locator('#lock-trial-start').click();
  const response = await opened;
  expect(response.ok(), await response.text()).toBe(true);
  const {session_id, snapshot} = await response.json();
  expect(snapshot).toMatchObject({match_type:'lock_trial', normalized:true, ranked_eligible:false});
  await expect(page.locator('#core-power-button')).toHaveText('Kapalı');
  const hitCount = page.locator('#lock-trial-count');
  await expect(hitCount).toHaveText('Kilit isabeti · 0/1');
  const aiming = page.locator('#lock-trial-aim');
  await expect(aiming).toBeHidden();
  const shelfCard = id => page.locator(`.deck-module-card[data-definition-id="${id}"]`);
  await expectSameIconBox(shelfCard('lock_cannon').locator('.module-device-icon'), shelfCard('laser').locator('.module-device-icon'));

  const finalResponse = page.waitForResponse(async result => {
    if (!result.ok() || !result.url().includes(`/${session_id}/snapshot`)) return false;
    const state = (await result.json()).snapshot;
    return state?.status === 'finished' && !state.result_delivery_pending;
  }, {timeout:90_000});
  async function deploy(id) {
    const card = shelfCard(id);
    await expect(card).toHaveAttribute('data-playable', 'true', {timeout:17_000});
    await card.click();
  }
  await deploy('lock_cannon');
  const lockRig = page.locator('.module-device-rig[data-device="lock_cannon"]');
  await expect(lockRig).toHaveAttribute('data-heading', /^y(0\d|1[0-5])$/);
  await expect(lockRig.locator('.module-recoil-pedestal')).toHaveAttribute('src', /lock_cannon-y\d\d\.webp$/);
  await deploy('shield');
  await expect(aiming).toBeVisible({timeout:12_000});
  const view = await page.evaluate(() => {
    const indicator = document.querySelector('#lock-trial-aim');
    const target = document.querySelector('.board-cell.lock-aim-target');
    return {
      caption:indicator.textContent.trim(),
      ticks:indicator.querySelectorAll('i').length,
      outline:target && getComputedStyle(target).outlineStyle,
      overlayCount:document.querySelectorAll('.module-device-billboard .lock-aim-mark').length,
      belowBoard:indicator.getBoundingClientRect().top >= document.querySelector('#board').getBoundingClientRect().bottom,
    };
  });
  await info.attach('nisan', {body: await page.screenshot({path: info.outputPath('nisan.png')}), contentType:'image/png'});
  expect(view).toEqual({caption:'Nişan', ticks:3, outline:'dashed', overlayCount:0, belowBoard:true});
  await expect(hitCount).toHaveText('Kilit isabeti · 1/1', {timeout:16_000});
  await expect.poll(() => page.evaluate(() => [...new Set(window.lockTrialCues)]), {timeout:5_000})
    .toEqual(expect.arrayContaining(['lock_cannon_normal', 'lock_cannon_aim', 'lock_cannon_release']));
  await deploy('laser');
  await expectSameIconBox(page.locator('.module-device-rig[data-device="lock_cannon"]'),
    page.locator('.module-device-rig[data-device="laser"]').first());
  await deploy('pulse_cannon');
  const playerBoard = page.locator('#board');
  for (const id of ['lock_cannon', 'laser', 'pulse_cannon']) {
    const head = playerBoard.locator(`.module-device-rig[data-device="${id}"] .module-layer-head`).first();
    await expect(head).toBeVisible();
    await expect.poll(() => head.evaluate(image => [image.naturalWidth, image.naturalHeight])).toEqual([384, 384]);
  }
  const boardBox = await playerBoard.boundingBox();
  await info.attach('devrede-yan-yana', {
    body:await page.screenshot({
      path:info.outputPath('devre.png'),
      clip:{x:boardBox.x - 12, y:boardBox.y - 24, width:boardBox.width + 24, height:boardBox.height + 36},
    }),
    contentType:'image/png',
  });
  await deploy('laser');
  await deploy('laser');
  const final = (await (await finalResponse).json()).snapshot;
  expect(final.winner_player_id).toBe(snapshot.viewer_player_id);
  expect(final.event_reward.contents).toEqual({circuit_credits:40, flux_shards:4});
  await expect(page.locator('#lock-trial-result')).toHaveText('Kilit isabeti tamamlandı.');
  await expect(page.locator('#fixed-event-result').getByRole('img')).toHaveCount(2);
  await page.locator('#post-match-continue').click();
  await expect(reward).toContainText('Ödül alındı');
});
