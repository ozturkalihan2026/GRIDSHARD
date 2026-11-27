"use strict";

const assert = require("assert");
const fs = require("fs");

const html = fs.readFileSync("./index.html", "utf8");
const app = fs.readFileSync("./src/app.js", "utf8");
const css = fs.readFileSync("./src/canon.css", "utf8");

assert.ok(html.includes('id="leaderboard-current-group"'));
assert.ok(!html.includes('id="leaderboard-arena-filter"'));
assert.ok(app.includes('/leaderboards?player_id=${encodeURIComponent(ticket.playerId)}'));
assert.ok(app.includes("viewer_trophy_group"));
assert.ok(css.includes("grid-template-rows:auto auto auto minmax(0,1fr) auto"));

assert.ok(css.includes("--wheel-label-radius:82px"));
assert.ok(css.includes(".daily-meta-wheel.has-result ~ .daily-meta-wheel-focus"));
assert.match(css, /\.daily-meta-wheel-shell\s*\{[^}]*--daily-meta-slice:calc\(1turn \/ 5\);/);
assert.match(css, /\.daily-meta-wheel\s*\{[^}]*conic-gradient\(from var\(--daily-meta-slice-start\),[^}]*0 var\(--daily-meta-slice\)/);
assert.match(css, /\.daily-meta-wheel-focus\s*\{[^}]*conic-gradient\(from var\(--daily-meta-slice-start\),[^}]*0 var\(--daily-meta-slice\)/);
assert.ok(css.includes("translateY(-50%)"));

// 8A circuit contract; executable routing/lifecycle checks live separately.
assert.ok(app.includes("function circuitCableRoutes(modules)"));
assert.ok(app.includes("m.operational===false"));
assert.ok(app.includes("function shortestCircuitPaths(graph, sourceKey)"));
assert.ok(app.includes("energizedEdges.add"));

assert.ok(html.includes('data-team-panel="management"'));
assert.ok(!html.includes('id="team-management-dialog"'));
assert.ok(app.includes('action.textContent = "TAKIMDAN AYRIL"'));
assert.ok(app.includes('remove.textContent = "TAKIMDAN ÇIKAR"'));
assert.ok(app.includes('/leave`'));
assert.ok(html.includes('id="battle-emoji-button"'));
assert.ok(app.includes('kind:"send_battle_emoji"'));
assert.ok(app.includes('event?.type === "battle_emoji"'));
assert.ok(html.includes('id="account-data-export"'));
assert.ok(html.includes('id="account-data-delete"'));
assert.ok(html.includes('id="account-recovery-confirm"'));
assert.ok(html.includes('id="account-push-enable"'));
assert.ok(html.includes('id="account-push-disable"'));
// Özel mesajda serbest yazı kutusu yoktur; hazır mesaj seçici vardır.
assert.ok(html.includes('id="direct-message-picker"'));
assert.ok(!html.includes('id="direct-message-form"'));
assert.ok(html.includes('id="friend-invite-create"'));
assert.ok(app.includes("function parseGridshardDeepLink"));
assert.ok(app.includes("gridshard:deep-link"));
assert.ok(app.includes("invite-codes/accept"));
assert.ok(app.includes('"appUrlOpen"'));
// Push kaydı ortak denetleyicide (native-push.js); app.js yalnız onu bağlar.
assert.ok(app.includes("GridshardNativePush?.NativePushController"));
assert.ok(app.includes('kind:"inbox"'));
assert.ok(html.indexOf('src="./src/native-push.js"') < html.indexOf('src="./src/app.js"'));
assert.ok(app.includes("function createRewardChestButton"));
assert.ok(!app.includes('preview.className = "leaderboard-reward-preview"'));
assert.ok(html.includes('id="daily-meta-effect"'));
assert.ok(!html.includes('id="event-period-copy"'));

console.log("beta62 regression contract passed");
