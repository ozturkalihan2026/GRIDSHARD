const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');

test('Sinyal Hattı plays all three zones with tap and explicit drop, then remembers both rewards', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_S10_DAY !== '21', 'Requires the staged Season 10 fourth week');
  test.setTimeout(100_000);
  const touch = info.project.name === 'android-chrome-emulated';
  await page.setViewportSize({width:touch ? 320 : 393, height:740});
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1', 'complete'));
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.locator('button[data-open-screen="events"]:visible').click();
  const tile = page.locator('.activity-tile.activity-signal-line');
  await expect(tile.locator('.activity-schedule-window')).toContainText('2027');
  await tile.getByRole('button').click();
  await expect(page.locator('#signal-line-deck li')).toHaveCount(6);
  await expect(page.locator('#signal-line-rewards').getByRole('img')).toHaveCount(3);
  await expect(page.locator('#signal-line-rewards')).toContainText('35 saniye içinde tamamla');
  await page.screenshot({path:info.outputPath('sinyal-hatti-etkinlik.png')});
  await page.locator('#signal-line-start').click();
  const shelf = module => page.locator('#module-shelf [data-definition-id="' + module + '"]');
  const cell = (x,y) => page.locator('#board [data-x="'+x+'"][data-y="'+y+'"]');
  await shelf('barrier').click();
  await expect(cell(1,0).locator('[data-device="barrier"]')).toBeVisible();
  const second = cell(4,1);
  await expect(second).toHaveAttribute('data-signal-state', /next|active/, {timeout:25_000});
  const card = await shelf('armor').boundingBox();
  const target = await second.boundingBox();
  const from = {x:card.x+card.width/2,y:card.y+card.height/2};
  const to = {x:target.x+target.width/2,y:target.y+target.height/2};
  if (touch) {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[from]});
    for (let step=1; step<=10; step++) {
      const point = {x:from.x+(to.x-from.x)*step/10,y:from.y+(to.y-from.y)*step/10};
      await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[point]});
    }
    await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  } else {
    await page.mouse.move(from.x,from.y);
    await page.mouse.down();
    await page.mouse.move(to.x,to.y,{steps:10});
    await page.mouse.up();
  }
  await expect(second.locator('[data-device="armor"]')).toBeVisible();
  await page.screenshot({path:info.outputPath('sinyal-hatti-devre.png')});
  await expect(cell(1,2)).toHaveAttribute('data-signal-state', /next|active/, {timeout:25_000});
  await shelf('shield').click();
  await expect(cell(1,2).locator('[data-device="shield"]')).toBeVisible();
  await expect(page.locator('#signal-line-result')).toContainText('3/3', {timeout:25_000});
  await expect(page.locator('#fixed-event-result').getByRole('img')).toHaveCount(3);
  await expect(page.locator('#fixed-event-result')).toContainText('65');
  await page.screenshot({path:info.outputPath('sinyal-hatti-odul.png')});
  await page.locator('#post-match-continue').click();
  await expect(page.locator('#signal-line-rewards').getByText('Ödül alındı')).toHaveCount(2);
});

test('Sezon 11 desktop battle uses the regular battle score and returns to the menu', async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_S11_DAY !== '21' || info.project.name !== 'desktop-chromium',
    'Requires the staged Season 11 fourth week on desktop Chromium');
  test.setTimeout(100_000);
  const mediaFailures = [];
  page.on('requestfailed', request => {
    if (/battle_v250_/.test(request.url())) mediaFailures.push(request.failure()?.errorText);
  });
  await page.addInitScript(() => {
    localStorage.setItem('gridshard.tutorial.v1', 'complete');
    let director;
    Object.defineProperty(window, 'GridshardAudioDirector', {
      configurable:true, get:() => director,
      set:value => {
        director = new Proxy(value, {construct(target, args, newTarget) {
          return window.reviewDirector = Reflect.construct(target, args, newTarget);
        }});
      },
    });
  });

  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await expect.poll(() => page.evaluate(() => window.reviewDirector?._followupSeasonMusic)).toBe(true);
  await page.locator('button[data-open-screen="events"]:visible').click();
  await page.locator('.activity-tile.activity-signal-line button').click();
  await page.locator('#signal-line-start').click();
  await expect.poll(() => page.evaluate(() => window.reviewDirector?.battleLayerTracks.filter(t => t._source).length))
    .toBe(7);
  const audio = await page.evaluate(async () => {
    const d = window.reviewDirector;
    const tracks = d.battleLayerTracks;
    const startSpread = Math.max(...tracks.map(t => t._startedAt)) - Math.min(...tracks.map(t => t._startedAt));
    d.setState('battle');
    const normal = tracks.map(t => t.volume);
    d.setState('battle_pressure');
    const pressure = tracks.map(t => t._gridshardLayer.id);
    d.setState('critical_core');
    const continuous = tracks === d.battleLayerTracks && d.criticalLayerTrack === tracks[6];
    const music = d._musicContext.createAnalyser();
    const sfx = d._musicContext.createAnalyser();
    d._musicOutputNode.connect(music);
    d._sfxTrimNode.connect(sfx);
    const musicBuffer = new Float32Array(music.fftSize);
    const sfxBuffer = new Float32Array(sfx.fftSize);
    await d._loadAudioBuffer(window.GRIDSHARD_SFX_CUES.laser_fire.asset);
    const when = d._musicContext.currentTime + .05;
    for (const track of tracks) track.startAt(track._buffer, when, track.duration - .6);
    // The arena can already have fired, so reserve this measurement's cue slot.
    d._sfxLastTriggeredAt.delete('laser_fire');
    d._routineSfxStarts = [];
    const cue = d.triggerCue('laser_fire');
    let mixedFrames = 0;
    const wrapped = await new Promise(resolve => {
      const began = performance.now();
      const inspect = () => {
        music.getFloatTimeDomainData(musicBuffer);
        sfx.getFloatTimeDomainData(sfxBuffer);
        if (musicBuffer.some(x => Math.abs(x) > .002) && sfxBuffer.some(x => Math.abs(x) > .002)) mixedFrames += 1;
        if (performance.now() - began > 1100) return resolve(tracks.every(t => t.currentTime < 1.2));
        requestAnimationFrame(inspect);
      };
      requestAnimationFrame(inspect);
    });
    d._musicOutputNode.disconnect(music);
    d._sfxTrimNode.disconnect(sfx);
    return {startSpread, normal, pressure, continuous, wrapped, mixedFrames, cueStarted:await cue.playback,
            cueSuppression:cue.suppression,
            tracks:tracks.map(t => ({asset:t._gridshardAsset, duration:t.duration}))};
  });
  await info.attach('season-11-desktop-battle-audio', {body:JSON.stringify(audio, null, 2), contentType:'application/json'});
  expect(audio).toMatchObject({startSpread:0, continuous:true, wrapped:true, cueStarted:true});
  expect(audio.mixedFrames).toBeGreaterThan(0);
  expect(audio.tracks).toHaveLength(7);
  for (const track of audio.tracks) {
    expect(track.asset).toContain('battle_v250_');
    expect(track.duration).toBeCloseTo(30, 2);
  }
  expect(mediaFailures).toEqual([]);

  const shelf = id => page.locator(`#module-shelf [data-definition-id="${id}"]`);
  await shelf('barrier').click();
  for (const [id, x, y] of [['armor', 0, 1], ['shield', 2, 0]]) {
    await expect(page.locator(`#board [data-x="${x}"][data-y="${y}"]`))
      .toHaveAttribute('data-signal-state', /next|active/, {timeout:25_000});
    await shelf(id).click();
  }
  await expect(page.locator('#signal-line-result')).toContainText('3/3', {timeout:25_000});
  await expect.poll(() => page.evaluate(() => window.reviewDirector?.state)).toBe('victory');
  await expect.poll(() => page.evaluate(() => window.reviewDirector?.battleLayerTracks.length)).toBe(0);
  await page.screenshot({path:info.outputPath('sinyal-hatti-s11-pc-sonuc.png')});
  await page.locator('#post-match-continue').click();
  await expect.poll(() => page.evaluate(() => window.reviewDirector?.currentTrack?._gridshardAsset)).toContain('/menu_');
});
