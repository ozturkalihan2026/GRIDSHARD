const {test, expect} = require('@playwright/test');
const {waitForParticipantReady} = require('./ui-helpers');
const fs = require('node:fs');
const path = require('node:path');

// The client may be ahead of the deployed server during development. Inbox
// notes are governed by the server release, never by a hard-coded latest note.
const serverVersion = fs.readFileSync(path.join(__dirname, '../server/app/version.py'), 'utf8')
  .match(/^VERSION = "([0-9.]+)"/m)[1];
const compareVersions = (a,b) => {
  const left=a.split('.').map(Number),right=b.split('.').map(Number);
  for (let i=0;i<3;i++) if(left[i]!==right[i]) return left[i]-right[i];
  return 0;
};
const releasedVersions = require('../server/data/game_updates.json').map(note=>note.version)
  .filter(version=>compareVersions(version,serverVersion)<=0).sort((a,b)=>compareVersions(b,a));
const readVersions = [...new Set(['2.2.0','2.2.1','2.3.0',serverVersion])]
  .filter(version=>releasedVersions.includes(version));

const deck = ['burst_cannon','shield_breaker','buffer_shield','last_bastion','cleanser','speed_relay'];

async function loadedArt(locator) {
  await expect(locator).toHaveCount(6);
  await expect.poll(() => locator.evaluateAll(images => images.every(img => img.complete && img.naturalWidth > 0))).toBe(true);
}

test('current deck paintings, public team navigation, visible back buttons and painted event wheel', async ({page}, info) => {
  const errors = [];
  page.on('pageerror', error => errors.push(String(error)));
  // Fresh isolated accounts have no ranked matches. Put a real canonical bot
  // in the presentation fixture; its profile/team still load from the server.
  await page.route('**/leaderboards?*', async route => {
    const response = await route.fetch(), body = await response.json();
    body.trophies = [{position:1,player_id:'bot_b01_01',display_name:'Profil Denemesi',value:70,rank_name_tr:'Başlangıç Devresi'}];
    await route.fulfill({response,json:body});
  });
  // Presentation fixtures use real API shapes; history filtering is verified
  // against real profile/meta services in test_release_221_profiles_updates.py.
  await page.route('**/profile/*/meta-progression', async route => {
    const response = await route.fetch(), body = await response.json();
    body.statistics.most_used_decks = [{module_ids:deck, matches:4}];
    await route.fulfill({response,json:body});
  });
  await page.route('**/public-profiles/*', async route => {
    const response = await route.fetch(), body = await response.json();
    body.featured_deck = {module_ids:deck, matches:4};
    await route.fulfill({response,json:body});
  });
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page,60000);
  await page.locator('#lobby-profile-button').click();
  await loadedArt(page.locator('#profile-most-used-deck img.module-device-icon'));
  await page.locator('#profile-most-used-deck').scrollIntoViewIfNeeded();
  await page.screenshot({path:info.outputPath('own-profile.png')});
  await page.locator('[data-shell-screen="menu"]').click();
  await page.locator('#home-arena-card').click();
  await page.locator('#arena-leaderboard-button').click();
  await page.locator('#leaderboard-list .public-player-link').first().click({timeout:10000});
  await expect(page.locator('#public-profile-content .profile-deck-module img')).toHaveCount(6);
  await loadedArt(page.locator('#public-profile-content .profile-deck-module img'));
  const back = page.locator('#public-profile-close');
  await expect(back).toBeVisible();
  await expect(back).toHaveText('');
  await expect(back.locator('svg')).toHaveCount(1);
  expect((await back.boundingBox()).width).toBe(44);
  expect((await back.boundingBox()).height).toBeGreaterThanOrEqual(44);
  await expect(back).not.toHaveCSS('background-image','none');
  await page.screenshot({path:info.outputPath('visited-profile.png')});
  await page.locator('#public-profile-content .profile-clan-card .team-profile-link').click();
  await expect(page.locator('#team-profile-dialog')).toBeVisible();
  await expect(page.locator('#team-profile-content .team-public-identity')).toBeVisible();
  await expect(page.locator('#team-profile-status')).toBeEmpty();
  await expect(page.locator('#team-profile-close')).not.toHaveCSS('background-image','none');
  await page.screenshot({path:info.outputPath('public-team.png')});
  await page.locator('#team-profile-close').click();
  await expect(page.locator('#public-profile-dialog')).toBeVisible();
  await page.locator('#public-profile-close').click();
  await expect(page.locator('#leaderboard-dialog')).toBeVisible();
  await page.locator('#leaderboard-back').click();
  await page.locator('#arena-detail-close').click();
  await page.locator('[data-shell-screen="events"]').click();
  const wheel = page.locator('#daily-meta-card .event-painted-wheel');
  await expect(wheel).toBeVisible();
  await expect.poll(() => wheel.evaluate(img => img.complete && img.naturalWidth > 0)).toBe(true);
  await expect(page.locator('#daily-meta-card [data-event-emblem="wheel"] svg')).toHaveCount(0);
  await page.screenshot({path:info.outputPath('events-wheel.png')});
  expect(errors).toEqual([]);
});

const seasonalPaintings = [
  {id:'ember_launcher',name_tr:'Kor Fırlatıcı',name_en:'Ember Launcher',category:'saldırı',
    rarity:'rare',max_hp:135,base_damage:16,cooldown_ms:3600,current_cost:4,unlock_trophies:1300,
    source_release:'gridshard_2027_01_25'},
  {id:'recovery_beacon',name_tr:'Toparlanma Feneri',name_en:'Recovery Beacon',category:'taktik',
    rarity:'rare',max_hp:240,base_damage:0,cooldown_ms:4000,current_cost:4,unlock_trophies:3150,
    source_release:'gridshard_2027_04_19'},
];

for (const definition of seasonalPaintings) test(`${definition.id} painting stays visible in both profiles, requests, results and card details`, async ({page}, info) => {
  test.setTimeout(120_000);
  const ids = [definition.id, ...deck.slice(0,5)];
  const item = {definition_id:definition.id,name_tr:definition.name_tr,rarity:definition.rarity,category:definition.category,unlocked:true,
    level:0,shards:0,stats:{max_hp:definition.max_hp,base_damage:definition.base_damage,cooldown_ms:definition.cooldown_ms},
    next_upgrade_cost:{shards:6,circuit_credits:400}};
  const request = {request_id:'art-request',requester_id:'painted-visit',requester_name:'Ziyaret',
    module_id:item.definition_id,module_name_tr:'Eski istek kaydı',rarity:'rare',requested_amount:3};
  await page.addInitScript(() => localStorage.setItem('gridshard.tutorial.v1','complete'));
  await page.route('**/teams/player/*', route => route.fulfill({json:{joined:true,team_id:'art-fixture',name:'Test',
    module_request_available:true,module_requests:[request]}}));
  await page.route('**/profile/*/meta-progression', async route => {
    const response = await route.fetch();
    const body = await response.json();
    body.statistics.most_used_decks = [{module_ids:ids,matches:4}];
    body.module_collection = [...body.module_collection, item];
    await route.fulfill({response,json:body});
  });
  await page.route('**/src/canon-data.js', async route => {
    const response = await route.fetch();
    await route.fulfill({response,body:(await response.text())+
      `\nglobalThis.GRIDSHARD_CANON_MODULES=Object.freeze([...globalThis.GRIDSHARD_CANON_MODULES,${JSON.stringify(definition)}]);`});
  });
  await page.route('**/src/app.js', async route => {
    const response = await route.fetch();
    const source = await response.text();
    const end = source.lastIndexOf('\n})();');
    expect(end).toBeGreaterThan(0);
    const fixture = `globalThis.__moduleSurfaceAudit={
      collection(item, ids){metaProgressionState={...metaProgressionState,module_collection:[item],
        statistics:{most_used_decks:[{module_ids:ids,matches:4}]}}; renderProfileHighlights();},
      visit(ids){renderPublicProfile({player_id:'painted-visit',display_name:'Ziyaret',featured_deck:{module_ids:ids,matches:4}});
        document.querySelector('#public-profile-dialog').showModal();},
      pendingTeam(){metaProgressionState={...metaProgressionState,module_collection:[]}; renderTeamRequestList();},
      detail(id){selectedCollectionModuleId=id; openModuleDetail();},
      result(id){openAppScreen('play'); document.body.dataset.onlineStatus='battle';
        document.body.dataset.onlineFinished='true'; showPostMatchStage('damage');
        document.querySelector('.post-match-panel').hidden=false;
        renderPostMatchScoreboard({winner_player_id:'art-fixture',players:{'art-fixture':{display_name:'Test'}},
          result_summary:{'art-fixture':{damage_by_module:[{definition_id:id,name_tr:'Eski sonuç kaydı',damage:34}]}}});}
    };`;
    await route.fulfill({response,body:source.slice(0,end)+fixture+source.slice(end)});
  });
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page,60_000);
  const expectArt = async (selector, width = 12) => {
    const icon = page.locator(`${selector} img.module-device-icon[src$="${definition.id}-y02.webp"]`);
    await expect.poll(() => icon.evaluateAll((images, minimum) => {
      if (images.length !== 1) return false;
      const [img] = images, size = img.getBoundingClientRect();
      return img.complete && img.naturalWidth > 0 && size.width >= minimum && size.height > 0;
    }, width)).toBe(true);
    if (definition.id !== 'recovery_beacon') return;
    await expect.poll(() => icon.evaluate(img => {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = 64;
      const context = canvas.getContext('2d');
      context.drawImage(img, 0, 0, 64, 64);
      const pixels = context.getImageData(0, 0, 64, 64).data;
      let left = 64, right = 0, top = 64, bottom = 0, silhouette = 0;
      for (let index = 0; index < 64 * 64; index++) {
        if (pixels[index * 4 + 3] < 96) continue;
        silhouette++;
        const x = index % 64, y = Math.floor(index / 64);
        left = Math.min(left, x);
        right = Math.max(right, x);
        top = Math.min(top, y);
        bottom = Math.max(bottom, y);
      }
      return right - left + 1 >= 57 && bottom - top + 1 >= 55 && bottom < 63 && silhouette >= 64 * 64 * .47;
    })).toBe(true);
  };

  await page.setViewportSize({width:320,height:568});
  await page.locator('#lobby-profile-button').click();
  await page.evaluate(({item,ids}) => __moduleSurfaceAudit.collection(item,ids), {item,ids});
  await loadedArt(page.locator('#profile-most-used-deck img.module-device-icon'));
  await expectArt('#profile-most-used-deck');
  const deckSlots = await page.locator('#profile-most-used-deck img.module-device-icon').evaluateAll(images =>
    images.map(img => {
      const {width,height} = img.getBoundingClientRect();
      return {id:img.dataset.moduleArt,width,height};
    })
  );
  expect(deckSlots).toHaveLength(6);
  expect(deckSlots.every(slot => Math.abs(slot.width - deckSlots[0].width) < 1
    && Math.abs(slot.height - deckSlots[0].height) < 1), JSON.stringify(deckSlots)).toBe(true);
  await page.locator('#profile-most-used-deck').scrollIntoViewIfNeeded();
  await page.screenshot({path:info.outputPath(`${definition.id}-own-profile.png`)});
  await page.evaluate(ids => __moduleSurfaceAudit.visit(ids), ids);
  await loadedArt(page.locator('#public-profile-content .profile-deck-module img'));
  await expectArt('#public-profile-content');
  await page.locator('#public-profile-content .profile-featured-modules').scrollIntoViewIfNeeded();
  await page.screenshot({path:info.outputPath(`${definition.id}-visited-profile.png`)});
  await page.locator('#public-profile-close').click();

  await page.setViewportSize({width:393,height:852});
  await page.locator('[data-shell-screen="team"]').click();
  await page.locator('[data-team-tab="requests"]').click();
  await expectArt('#team-module-request-grid');
  await page.locator(`#team-module-request-grid [data-module-definition-id="${definition.id}"]`).click({timeout:10_000});
  await expectArt('#team-module-request-selected');
  await page.evaluate(() => __moduleSurfaceAudit.pendingTeam());
  await expectArt('#team-request-list');
  await page.screenshot({path:info.outputPath(`${definition.id}-team-request.png`)});
  await page.evaluate(({item,ids}) => {
    __moduleSurfaceAudit.collection(item,ids);
    __moduleSurfaceAudit.detail(item.definition_id);
  }, {item,ids});
  await expectArt('#module-detail-art',70);
  await page.screenshot({path:info.outputPath(`${definition.id}-large-card.png`)});
  await page.evaluate(id => {
    document.querySelector('#module-detail-dialog').close();
    __moduleSurfaceAudit.result(id);
  },definition.id);
  await expectArt('#post-match-scoreboard .post-match-damage-icon');
  await page.screenshot({path:info.outputPath(`${definition.id}-match-result.png`)});
});

test('current and legacy update notes stay ordered and read after reload', async ({page}, info) => {
  await page.goto('/?e2e=1');
  await waitForParticipantReady(page,60000);
  await page.locator('#reward-inbox-button').click();
  await page.locator('#inbox-tab-system').click();
  await expect(page.locator('#reward-inbox-notices .inbox-notice-card[data-kind="announcement"]')).toHaveCount(1);
  const notes = page.locator('#reward-inbox-notices .inbox-notice-card[data-kind="update"]');
  await expect(notes).toHaveCount(releasedVersions.length);
  for (const [index,version] of releasedVersions.entries()) {
    await expect(notes.nth(index).locator('strong').first()).toContainText(`GRIDSHARD ${version}`);
  }
  for (const version of readVersions) {
    const card = notes.filter({hasText:`GRIDSHARD ${version}`});
    await expect(card).toHaveCount(1);
    await card.locator('div > strong').first().click();
    await expect(card.locator('.inbox-message-content')).toBeVisible();
    await expect(card.locator('.inbox-card-date')).not.toHaveText(/Tarih kaydı yok/);
    await expect(card).toHaveAttribute('data-seen','true');
  }
  await page.screenshot({path:info.outputPath('system-updates.png')});
  await page.reload();
  await waitForParticipantReady(page,60000);
  await page.locator('#reward-inbox-button').click();
  await page.locator('#inbox-tab-system').click();
  for (const version of readVersions) {
    await expect(notes.filter({hasText:`GRIDSHARD ${version}`})).toHaveAttribute('data-seen','true');
  }
});

test('friend request tabs keep wrapped TR/EN labels clear and retain selection',async({page},info)=>{
 test.setTimeout(120000);
 await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
 await page.locator('#lobby-menu-button').click();await page.locator('#lobby-menu [data-open-screen="friends"]').click();
 for(const width of [320,393])for(const language of ['tr','en']){
  await page.setViewportSize({width,height:width===320?568:852});
  await page.evaluate(l=>GridshardI18n.apply(l),language);
  for(const tab of ['friends','messages','incoming','outgoing','battle']){
   const button=page.locator(`[data-friends-tab="${tab}"]`);await button.click();
   await expect(button).toHaveAttribute('aria-pressed','true');
   await expect(page.locator(`[data-friends-panel="${tab}"]`)).toBeVisible();
   await expect(button).toHaveCSS('text-decoration-line','none');
   await expect(button).toHaveCSS('border-top-color','rgb(132, 237, 223)');
   if(['incoming','outgoing'].includes(tab))await expect(button).toHaveText(language==='en'?(tab==='incoming'?'INCOMING':'OUTGOING'):(tab==='incoming'?'GELEN İSTEK':'GİDEN İSTEK'));
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
   await page.screenshot({path:info.outputPath(`friend-${tab}-${language}-${width}.png`)});
  }
 }
});

test('S1 tournament preview keeps its trigger during a delayed event refresh',async({page,isMobile})=>{
 test.skip(process.env.GRIDSHARD_E2E_S1_BOTS!=='1','Owned published-S1 bot fixture only');
 await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
 const initial=page.waitForResponse(r=>new URL(r.url()).pathname==='/events'&&r.ok());
 await page.locator('[data-shell-screen="events"]').click();await initial;
 let release;
 const gate=new Promise(resolve=>release=resolve);
 await page.route('**/events?*',async route=>{
  const response=await route.fetch();await gate;await route.fulfill({response});
 });
 const refreshed=page.waitForResponse(r=>new URL(r.url()).pathname==='/events'&&r.ok());
 await page.locator('#events-screen [data-open-screen="weekly-event"]').click();
 await page.locator('[data-weekly-event-tab="rewards"]').click();
 const chest=page.locator('#weekly-tournament-rewards .reward-chest-button').first();
 if(isMobile)await chest.tap();else await chest.click();
 await expect(chest).toHaveAttribute('aria-expanded','true');
 const trigger=await chest.elementHandle();
 release();await refreshed;
 await expect(page.locator('#weekly-event-status')).toHaveText('');
 expect(await trigger.evaluate(el=>el.isConnected)).toBe(true);
 await expect(chest).toHaveAttribute('aria-expanded','true');
 if(isMobile)await chest.tap();else await chest.click();
 await expect(page.locator('.reward-preview-panel')).toHaveCount(0);
 await page.locator('#weekly-event-screen .navigation-back').click();
 await expect(page.locator('body')).toHaveAttribute('data-app-screen','events');
});

test('S1 tournament rewards preview uses real prizes without granting and bot boards stay populated',async({page},info)=>{
 test.skip(process.env.GRIDSHARD_E2E_S1_BOTS!=='1','Owned published-S1 bot fixture only');
 test.setTimeout(Math.max(120000,info.project.timeout));
 await page.goto('/?e2e=1');await waitForParticipantReady(page,60000);
 const economy=()=>page.evaluate(async()=>{
  const r=await fetch(GRIDSHARD_API_BASE_URL+'/profile/'+encodeURIComponent(GridshardAuth.session.playerId)+'/meta-progression');
  if(!r.ok)throw Error('Economy HTTP '+r.status);
  const m=await r.json();return {credits:m.circuit_credits,flux:m.flux_shards,
   modules:m.module_collection.map(item=>({id:item.definition_id,shards:item.shards,level:item.level,unlocked:item.unlocked})),
   cores:m.cores,chests:{slots:m.chests.slots,inventory:m.chests.inventory}};
 });
 const before=await economy();expect(typeof before.credits).toBe('number');
 await page.locator('[data-shell-screen="events"]').click();
 for(const width of [320,393])for(const language of ['tr','en']){
  await page.setViewportSize({width,height:width===320?568:852});
  await page.evaluate(l=>GridshardI18n.apply(l),language);
  for(const kind of ['weekly','team']){
   await page.locator(`#events-screen [data-open-screen="${kind}-event"]`).click();
   const tab=page.locator(`[data-${kind}-event-tab="rewards"]`);await tab.click();
   await expect(tab).toHaveText(language==='en'?'REWARDS':'ÖDÜLLER');
   const rows=page.locator(`#${kind}-tournament-rewards > li`);await expect(rows).toHaveCount(3);
   const chest=rows.first().locator('.reward-chest-button');await chest.click();
   await expect(page.locator('.reward-preview-panel')).toBeVisible();
   expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
   await page.screenshot({path:info.outputPath(`${kind}-rewards-${language}-${width}.png`)});
   // Clicking the same crate closes the pinned preview, without collection.
   await chest.click();await expect(page.locator('.reward-preview-panel')).toHaveCount(0);
   await page.locator(`#${kind}-event-screen .navigation-back`).click();
  }
 }
 const events=await page.evaluate(async()=>{
  const r=await fetch(GRIDSHARD_API_BASE_URL+'/events?player_id='+encodeURIComponent(GridshardAuth.session.playerId));
  if(!r.ok)throw Error('Events HTTP '+r.status);return r.json();
 });
 expect(events.weekly_tournament.standings.filter(r=>r.is_bot)).toHaveLength(240);
 expect(events.team_tournament.standings.filter(r=>r.is_ai)).toHaveLength(12);
 expect(events.team_tournament.fixtures.length).toBeGreaterThan(0);
 const boards=await page.evaluate(async()=>{
  const r=await fetch(GRIDSHARD_API_BASE_URL+'/leaderboards?player_id='+encodeURIComponent(GridshardAuth.session.playerId));
  if(!r.ok)throw Error('Boards HTTP '+r.status);return r.json();
 });
 expect(boards.trophies.some(row=>row.is_bot)).toBe(true);
 expect(boards.core_damage.some(row=>row.is_bot)).toBe(true);
 expect(boards.teams.filter(row=>row.team_id.startsWith('ai-team-'))).toHaveLength(12);
 expect(new Set(boards.trophy_groups.flatMap(group=>group.standings.filter(row=>row.is_bot).map(row=>row.player_id))).size).toBe(240);
 expect(await economy()).toEqual(before);
});
