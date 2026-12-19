const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("node:assert/strict");

const CLIENT_ROOT = path.join(__dirname, "..");
const relayApi = require(path.join(CLIENT_ROOT, "src", "relay-client.js"));

process.on("unhandledRejection", (error) => {
  console.error(error);
  process.exit(1);
});

class FakeElement {
  constructor(id = "") {
    this.id = id;
    this.dataset = {};
    this.hidden = false;
    this.disabled = false;
    this.textContent = "";
    this.value = "";
    this.checked = false;
    this.className = "";
    this.children = [];
    this.style = { setProperty(name, value) { this[name] = String(value); }, getPropertyValue(name) { return this[name] || ""; } };
    this.attributes = {};
    this._listeners = {};
    this.classList = {
      add() {}, remove() {}, toggle() {}, contains() { return false; },
    };
  }
  addEventListener(type, callback) { this._listeners[type] = callback; }
  click() { this._listeners.click?.({stopPropagation() {}, target:this}); }
  appendChild(child) { child.parentElement=this; this.children.push(child); return child; }
  append(...items) { items.forEach(item => this.appendChild(item)); }
  insertBefore(child, before) { const index=this.children.indexOf(before); child.parentElement=this; if(index<0)this.children.push(child);else this.children.splice(index,0,child); }
  remove() { this.parentElement?.removeChild(this); this.parentElement=null; }
  prepend(...items) { this.children.unshift(...items); }
  replaceChildren(...items) { this.children = [...items]; }
  removeChild(child) { this.children = this.children.filter((x) => x !== child); }
  querySelector() { return null; }
  querySelectorAll() { return []; }
  setAttribute(name,value) { this.attributes[name]=String(value); if(name==="title")this.title=String(value); }
  getAttribute(name) { return this.attributes[name] ?? null; }
  hasAttribute(name) { return Object.hasOwn(this.attributes,name); }
  removeAttribute(name) { delete this.attributes[name]; }
  focus() {}
}

const elements = new Map();
const getElement = (id) => {
  if (!elements.has(id)) elements.set(id, new FakeElement(id));
  return elements.get(id);
};

const menuButtons = ["play", "profile", "statistics", "settings"].map((screen) => {
  const button = new FakeElement(`menu-${screen}`);
  button.dataset.openScreen = screen;
  return button;
});

const genericPanel = () => new FakeElement("generic-panel");
const document = {
  body: getElement("body"),
  documentElement: { lang: "tr", style: { setProperty() {} }, classList: { toggle() {} } },
  visibilityState: "visible",
  addEventListener() {},
  getElementById: getElement,
  createElement: (tag) => new FakeElement(tag),
  createTextNode: text => ({nodeType:3,textContent:String(text),nodeValue:String(text)}),
  createElementNS: (_namespace, tag) => new FakeElement(tag),
  querySelector(selector) {
    if (selector === '[data-open-screen="play"]') return menuButtons[0];
    if (selector === ".play-result-panel") return getElement("result-panel");
    if (selector === ".play-technical-panel") return getElement("technical-panel");
    return genericPanel();
  },
  querySelectorAll(selector) {
    if (selector === "[data-open-screen]") return menuButtons;
    if (selector === "[data-screen-panel]") return [];
    if (selector === ".play-live-panel") return [];
    return [];
  },
};

const rafCallbacks = [];
const runAnimationFrame = (now) => {
  const callbacks = rafCallbacks.splice(0, rafCallbacks.length);
  for (const callback of callbacks) callback(now);
  return callbacks.length;
};

const sandbox = {
  MutationObserver: class { observe() {} disconnect() {} },
  ...relayApi,
  RelayAppScreen: { MENU:"menu", PLAY:"play", PROFILE:"profile", STATISTICS:"statistics", SETTINGS:"settings" },
  document,
  console,
  addEventListener() {},
  performance: { now: () => 0 },
  requestAnimationFrame: (callback) => { rafCallbacks.push(callback); return rafCallbacks.length; },
  cancelAnimationFrame: () => {},
  setInterval: () => 0,
  clearInterval: () => {},
  setTimeout: () => 0,
  clearTimeout: () => {},
  fetch: async () => ({ ok: false, status: 503, json: async () => ({}) }),
  WebSocket: function WebSocket() {},
  GridshardRewardChoices: { create:() => ({ load:async()=>{}, renderInbox() {}, pendingCount:()=>0 }) },
  GridshardShopOffers: { create:() => ({ load:async()=>{}, render() {} }) },
  localStorage: { getItem() { return null; }, setItem() {}, removeItem() {} },
  crypto: { randomUUID: () => "test-uuid" },
  URL,
  Date,
  Math,
  JSON,
  Set,
  Map,
  Array,
  Object,
  String,
  Number,
  Boolean,
  Promise,
  Error,
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
vm.createContext(sandbox);

for (const relativePath of [
  ["src", "release-announcement.js"],
  ["src", "native-push.js"],
  ["src", "screens", "screen-controller.js"],
  ["src", "screens", "card-swipe.js"],
  ["src", "tutorial", "tutorial-controller.js"],
  ["src", "tutorial", "onboarding.js"],
  ["src", "battle", "board-view.js"],
  ["src", "battle", "laser-aim.js"],
  ["src", "module-view-data.js"],
  ["src", "module-device-art.js"],
  ["src", "battle", "module-motion.js"],
  ["src", "battle", "impact-brace-view.js"],
  ["src", "battle", "recoil-cannon-presentation.js"],
  ["src", "battle", "current-economy-v8.js"],
  ["src", "battle", "module-presentation-profiles.js"],
  ["src", "battle", "core-vfx-v6.js"],
  ["src", "battle", "module-vfx.js"],
  ["src", "battle", "module-card-view.js"],
  ["src", "battle", "module-card-state-view.js"],
  ["src", "battle", "graphics-tier.js"],
  ["src", "battle", "battle-presentation.js"],
  ["src", "battle", "battle-countdown.js"],
  ["src", "battle", "battle-lifecycle.js"],
  ["src", "social", "safe-chat.js"],
  ["src", "home-interface-view.js"],
  ["src", "competition-chest-art.js"],
  ["src", "detail-card-layout.js"],
]) {
  const moduleSource = fs.readFileSync(
    path.join(CLIENT_ROOT, ...relativePath),
    "utf8"
  );
  vm.runInContext(moduleSource, sandbox, { filename: relativePath.at(-1) });
}

const canonDataSource = fs.readFileSync(
  path.join(CLIENT_ROOT, "src", "canon-data.js"),
  "utf8"
);
vm.runInContext(canonDataSource, sandbox, { filename: "canon-data.js" });
const source = fs.readFileSync(path.join(CLIENT_ROOT, "src", "app.js"), "utf8");
// Private test-only seam: exercise the actual app snapshot/render paths.
// No additional API or state mutation helper ships to the browser.
const closing = source.lastIndexOf("\n})();");
assert.ok(closing>0);
const auditSeam = `
  globalThis.__battleAudit = {
    playerId:participantPlayerId,
    applyOnline:applyOnlineBattleSnapshot,
    present:renderBattleHud,
    applyLocal:applyLocalServerSnapshotEnvelope,
    core:() => client.requireModule("core-1"),
    hasModule:id => client.modules.has(id),
    enemyCard,
    rememberDestructions:rememberServerDestructions,
    bindLocal(id) { activePlayMode="local"; localServerSessionId=id; localServerState.bindSession(id); },
    cursor:() => localServerEventCursor,
    transportReady:battleTransportReady,
    onlineTransport(open) { activePlayMode="online"; pvpConnection.status=open ? "open" : "reconnecting"; pvpState.connected=open; },
    exerciseCurrentCardListeners() {
      const original=client.modules.get("core-1"), previousReady=corePowerReady, previousUse=useCorePowerOn;
      try {
        const card=createModuleCard(original);
        const replacement={...original,hp:123};
        let seen=null;
        useCorePowerOn=current=>{seen=current;};
        corePowerReady=true;
        client.modules.set("core-1",replacement);
        card.click();
        const click=seen===replacement;
        seen=null;
        card._listeners.keydown({key:"Enter",preventDefault(){}});
        const enter=seen===replacement;
        seen=null;
        card._listeners.keydown({key:" ",preventDefault(){}});
        return {click,enter,space:seen===replacement};
      } finally {
        client.modules.set("core-1",original);corePowerReady=previousReady;useCorePowerOn=previousUse;
      }
    },
  };
`;
vm.runInContext(source.slice(0,closing) + auditSeam + source.slice(closing), sandbox, { filename: "app.js" });

for (const button of menuButtons) {
  if (typeof button._listeners.click !== "function") {
    throw new Error(`Menü click handler bağlanmadı: ${button.dataset.openScreen}`);
  }
}

// Profil menüsü sunucu hazır olmasa bile router seviyesinde açılabilmeli.
menuButtons.find((x) => x.dataset.openScreen === "profile")._listeners.click();
if (document.body.dataset.appScreen !== "profile") {
  throw new Error(`Profil menüsü açılmadı: ${document.body.dataset.appScreen}`);
}


// Beta.26: Oyna doğrudan tek çevrimiçi hazırlık akışını açar.
const playButton = menuButtons.find((x) => x.dataset.openScreen === "play");
playButton.disabled = false;
playButton._listeners.click();

if (document.body.dataset.appScreen !== "play") {
  throw new Error(`Oyna menüsü açılmadı: ${document.body.dataset.appScreen}`);
}
if (document.body.dataset.playMode !== "online") {
  throw new Error(`Oyna doğrudan hazırlık modunu açmadı: ${document.body.dataset.playMode}`);
}
if (document.body.dataset.onlineStatus !== "idle") {
  throw new Error(`Oyna çevrimiçi hazırlık ekranına gitmedi: ${document.body.dataset.onlineStatus}`);
}

// Ürün arayüzünde yerel mod seçimi yoktur; otomatik savaş regresyonu yalnız
// test API'sindeki sunucu AI yardımcısıyla sürdürülür.
sandbox.window.__GRIDSHARD_TEST_API.startQuickLocalBattle();

if (document.body.dataset.playMode !== "local") {
  throw new Error(`Yerel savaş modu açılmadı: ${document.body.dataset.playMode}`);
}

if (document.body.dataset.localStatus !== "battle") {
  throw new Error(`Savaş alanına doğrudan geçilemedi: ${document.body.dataset.localStatus}`);
}

const battleBoard = getElement("board");
if (!battleBoard) {
  throw new Error("Savaş alanı board elementi bulunamadı.");
}

const quickState = sandbox.window.__GRIDSHARD_TEST_API?.getBattleState?.();
if (!quickState || quickState.pool_size !== 6 || quickState.started !== true) {
  throw new Error(`Hızlı savaş durumu geçersiz: ${JSON.stringify(quickState)}`);
}

if (rafCallbacks.length === 0) {
  throw new Error("Savaş requestAnimationFrame döngüsü kurulmadı.");
}

// Savaş yalnız sunucu BattleEngine'inde çalışır: sunucu anlık görüntüsü
// gelmeden sayaç ilerlemez ve istemci kendi başına savaş simüle etmez.
for (let ms = 1000; ms <= 16000; ms += 1000) {
  runAnimationFrame(ms);
}
if (getElement("battle-time").textContent !== "00:00.0") {
  throw new Error(`Sunucu olmadan savaş sayacı ilerledi: ${getElement("battle-time").textContent}`);
}
if ("rotateModule" in sandbox.window.__GRIDSHARD_TEST_API) {
  throw new Error("Eski modül döndürme komutu test API'sinde kaldı.");
}
if ("directions" in sandbox.window.__GRIDSHARD_TEST_API.getBattleState()) {
  throw new Error("Eski port yönleri savaş durumunda kaldı.");
}

// Sunucu oturumu yokken deste kartı istemcide yerleşmez.
sandbox.window.__GRIDSHARD_TEST_API.deployModule("laser");
const activeWithoutServer = sandbox.window.__GRIDSHARD_TEST_API.getBattleState().active_module_ids;
if (activeWithoutServer.some((moduleId) => moduleId !== "core-1")) {
  throw new Error(`Sunucusuz yerleşim yapıldı: ${JSON.stringify(activeWithoutServer)}`);
}

(async () => {
  // Sunucu 503 döndüğünde AI savaşı açılmaz; oyuncu hazırlık ekranına döner.
  for (let index = 0; index < 20; index += 1) {
    await new Promise((resolve) => setImmediate(resolve));
  }
  if (document.body.dataset.localStatus !== "setup") {
    throw new Error(`Sunucusuz savaş hazırlığa dönmedi: ${document.body.dataset.localStatus}`);
  }
  const audit=sandbox.__battleAudit;
  assert.deepEqual({...audit.exerciseCurrentCardListeners()},{click:true,enter:true,space:true});
  const core=(id,hp,maxHp) => ({instance_id:id,definition_id:"core",name_tr:"Çekirdek",status:"active",x:2,y:1,hp,max_hp:maxHp});
  const snapshot=(tick,hp,maxHp) => ({session_id:"audit-local",tick,elapsed_ms:tick*100,status:"running",
    players:{[audit.playerId]:{player_id:audit.playerId,modules:[core("own",hp,maxHp)],circuit_credits:6},
      enemy:{player_id:"enemy",modules:[core("enemy",hp,maxHp)]}}});
  audit.bindLocal("audit-local");
  assert.equal(audit.applyOnline(snapshot(10,450,450)),true);
  audit.present();
  assert.equal(audit.core().hp,450);
  assert.equal(audit.core().maxHp,450);
  assert.equal(audit.enemyCard("enemy-core","Çekirdek",450,450,"core").style["--hp-ratio"],"1");
  assert.equal(audit.applyLocal({snapshot:snapshot(11,450,600),events:[],event_cursor:9}),true);
  assert.equal(audit.core().maxHp,600);
  const card=audit.enemyCard("enemy-core","Çekirdek",450,600,"core");
  assert.equal(card.style["--hp-ratio"],"0.75");
  assert.equal(card.title,"Çekirdek · HP 450/600");
  assert.equal(getElement("enemy-board-status").textContent,"Çekirdek 450/600");
  assert.equal(audit.applyLocal({snapshot:snapshot(10,450,450),events:[],event_cursor:8}),false);
  assert.equal(audit.core().maxHp,600);
  assert.equal(audit.cursor(),9);
  assert.equal(audit.applyLocal({snapshot:{...snapshot(12,1,1),session_id:"previous-match"}}),false);
  assert.equal(audit.core().hp,450);
  audit.onlineTransport(false);
  audit.bindLocal("audit-local");
  audit.rememberDestructions([{type:"module_destroyed",at_ms:1200,data:{player_id:audit.playerId,module_id:"own"}}]);
  assert.equal(audit.applyLocal({snapshot:snapshot(12,450,600),events:[],event_cursor:10}),true);
  assert.equal(audit.core().hp,0,"local snapshot at destruction time cannot revive the module");
  assert.equal(audit.applyLocal({snapshot:snapshot(13,90,600),events:[],event_cursor:11}),true);
  assert.equal(audit.core().hp,90,"a later authoritative revival remains valid");
  const longBattle = snapshot(6000, 90, 600);
  const ownModules = longBattle.players[audit.playerId].modules;
  const laser = {instance_id:"active-laser",definition_id:"laser",status:"active",x:0,y:0,hp:100,max_hp:100};
  ownModules.push(laser);
  assert.equal(audit.applyOnline(longBattle), true);
  assert.equal(audit.hasModule(laser.instance_id), true);
  laser.status = "destroyed";
  laser.hp = 0;
  audit.applyOnline(longBattle, true);
  assert.equal(audit.hasModule(laser.instance_id), false, "destroyed deployments leave the render state");
  ownModules.push(...Array.from({length:500}, (_, i) => ({...laser,instance_id:`old-laser-${i}`})));
  ownModules.push({...laser,instance_id:"next-laser",status:"active",hp:100});
  assert.equal(audit.applyLocal({snapshot:longBattle}), true);
  assert.equal(audit.hasModule("old-laser-499"), false, "the historical snapshot must not register dead cards again");
  assert.equal(audit.hasModule("next-laser"), true);
  audit.onlineTransport(false);
  assert.equal(audit.transportReady(),false);
  audit.onlineTransport(true);
  assert.equal(audit.transportReady(),true);
  console.log("app startup + menu + server-only battle guard test passed");
  process.exit(0);
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
