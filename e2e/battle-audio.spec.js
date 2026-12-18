const {test,expect}=require('@playwright/test');
const {waitForParticipantReady}=require('./ui-helpers');

test('the menu shows the current track on each real playlist change', async ({page, browserName}) => {
  test.skip(process.platform === 'win32' && browserName === 'webkit', 'Windows WebKit has no reliable media playback');
  await page.addInitScript(() => {
    let constructor;
    Object.defineProperty(window, 'GridshardAudioDirector', {
      get: () => constructor,
      set: value => {
        constructor = new Proxy(value, {construct(target, args, newTarget) {
          return window.menuAudioDirector = Reflect.construct(target, args, newTarget);
        }});
      },
    });
  });
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page);
  await page.mouse.click(4, 4);
  await expect.poll(() => page.evaluate(() => {
    const track = window.menuAudioDirector?.currentTrack;
    return Boolean(track && !track.paused && Number.isFinite(track.duration));
  })).toBe(true);

  const selected = await page.evaluate(() => {
    const director = window.menuAudioDirector;
    const current = director.currentTrack;
    const next = director._menuPlaylist[(director._menuPlaylistIndex + 1) % director._menuPlaylist.length];
    current.currentTime = current.duration - .5;
    return {next, advanced:director._checkMenuAdvance()};
  });
  expect(selected.advanced).toBe(true);
  const titles = {
    menu_v8_01_durgun_devre:'Durgun Devre', menu_v8_02_akim_hatti:'Akım Hattı',
    menu_v8_03_cekirdek_odasi:'Çekirdek Odası', menu_v250_devrenin_ufku:'Devrenin Ufku',
    menu_v270_derin_devre:'Derin Devre',
  };
  const card = page.locator('#menu-now-playing');
  await expect(card).toHaveAttribute('data-visible', 'true');
  await expect(card).toContainText('Şimdi çalıyor');
  await expect(card.locator('strong')).toHaveText(titles[selected.next.split('/').pop().replace('.wav', '')]);
  await expect(card).toHaveCSS('pointer-events', 'none');
  const box = await card.boundingBox();
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(await page.evaluate(() => innerWidth));
  await expect(card).not.toHaveAttribute('data-visible', 'true', {timeout:6500});

  await page.evaluate(async () => {
    const director = window.menuAudioDirector;
    director.setAppActive(false);
    director.setAppActive(true);
    await director.unlock();
  });
  await expect(card).not.toHaveAttribute('data-visible', 'true');
});

test('Bakır Şafak streams a mobile codec and keeps its place through deck preparation', async ({page, browserName}, info) => {
  const master = './assets/audio/menu_v2110_bakir_safak.wav';
  await page.route('**/audio-review', route => route.fulfill({contentType:'text/html', body:
    '<!doctype html><button id="listen">Play</button><script src="/src/gridshard-audio-formats.js"></script>' +
    '<script src="/src/gridshard-audio.js"></script>'}));
  await page.route('**/menu_v2110_bakir_safak.wav', route => route.fulfill({status:404}));
  await page.goto('/audio-review');
  const hasWebAudio = await page.evaluate(() => Boolean(window.AudioContext || window.webkitAudioContext));
  test.skip(!hasWebAudio && process.platform === 'win32' && browserName === 'webkit',
    'The Windows WebKit test browser has no AudioContext');
  await page.evaluate(track => {
    document.querySelector('#listen').addEventListener('click', () => {
      const director = window.copperDawnReview = new GridshardAudioDirector({followupSeasonMusic:false});
      director.setCopperDawnMusic(true);
      director._menuPlaylistIndex = director._menuPlaylist.indexOf(track) - 1;
      director.setState('menu');
      void director.unlock();
    }, {once:true});
  }, master);
  await page.locator('#listen').click();
  await expect.poll(() => page.evaluate(() => window.copperDawnReview.currentTrack?.currentTime ?? 0)).toBeGreaterThan(.15);
  const result = await page.evaluate(async master => {
    const d = window.copperDawnReview;
    const before = d.currentTrack;
    const position = before.currentTime;
    const codec = new URL(gridshardResolveAudioAsset(master), location.href).pathname;
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    const decoded = [];
    for (const extension of ['ogg','m4a']) {
      const url = '/assets/audio/mobile/menu_v2110_bakir_safak.' + extension;
      const response = await fetch(url);
      if (!response.ok) throw new Error(url + ' failed to load');
      const supported = !!new Audio().canPlayType(extension === 'ogg' ? 'audio/ogg; codecs=vorbis' : 'audio/mp4; codecs=mp4a.40.2');
      if (supported) {
        const audio = await ctx.decodeAudioData(await response.arrayBuffer());
        decoded.push({extension, duration:audio.duration, channels:audio.numberOfChannels});
      }
    }
    await ctx.close();
    d.setState('pool');
    const retained = d.currentTrack === before && d.currentTrack.currentTime >= position;
    const pauseAt = d.currentTrack.currentTime;
    d.setAppActive(false);
    const paused = before.paused && d.currentTrack === null;
    d.setAppActive(true);
    const resumed = d.currentTrack;
    const resumedPosition = resumed.currentTime;
    d.setState('menu');
    const backToMenu = d.currentTrack === resumed;
    d.setPreferences({musicMuted:true});
    const muted = resumed.paused && d.currentTrack === null;
    d.setAppActive(false);
    return {codec, decoded, retained, paused, pauseAt, resumedPosition, resumedAsset:resumed._gridshardAsset, backToMenu, muted};
  }, master);
  await info.attach('bakir-safak-playback', {body:JSON.stringify(result, null, 2), contentType:'application/json'});
  expect(result.codec).toMatch(/\/mobile\/menu_v2110_bakir_safak\.(m4a|ogg)$/);
  expect(result.decoded.length).toBeGreaterThan(0);
  for (const codec of result.decoded) {
    expect(codec.duration).toBeCloseTo(120, 1);
    expect(codec.channels).toBe(2);
  }
  expect(result).toMatchObject({retained:true, paused:true, backToMenu:true, muted:true, resumedAsset:master});
  expect(Math.abs(result.resumedPosition - result.pauseAt)).toBeLessThan(.1);
});

test('compact audio settings retain music preferences without moving the battle dock', async ({page}, info) => {
 await page.goto('/?e2e=1',{waitUntil:'domcontentloaded'}); await waitForParticipantReady(page,60000);
 const openAudio = async () => {
  await page.locator('#lobby-menu-button').click();
  await page.locator('#lobby-menu [data-open-screen=settings]').click();
  await page.locator('[data-settings-tab=audio]').click();
 };
 await openAudio();
 await expect(page.locator('#settings-music')).toHaveValue('5');
 await expect(page.locator('#settings-battle-music')).toHaveValue('50');
 await expect(page.locator('#settings-music-value')).toHaveText('5%');
 await expect(page.locator('#settings-battle-music-value')).toHaveText('50%');
 await expect(page.locator('#settings-sound-value')).toHaveText('100%');
 await expect(page.locator('#settings-preview-music, #settings-preview-sfx')).toHaveCount(0);
 for (const width of [320,393]) {
  await page.setViewportSize({width,height:852});
  const geometry=await page.locator('#settings-panel-audio').evaluate(panel=>({
   overflow:document.documentElement.scrollWidth>innerWidth,
   toggles:[...panel.querySelectorAll('.settings-toggle')].map(n=>n.getBoundingClientRect().height),
   height:panel.getBoundingClientRect().height,
  }));
  expect(geometry.overflow).toBe(false);
  expect(geometry.toggles.every(h=>h>=44&&h<=48)).toBe(true);
  expect(geometry.height).toBeLessThan(340);
  await page.screenshot({path:info.outputPath(`compact-audio-${width}.png`)});
 }
 // Observe every animation frame through actual input, save and re-render;
 // comparing only the final positions would miss the reported spring.
 await page.evaluate(()=>{
  const dock=document.querySelector('#app-bottom-dock [data-open-screen="menu"]');
  window.__audioDockFrames=[];
  window.__audioDockTrack=true;
  const frame=()=>{window.__audioDockFrames.push(dock.getBoundingClientRect().top);if(window.__audioDockTrack)requestAnimationFrame(frame);};
  requestAnimationFrame(frame);
 });
 const save = page.waitForResponse(r=>r.request().method()==='PUT'&&/\/settings\//.test(r.url()));
 const verified = page.waitForResponse(r=>r.request().method()==='GET'&&/\/settings\//.test(r.url()));
 await page.locator('#settings-music').fill('38');
 await expect(page.locator('#settings-music-value')).toHaveText('38%');
 expect((await (await save).json()).music_volume).toBe(38);
 expect((await (await verified).json()).music_volume).toBe(38);
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 await expect(page.locator('#settings-battle-music')).toHaveValue('50');
 const battleSave=page.waitForResponse(r=>r.request().method()==='PUT'&&/\/settings\//.test(r.url()));
 const battleVerified=page.waitForResponse(r=>r.request().method()==='GET'&&/\/settings\//.test(r.url()));
 await page.locator('#settings-battle-music').fill('64');
 await expect(page.locator('#settings-battle-music-value')).toHaveText('64%');
 expect((await (await battleSave).json()).battle_music_volume).toBe(64);
 expect((await (await battleVerified).json()).music_volume).toBe(38);
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 const muteSave=page.waitForResponse(r=>r.request().method()==='PUT'&&/\/settings\//.test(r.url()));
 const muteVerified=page.waitForResponse(r=>r.request().method()==='GET'&&/\/settings\//.test(r.url()));
 await page.locator('#settings-sound-muted').check();
 expect((await (await muteSave).json()).sound_muted).toBe(true);
 expect((await (await muteVerified).json()).sound_muted).toBe(true);
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 const drift=await page.evaluate(()=>{
  window.__audioDockTrack=false;
  const f=window.__audioDockFrames;return Math.max(...f)-Math.min(...f);
 });
 expect(drift).toBeLessThan(1);
 await page.reload();await waitForParticipantReady(page,60000);await openAudio();
 await expect(page.locator('#settings-music')).toHaveValue('38');
 await expect(page.locator('#settings-battle-music')).toHaveValue('64');
 await expect(page.locator('#settings-music-value')).toHaveText('38%');
 await expect(page.locator('#settings-battle-music-value')).toHaveText('64%');
 await expect(page.locator('#settings-sound-muted')).toBeChecked();
});

test('all attack/core mobile sounds decode, reach the real mixer and retain AAC fallback and voice limits',async({page,browserName},info)=>{
 test.setTimeout(120000);
 const wavRequests=[],failures=[];
 page.on('request',r=>{if(/\/assets\/audio\/.*\.wav$/.test(r.url()))wavRequests.push(r.url());});
 page.on('pageerror',e=>failures.push(e.message));
 // Production removes these masters; the fallback must use the other shipped codec.
 await page.route(/\/assets\/audio\/(?!mobile\/).*\.wav$/,r=>r.fulfill({status:404,body:''}));
 await page.route('**/assets/audio/mobile/modules/arc_cannon.ogg',r=>r.fulfill({status:404,body:''}));
 await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
 const hasWebAudio=await page.evaluate(()=>typeof (window.AudioContext||window.webkitAudioContext)==='function');
 test.skip(!hasWebAudio&&process.platform==='win32'&&browserName==='webkit','This local Windows WebKit binary exposes no AudioContext; the macOS CI WebKit gate remains required.');
 expect(hasWebAudio).toBe(true);
 await page.locator('#lobby-menu-button').click();
 const result=await page.evaluate(async()=>{
  const d=new GridshardAudioDirector();d.setPreferences({soundVolume:1,musicVolume:0,soundMuted:false,musicMuted:true});
  d.state='battle';await d.unlock();
  if(!d._ensureAudioContext())throw new Error('AudioContext initialization: '+JSON.stringify(d._lastPlaybackError));
  const names=['laser_fire','pulse_cannon_fire','missile_fire',...['railgun','drone_bay','arc_cannon','plasma_mortar','quantum_repeater','burst_cannon','shield_breaker'].map(id=>'module_'+id),
    ...['resonance','guardian','overdrive','disruptor','capacitor','phoenix','quantum'].flatMap(id=>['core_'+id+'_activate','core_'+id+'_shot']),
    ...['shield','armor','barrier','reflector','guardian_dome','phase_armor','buffer_shield','last_bastion','virus','cleanser','speed_relay'].map(id=>'module_'+id),
    'repair_beam','amplifier_charge','emp'];
  const rows=[];
  for(const name of names){
   d._sfxLastTriggeredAt.clear();d._routineSfxStarts=[];d._lastSupportSfxAt=-Infinity;
   const cue=d.triggerCue(name),started=await cue.playback;
   const b=await d._loadAudioBuffer(cue.asset),data=b.getChannelData(0);
   let peak=0,power=0;for(const v of data){peak=Math.max(peak,Math.abs(v));power+=v*v;}
   rows.push({name,started,seconds:b.duration,peak,rms:Math.sqrt(power/data.length),source:cue.asset});
   d._stopActiveSfx();
  }
  d._sfxLastTriggeredAt.clear();d._routineSfxStarts=[];
  const density=['laser_fire','pulse_cannon_fire','module_railgun','missile_fire'].map(n=>d.triggerCue(n));
  await Promise.all(density.map(r=>r.playback));
  const budget=density.map(r=>({played:r.played,suppression:r.suppression}));
  // Render the existing buses/compressor with full music, three routine
  // starts per window and two genuine firing-core families. This is a
  // numerical local mix check, not a physical speaker listening claim.
  const offline=new OfflineAudioContext(2,44100*4,44100);
  const limiter=d._createMusicLimiter(offline);
  for(const layer of GRIDSHARD_BATTLE_LAYERS){
   const source=offline.createBufferSource(),gain=offline.createGain();
   source.buffer=await d._loadAudioBuffer(layer.asset);
   gain.gain.value=GRIDSHARD_AUDIO_MIX.musicBaseGain*GRIDSHARD_AUDIO_MIX.battleMusicGain*(layer.baseGain+layer.pressureGain);
   source.connect(gain);gain.connect(limiter);source.start(0);
  }
  const trim=offline.createGain();trim.connect(offline.destination);
  const compressor=d._createSfxCompressor(offline,trim);trim.gain.value=1/d._sfxMakeupGain;
  const bus=offline.createGain();bus.gain.value=GRIDSHARD_AUDIO_MIX.sfxBaseGain*GRIDSHARD_AUDIO_MIX.battleSfxGain;bus.connect(compressor);
  async function place(name,at){
   const source=offline.createBufferSource(),gain=offline.createGain();
   source.buffer=await d._loadAudioBuffer(GRIDSHARD_SFX_CUES[name].asset);gain.gain.value=d._cueGain(name);
   source.connect(gain);gain.connect(bus);source.start(at);
  }
  const routine=names.slice(0,10);
  for(let tick=0;tick<8;tick++) for(let voice=0;voice<3;voice++)await place(routine[(tick*3+voice)%routine.length],.2+tick*.42);
  for(const id of ['core_guardian','core_overdrive']){
   await place(id+'_activate',.1);
   for(let tick=0;tick<10;tick++)await place(id+'_shot',.4+tick*.3);
  }
  const rendered=await offline.startRendering();let mixPeak=0,clipped=0;
  for(let channel=0;channel<rendered.numberOfChannels;channel++)for(const v of rendered.getChannelData(channel)){
   mixPeak=Math.max(mixPeak,Math.abs(v));if(Math.abs(v)>=1)clipped++;
  }
  d.setPreferences({soundMuted:true});const muted=d.triggerCue('core_resonance_activate');
  d.setAppActive(false);const hidden=d.triggerCue('core_guardian_activate');
  return {rows,budget,mixPeak,clipped,muted:muted.played,hidden:hidden.played};
 });
 await info.attach('decoded-mobile-cue-matrix',{body:JSON.stringify(result,null,2),contentType:'application/json'});
 expect(result.rows).toHaveLength(38);expect(result.rows.every(r=>r.started)).toBe(true);
 expect(result.rows.every(r=>r.peak>0.05&&r.peak<0.55)).toBe(true);
 expect(result.budget.map(r=>r.played)).toEqual([true,true,true,false]);
 expect(result.budget[3].suppression).toBe('voice_limit');expect(result.muted).toBe(false);expect(result.hidden).toBe(false);
 expect(result.mixPeak).toBeLessThan(1);expect(result.clipped).toBe(0);
 expect(wavRequests).toHaveLength(0);expect(failures).toEqual([]);
});

test('the released music sets decode with bundled codecs in both season states', async ({page, browserName}, info) => {
  test.setTimeout(120_000);
  const masters = [];
  page.on('request', request => {
    if (/\/assets\/audio\/.*\.wav$/.test(request.url())) masters.push(request.url());
  });
  await page.route(/\/assets\/audio\/(?!mobile\/).*\.wav$/, route => route.fulfill({status:404}));
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page, 60_000);
  const hasWebAudio = await page.evaluate(() => typeof (window.AudioContext || window.webkitAudioContext) === 'function');
  test.skip(!hasWebAudio && process.platform === 'win32' && browserName === 'webkit',
    'This Windows WebKit binary has no AudioContext. Check decoding on macOS WebKit.');
  expect(hasWebAudio).toBe(true);

  const samples = await page.evaluate(async () => {
    const director = new GridshardAudioDirector({followupSeasonMusic:false});
    async function measure(asset) {
      const buffer = await director._loadAudioBuffer(asset);
      const data = buffer.getChannelData(0);
      let peak = 0;
      for (let index = 0; index < data.length; index += 8) {
        peak = Math.max(peak, Math.abs(data[index]));
      }
      return {asset, seconds:buffer.duration, peak};
    }
    try {
      const firstSeason = await Promise.all(director._battleLayerSet().map(layer => measure(layer.asset)));
      const firstMenu = director._menuPlaylist.slice();
      director.setFollowupSeasonMusic(true);
      const newMenu = director._menuPlaylist.find(asset => asset.endsWith('/menu_v250_devrenin_ufku.wav'));
      if (!newMenu) throw new Error('The follow-up music playlist is missing Devrenin Ufku');
      const nextBattle = await Promise.all(director._battleLayerSet().map(layer => measure(layer.asset)));
      return {firstMenu, firstSeason, nextBattle, newMenu:await measure(newMenu)};
    } finally {
      director.setAppActive(false);
    }
  });
  await info.attach('decoded-season-music', {body:JSON.stringify(samples, null, 2), contentType:'application/json'});
  expect(samples.firstMenu.some(asset => asset.includes('menu_v250_'))).toBe(false);
  expect(samples.firstSeason).toHaveLength(7);
  expect(samples.nextBattle).toHaveLength(7);
  expect(samples.firstSeason.every(sample => sample.asset.includes('/battle_v9_') && sample.peak > 0)).toBe(true);
  expect(samples.nextBattle.every(sample => sample.asset.includes('/battle_v250_') && sample.peak > 0)).toBe(true);
  for (const sample of samples.nextBattle) expect(sample.seconds).toBeCloseTo(30, 1);
  expect(samples.newMenu.seconds).toBeCloseTo(128, 0);
  expect(samples.newMenu.peak).toBeGreaterThan(0);
  expect(masters).toEqual([]);
});

test('S4 music keeps the arena soundtrack and alternates two decoded Expedition scores', async ({page, browserName}, info) => {
  test.setTimeout(120_000);
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page, 60_000);
  const hasWebAudio = await page.evaluate(() => typeof (window.AudioContext || window.webkitAudioContext) === 'function');
  test.skip(!hasWebAudio && process.platform === 'win32' && browserName === 'webkit', 'Windows WebKit has no audio decoder');
  expect(hasWebAudio).toBe(true);
  const wav = [];
  await page.route(/\/assets\/audio\/(?!mobile\/).*\.wav$/, route => {
    wav.push(route.request().url());
    return route.fulfill({status:404});
  });
  const report = await page.evaluate(async () => {
    const director = new GridshardAudioDirector({followupSeasonMusic:true});
    const current = () => director._battleLayerSet().map(layer => layer.asset);
    const arena = current();
    const menuBefore = director._menuPlaylist.includes(GridshardExpeditionAudio.menu);
    director.setExpeditionMenuMusic(true);
    const menu = director._menuPlaylist.at(-1);
    director.setExpeditionBattle('first');
    const first = current();
    director.setExpeditionBattle(null);
    const after = current();
    director.setExpeditionBattle('first');
    const resumed = current();
    director.setExpeditionBattle('second');
    const second = current();
    const check = async asset => {
      const buffer = await director._loadAudioBuffer(asset);
      return { seconds:buffer.duration, sampleRate:buffer.sampleRate, pcmBytes:buffer.length * buffer.numberOfChannels * 4 };
    };
    const decoded = await Promise.all([menu, ...first, ...second].map(check));
    director.setAppActive(false);
    return {arena, after, first, resumed, second, menu, menuBefore, decoded};
  });
  await info.attach('decoded-s4-audio', {body:JSON.stringify(report,null,2),contentType:'application/json'});
  expect(report.menuBefore).toBe(false);
  expect(report.after).toEqual(report.arena);
  expect(report.first).toEqual(report.resumed);
  expect(report.first.every(asset => asset.includes('v270_unknown_line'))).toBe(true);
  expect(report.second.every(asset => asset.includes('v270_last_connection'))).toBe(true);
  expect(report.menu).toContain('v270_derin_devre');
  expect(report.decoded[0].seconds).toBeCloseTo(128, 0);
  for (const sample of report.decoded.slice(1, 1 + report.first.length)) expect(sample.seconds).toBeCloseTo(30.476, 1);
  for (const sample of report.decoded.slice(1 + report.first.length)) expect(sample.seconds).toBeCloseTo(29.091, 1);
  expect(wav).toEqual([]);
});
