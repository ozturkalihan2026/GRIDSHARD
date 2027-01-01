const {test, expect} = require("@playwright/test");
const {waitForParticipantReady} = require("./ui-helpers");

test("Takım İkmali Arena hazırlığında modüller ve Savaş düğmesi ekrana sığar", async ({page}, info) => {
  test.skip(process.env.GRIDSHARD_E2E_ALL_CONTENT !== "1", "Yerel tüm etkinlikler sunucusu gerekli");
  await page.addInitScript(() => localStorage.setItem("gridshard.tutorial.v1", "complete"));
  await page.setViewportSize({width:1440,height:1050});
  await page.goto("/");
  await waitForParticipantReady(page);
  await page.locator('button[data-shell-screen="events"]').click();
  await page.locator('#events-screen [data-open-screen="activity-team-supply"]').click();
  const supply = page.locator('[data-screen-panel="activity-team-supply"]');
  await supply.getByRole("button", {name:"Arena’ya Git"}).click();
  await expect(page.locator('body')).toHaveAttribute('data-app-screen', 'play');
  const setup = page.locator('#battle-pool-panel');
  const builder = setup.locator('.battle-pool-builder');
  const confirm = setup.getByRole('button', {name:'Savaş', exact:true});
  await expect(setup.locator('#battle-pool-count')).toHaveText('6 / 6');
  await expect(setup.locator('#battle-pool-selected > .pool-module-card')).toHaveCount(6);
  for (const width of [1440, 600, 393, 320]) {
    await page.setViewportSize({width,height:width > 600 ? 1050 : 760});
    await expect(confirm).toBeInViewport();
    expect(await builder.evaluate(node => {
      const bounds = node.getBoundingClientRect();
      const panels = [...node.children];
      const boxes = panels.map(panel => panel.getBoundingClientRect());
      const fit = boxes.every((rect, index) => {
        return rect.left >= bounds.left - 1 && rect.right <= bounds.right + 1 && panels[index].scrollWidth <= panels[index].clientWidth + 1;
      });
      const overlaps = boxes.some((a, index) => boxes.slice(index + 1).some(b =>
        Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1 &&
        Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > 1));
      node.scrollTop = node.scrollHeight;
      const canScroll = node.scrollTop > 0;
      node.scrollTop = 0;
      return {fit, overlaps, scrollable:canScroll || node.scrollHeight <= node.clientHeight + 1};
    })).toEqual({fit:true, overlaps:false, scrollable:true});
    expect((await confirm.boundingBox()).width).toBeGreaterThan(Math.min(width, 480) * .75);
    await expect(setup.locator('#battle-pool-selection .pool-module-card').first()).toBeVisible();
    if (width === 1440 || width === 393) await setup.screenshot({path:info.outputPath(`team-supply-arena-${width}.png`)});
  }
});

test("devre atmosferi, ortak dock ve kazanılmış profil koleksiyonu", async ({page}, testInfo) => {
  test.setTimeout(120000);
  const errors=[];
  page.on("pageerror", error=>errors.push(String(error)));
  await page.addInitScript(()=>localStorage.setItem("gridshard.tutorial.v1","complete"));
  await page.route("**/src/app.js", async route=>{
    const response=await route.fetch(), source=await response.text();
    const closing=source.lastIndexOf("\n})();");
    expect(closing).toBeGreaterThan(0);
    const seam=`globalThis.__visualAudit={profile:renderPublicProfile,team:renderTeamProfile,
      meta(value){dailyMetaState=value;renderDailyMetaCard();},
      ownTeam(value){teamState=value;renderTeamHub();},
      ownHonors(ids){fillHonorCollection(document.getElementById("profile-rank-trophy-collection"),{ids,definitions:PROFILE_RANK_TROPHIES,kind:"trophy"});}};`;
    await route.fulfill({response,body:source.slice(0,closing)+seam+source.slice(closing)});
  });
  await page.goto("/?e2e=1",{waitUntil:"domcontentloaded"});
  await waitForParticipantReady(page);
  for(const screen of ["menu","shop","modules","team","events"]) {
    await page.locator(`[data-shell-screen="${screen}"]`).click();
    await expect(page.locator("body")).toHaveAttribute("data-app-screen",screen);
    // Approved dock art is now painted WebP, not SVG .de-body paths. Verify
    // every distinct asset actually loads and remains inside its physical key.
    await expect.poll(()=>page.locator("#app-bottom-dock .lobby-dock-icon").evaluateAll(
      icons=>icons.length===5 && icons.every(icon=>icon instanceof HTMLImageElement
        && icon.complete && icon.naturalWidth>0 && icon.naturalHeight>0)
    )).toBe(true);
    const material=await page.locator("#app-bottom-dock .menu-action").evaluateAll(buttons=>buttons.map(button=>{
      const icon=button.querySelector(".lobby-dock-icon"), box=icon.getBoundingClientRect();
      const key=button.getBoundingClientRect();
      return {src:icon.getAttribute("src"),fit:getComputedStyle(icon).objectFit,
        inside:box.width>0 && box.height>0 && box.left>=key.left-1 && box.right<=key.right+1};
    }));
    expect(new Set(material.map(item=>item.src)).size).toBe(5);
    expect(material.every(item=>item.fit==="contain" && item.inside)).toBe(true);
    await expect(page.locator("#app-bottom-dock .menu-action.is-active")).toHaveCount(1);
    await expect(page.locator("#app-bottom-dock .menu-action.is-active .menu-action-title")).toBeVisible();
    const fits=await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1);
    expect(fits).toBe(true);
    await page.screenshot({path:testInfo.outputPath(`${screen}.png`)});
    if (screen==="menu") {
      // The selected cell lifts above the nav border; include that overhang.
      const dockBox=await page.locator("#app-bottom-dock").boundingBox();
      const top=Math.max(0,dockBox.y-16);
      await page.screenshot({path:testInfo.outputPath("dock-pilot.png"),clip:{
        x:dockBox.x,y:top,width:dockBox.width,height:dockBox.height+dockBox.y-top}});
    }
  }
  const eventTrophy=page.locator('#events-screen [data-event-emblem="trophy"] > img');
  await expect.poll(()=>eventTrophy.evaluate(icon=>icon.complete && icon.naturalWidth>0)).toBe(true);
  await expect(page.locator('#events-screen [data-event-emblem="banner"] > [data-ui-art="team-tournament"]')).toHaveCount(1);
  const events=await page.evaluate(()=>[...document.querySelectorAll("#events-screen .event-directory .event-hub-emblem")].map(element=>{
    const box=element.getBoundingClientRect(),parent=element.parentElement.getBoundingClientRect();
    return box.width>=55 && box.height>=55 && box.left>=parent.left && box.right<=parent.right;
  }));
  expect(events).toEqual([true,true]);
  await expect(page.locator("#events-screen .event-directory")).toHaveAccessibleName("Turnuvalar");
  const metaCard = page.locator("#events-screen #daily-meta-card");
  await expect(metaCard).toBeVisible();
  await expect(metaCard.getByRole("button")).toHaveCount(0);
  expect(await metaCard.evaluate(card => card === card.parentElement.firstElementChild)).toBe(true);
  const activityDirectory = page.locator("#events-screen .activity-directory");
  const activityScreens = ["activity-mirror-circuit", "activity-current-storm", "activity-random-deck",
    "activity-expedition", "activity-gate-defense", "activity-team-supply", "activity-breakpoint",
    "activity-eight-deployments", "activity-lock-trial", "activity-countershot-trial", "activity-deck-relay",
    "activity-brace-trial", "activity-signal-line"];
  const registeredButtons = activityDirectory.locator(".activity-tile > button");
  expect(await registeredButtons.evaluateAll(buttons => buttons.map(button => button.dataset.openScreen))).toEqual(activityScreens);
  const tiles = activityDirectory.locator(".activity-tile:visible");
  await expect(tiles).toHaveCount(6);
  await expect(tiles.first().locator(".activity-schedule-window")).not.toBeEmpty();
  const cards = await tiles.evaluateAll(items => items.map(item => {
    const button = item.querySelector("button");
    return {
      title: item.querySelector("h3").textContent,
      screen: button.dataset.openScreen,
      art: getComputedStyle(item, "::after").backgroundImage,
      belowTournaments: item.getBoundingClientRect().top >= document.querySelector(".event-directory").getBoundingClientRect().bottom,
      date: item.querySelector(".activity-schedule-window").textContent,
      hasSingleAction: item.querySelectorAll("button").length === 1,
      enabled: !button.disabled,
    };
  }));
  expect(cards.map(card => card.screen)).toEqual(activityScreens.slice(0, 6));
  expect(new Set(cards.map(card => card.art)).size).toBe(cards.length);
  expect(cards.every(card => card.belowTournaments && card.hasSingleAction && card.date)).toBe(true);
  for (const {title, screen} of cards.filter(card => card.enabled)) {
    await page.locator(`#events-screen [data-open-screen="${screen}"]`).click();
    const detail = page.locator(`[data-screen-panel="${screen}"]`);
    await expect(detail.getByRole("heading", {name:title, exact:true})).toBeVisible();
    await expect(detail.locator(".activity-hero p")).not.toBeEmpty();
    await expect(page.locator('[data-shell-screen="events"]')).toHaveAttribute("aria-current", "page");
    await detail.getByRole("button", {name:"Etkinliklere Dön"}).click();
  }
  const metaWheel = metaCard.locator('[data-event-emblem="wheel"] > img.event-painted-wheel');
  await expect(metaWheel).toBeVisible();
  await expect.poll(() => metaWheel.evaluate(image => image.complete && image.naturalWidth > 0)).toBe(true);
  await expect(page.locator("#event-action-status")).toBeEmpty();
  await page.evaluate(()=>__visualAudit.meta({selected:true,meta:{meta_name_tr:"Çekirdek Metası",
    description_tr:"Çekirdek bugün daha yüksek dayanıklılıkla savaşa girer.",effect_tr:"Çekirdek CAN +%10",accent:"#ffe06d"}}));
  await expect(page.locator("#daily-meta-name")).toHaveText("Çekirdek Metası");
  await expect(page.locator("#daily-meta-effect")).toBeVisible();
  await page.screenshot({path:testInfo.outputPath("events-daily-meta.png")});
  await page.evaluate(()=>GridshardI18n.apply("en"));
  await expect(metaCard.getByRole("heading", {name:"Daily Meta", exact:true})).toBeVisible();
  await expect(tiles.locator("button")).toHaveCount(cards.length);
  await expect(page.locator("#events-screen .event-directory")).toHaveAccessibleName("Tournaments");
  await page.evaluate(()=>GridshardI18n.apply("tr"));
  const tournamentCards = page.locator("#events-screen .tournament-tile");
  const tournamentBackgrounds=await tournamentCards.evaluateAll(cards=>cards.map(card=>getComputedStyle(card).backgroundImage));
  // Distinct tournament scenery remains subordinate to the readable copy.
  expect(tournamentBackgrounds).toHaveLength(2);
  expect(tournamentBackgrounds[0]).not.toBe(tournamentBackgrounds[1]);
  expect(tournamentBackgrounds.every(background=>background!=="none")).toBe(true);
  const originalViewport=page.viewportSize();
  await page.setViewportSize({width:320,height:700});
  expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true);
  const narrowCards=await tournamentCards.evaluateAll(cards=>cards.every(card=>{
    const outer=card.getBoundingClientRect(), title=card.querySelector("h3").getBoundingClientRect();
    const emblem=card.querySelector(".event-hub-emblem").getBoundingClientRect();
    const button=card.querySelector("button").getBoundingClientRect();
    return title.left>=outer.left && title.right<=emblem.left && button.right<=emblem.left && outer.right<=innerWidth+1;
  }));
  expect(narrowCards).toBe(true);
  for (const screen of ["weekly-event", "team-event"]) {
    const button = tournamentCards.locator(`[data-open-screen="${screen}"]`);
    await expect(button).toHaveText("Turnuva Ayrıntıları");
    await button.click();
    const detail = page.locator(`[data-screen-panel="${screen}"]`);
    await expect(detail.getByRole("heading", {level:2})).toBeVisible();
    await detail.getByRole("button", {name:"Etkinlik listesine dön"}).click();
  }
  await page.setViewportSize(originalViewport);
  expect(await page.locator("#events-screen").evaluate(element=>getComputedStyle(element).scrollbarWidth)).toBe("none");

  await page.evaluate(()=>{
    __visualAudit.profile({player_id:"isolated-visual",display_name:"Görsel Test",rating:4374,
      honors:{rank_trophy_ids:[],badge_ids:[]},selected_core:{id:"core_resonance",level:1},
      featured_deck:{module_ids:["laser","shield","repair","armor","emp","amplifier"],matches:12}});
    document.getElementById("public-profile-dialog").showModal();
  });
  await expect(page.locator("#public-profile-content .profile-honor-item")).toHaveCount(0);
  await expect(page.locator("#public-profile-content .profile-honor-empty")).toHaveCount(2);
  await page.evaluate(()=>GridshardI18n.apply("en"));
  await expect(page.locator("#public-profile-content .profile-honor-empty").first()).toHaveText("Not earned yet");
  await page.evaluate(()=>GridshardI18n.apply("tr"));
  await expect(page.locator("#public-profile-content .profile-honor-empty").first()).toHaveText("Henüz kazanılmadı");
  await expect(page.locator("#public-profile-content .profile-deck-showcase h3 .ui-icon")).toHaveCount(1);
  const shared=await page.evaluate(()=>{
    const own=document.querySelector(".profile-summary-panel .profile-deck-showcase");
    const publicPanel=document.querySelector("#public-profile-content .profile-deck-showcase");
    return getComputedStyle(own).backgroundImage===getComputedStyle(publicPanel).backgroundImage;
  });
  expect(shared).toBe(true);
  // Scroll bars stay hidden without disabling wheel/touch/keyboard scrolling.
  const scrolling=await page.locator("#public-profile-content").evaluate(element=>{
    const style=getComputedStyle(element);
    element.scrollTop=100;
    return {hiddenBar:style.scrollbarWidth==="none",canScroll:element.scrollHeight>element.clientHeight,advanced:element.scrollTop>0};
  });
  expect(scrolling).toEqual({hiddenBar:true,canScroll:true,advanced:true});
  await page.locator("#public-profile-content").evaluate(element=>{element.scrollTop=0;});
  await page.screenshot({path:testInfo.outputPath("visited-profile-empty.png")});
  await page.evaluate(()=>{
    __visualAudit.profile({display_name:"Görsel Test",rating:4374,
      honors:{rank_trophy_ids:["season_first"],badge_ids:[]}});
    __visualAudit.ownHonors(["season_first"]);
  });
  // Use the real definition id returned by the current catalog, not an assumed
  // earned title. Unknown awarded ids are also preserved by the renderer.
  await expect(page.locator("#public-profile-content .profile-honor-item[data-earned=true]")).toHaveCount(1);
  await expect(page.locator("#profile-rank-trophy-collection .profile-honor-item[data-earned=true]")).toHaveCount(1);
  await page.evaluate(()=>document.getElementById("public-profile-dialog").close());
  // Team hub deliberately skips hidden-page DOM work. Open its actual page
  // before supplying the owned fixture, just as a player would.
  await page.locator('[data-shell-screen="team"]').click();
  await expect(page.locator('body')).toHaveAttribute('data-app-screen','team');
  await page.evaluate(()=>{
    const payload={joined:true,team_id:"isolated-visual-team",name:"Test Takımı",member_count:1,total_trophies:27,average_trophies:27,
      statistics:{total_matches:1,win_rate:1},members:[],requests:[],tournament:{}};
    __visualAudit.ownTeam(payload);
    __visualAudit.team(payload);
    document.getElementById("team-profile-dialog").showModal();
  });
  await expect(page.locator("#team-profile-total-trophies .trophy-value-icon")).toHaveCount(1);
  await expect(page.locator("#team-profile-average-trophies .trophy-value-icon")).toHaveCount(1);
  await expect(page.locator("#team-profile-content .team-profile-stat-grid .trophy-value-icon")).toHaveCount(2);
  await page.screenshot({path:testInfo.outputPath("team-profile.png")});
  await page.evaluate(()=>document.getElementById("team-profile-dialog").close());
  expect(errors).toEqual([]);
});

test("etkinlik kartı kapanışta sıradaki tarih aralığına geçer", async ({page}) => {
  await page.addInitScript(() => localStorage.setItem("gridshard.tutorial.v1", "complete"));
  await page.setViewportSize({width:320,height:700});
  await page.goto("/?e2e=1", {waitUntil:"domcontentloaded"});
  await waitForParticipantReady(page);
  let reads = 0;
  await page.route("**/events?player_id=*", async route => {
    const response = await route.fetch();
    const payload = await response.json();
    const first = ++reads === 1;
    payload.activity_calendar = {
      server_time:first ? "2027-04-25T23:59:55Z" : "2027-04-26T00:00:00Z",
      entries: {
        "current-storm": first
          ? {active:true, starts_at:"2027-04-19T00:00:00Z", ends_at:"2027-04-26T00:00:00Z", refresh_at:"2027-04-26T00:00:00Z"}
          : {active:false, starts_at:"2027-06-28T00:00:00Z", ends_at:"2027-07-05T00:00:00Z", refresh_at:"2027-06-28T00:00:00Z"},
      },
    };
    await route.fulfill({response, json:payload});
  });
  await page.locator("[data-shell-screen='events']").click();
  const card = page.locator(".activity-tile.activity-storm");
  const button = card.getByRole("button", {name:"Etkinliğe Katıl"});
  const date = card.locator(".activity-schedule-window");
  await expect(card).toHaveAttribute("data-activity-state", "active");
  await expect(button).toBeEnabled();
  await expect(date).toContainText(/19.*26/);
  await expect(card).toHaveAttribute("data-activity-state", "closed", {timeout:12_000});
  await expect(button).toBeDisabled();
  await expect(date).toContainText(/28.*5/);
  expect(reads).toBeGreaterThanOrEqual(2);
});
