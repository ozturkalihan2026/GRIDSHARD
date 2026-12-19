"use strict";

const assert = require("assert");
const fs = require("fs");
const {
  RelayBattleClient,
  MODULE_STATUS,
} = require("../src/relay-client.js");

const html = fs.readFileSync("./index.html", "utf8");
const app = fs.readFileSync("./src/app.js", "utf8");
const css = fs.readFileSync("./src/canon.css", "utf8");

assert.ok(!html.includes('id="mobile-battle-tabs"'));
assert.ok(!html.includes('id="mobile-placement-controls"'));
assert.ok(!html.includes('data-mobile-battle-panel="player"'));
assert.ok(!html.includes('id="mobile-return-module"'));
assert.ok(!html.includes('id="mobile-cancel-placement"'));
assert.ok(html.includes('class="duel-side duel-enemy-side"'));
assert.ok(html.includes('class="duel-side duel-player-side"'));
assert.ok(app.includes('target:"#module-shelf"'));
assert.match(app, /card\.addEventListener\("click", \(\) => \{\s*if \(!activeSignalLine\(\) .*deployDeckModule\(module\)/);
assert.ok(!app.includes("placeTapSelectionOnCell"));
assert.ok(!app.includes("tapSelectedModuleId"));
assert.ok(!app.includes("mobileBattleController"));

assert.ok(css.includes("Beta.67 — one portrait battle surface"));
assert.ok(!css.includes("data-mobile-battle-panel"));
// Profil sayfalarının altındaki sabit sekme çubuğu ve ona ayrılan alt boşluk
// kalktı (üç çizgi menüsü: tests/lobby-menu.test.js).
assert.ok(!css.includes("padding-bottom:calc(76px + env(safe-area-inset-bottom))"));
assert.ok(!html.includes("profile-terminal-tabs"));

const commands = [];
const client = new RelayBattleClient({
  unlockAtMs:0,
  circuitCredits:200,
  emitCommand:(command) => commands.push(command),
  modules:[
    {
      instanceId:"active-1",
      nameTr:"Lazer",
      hp:100,
      maxHp:100,
      status:MODULE_STATUS.ACTIVE,
      position:{x:1,y:1},
    },
    {
      instanceId:"reserve-1",
      nameTr:"Kalkan",
      hp:100,
      maxHp:100,
      status:MODULE_STATUS.RESERVE,
      position:null,
    },
  ],
});

assert.strictEqual(commands.length, 0);
assert.strictEqual(commands.length, 0);
assert.strictEqual(client.deployDefinition("shield", 2).ok, true);
assert.strictEqual(commands[0].kind, "deploy_module");
assert.strictEqual(commands[0].payload.definition_id, "shield");
assert.match(commands[0].payload.placement_id, /-1$/);
assert.equal(Object.hasOwn(commands[0].payload, 'zone_cell'), false);
assert.equal(client.deployDefinition("laser", 3, {x:4,y:1}).ok, true);
assert.equal(commands[1].payload.zone_cell, '4,1');

console.log("beta67 mobile battle and profile terminal contract passed");
