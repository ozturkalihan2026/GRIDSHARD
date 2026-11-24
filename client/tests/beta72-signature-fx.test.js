const assert = require("assert");
const fs = require("fs");

const app = fs.readFileSync("./src/app.js", "utf8");
const css = fs.readFileSync("./src/canon.css", "utf8");
const styles = fs.readFileSync("./src/styles.css", "utf8");

require("../src/gridshard-audio.js");
const cues = global.GRIDSHARD_SFX_CUES;

const vfx=fs.readFileSync('./src/battle/module-vfx.js','utf8');
for(const type of ['attack_performed','module_repaired','module_debuff_removed','damage_reflected','amplifier_pulse','module_signature_triggered'])assert.ok(vfx.includes(type),type);
assert.ok(!app.includes('presentSignatureEvent'));

// Arena sarsıntısı tek yoldan geçer; eski sınıflar kalmadı.
assert.ok(app.includes("function pulseArenaImpact(level=\"light\")"));
assert.ok(!app.includes("fx-module-impact") && !app.includes("fx-core-impact"));
assert.ok(!styles.includes("fx-module-impact") && !styles.includes("fx-core-impact"));
for (const level of ["light", "medium", "heavy", "core"]) {
  assert.ok(css.includes(`.duel-arena.fx-arena-pulse-${level} {`), `${level} sarsıntısı yok`);
}
assert.ok(app.includes("settingsState.settings?.vibration_enabled === false"));

// Hareket azaltma tercihinde sarsıntı yerine parlama kullanılır.
const reducedMotion = css.slice(css.indexOf("/* Hareket azaltma: sarsıntı yerine kısa parlama"));
assert.ok(reducedMotion.includes("animation:gs-arena-flash"));
assert.ok(reducedMotion.includes(".module-signature-effect > i"));

// Kart imza rozetleri anlık görüntüden gelir ve kart imzasına katılır.
assert.equal((app.match(/signatureBadges:normalizeSignatureBadges\(/g) || []).length, 2);
assert.ok(app.includes("applyOwnBattleModules(ownPlayer, snapshot)"));
assert.ok(app.includes("applyOwnBattleModules(player, snapshot)"));
assert.ok(app.includes("signatureBadges:module.signatureBadges,"));
assert.ok(app.includes("normalizeSignatureBadges(moduleLike.signatureBadges).map("));
const cardView = fs.readFileSync("./src/battle/module-card-state-view.js", "utf8");
assert.ok(cardView.includes("module-signature-row"));
assert.ok(cardView.includes("model.signatureBadges"));

// Ses adları mevcut dosyalara bağlanır; Beta.71 mobil biçimleri dosya adıyla seçer.
const formats = fs.readFileSync("./src/gridshard-audio-formats.js", "utf8");
for (const cue of [
 "kill_confirm", "module_lost", "shield_activate", "warning", "plasma_mortar_fire", "quantum_repeater_fire",
]) {
  assert.ok(cues[cue], `${cue} ipucu yok`);
  const asset = cues[cue].asset.replace("./assets/audio/", "");
  assert.ok(fs.existsSync(`./assets/audio/${asset}`), `${asset} dosyası yok`);
  assert.ok(formats.includes(`"${asset.replace(".wav", "")}"`), `${asset} mobil biçimi yok`);
}

// Rozet ve efekt yazıları opak koyu zeminde en az 7:1 kontrast verir.
function rgb(hex) {
  const value = hex.replace("#", "");
  return [0, 2, 4].map((index) => parseInt(value.slice(index, index + 2), 16));
}
function luminance(color) {
  const [r, g, b] = color.map((channel) => {
    const v = channel / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrast(foreground, background) {
  const [high, low] = [luminance(rgb(foreground)), luminance(rgb(background))].sort((a, b) => b - a);
  return (high + 0.05) / (low + 0.05);
}
const signatureBlock = css.slice(css.indexOf("/* Beta.72 — imza efektleri"));
assert.ok(signatureBlock.includes("background:#06111f;"));
const inks = [
  ...signatureBlock.matchAll(/--(?:signature-color|badge-ink):(#[0-9a-fA-F]{6})/g),
].map((match) => match[1]);
assert.ok(inks.length >= 20);
for (const ink of inks) {
  assert.ok(contrast(ink, "#06111f") >= 7, `${ink} kontrastı yetersiz`);
}
