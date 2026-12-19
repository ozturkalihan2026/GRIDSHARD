"use strict";

const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const esbuild = require("esbuild");
const { apiBaseForBuild } = require("./mobile-network-policy.js");
const { clientVersion, assertClientVersion } = require("./client-version.js");
const { packagedScripts } = require("./mobile-distribution-policy.js");

const TARGETS = ["chrome109", "safari15"];
const digest = (bytes) => crypto.createHash("sha256").update(bytes).digest("hex");
const readText = (file) => fs.readFileSync(file, "utf8").replace(/\r\n/g, "\n");

function readBuildBlock(html, kind) {
  const start = `<!-- build:${kind} -->`;
  const end = `<!-- /build:${kind} -->`;
  if (html.split(start).length !== 2 || html.split(end).length !== 2) {
    throw new Error(`Tek bir ${kind} derleme bloğu gerekli.`);
  }
  const from = html.indexOf(start);
  const to = html.indexOf(end);
  if (to < from) throw new Error(`${kind} derleme bloğu kapanışı geçersiz.`);
  const body = html.slice(from + start.length, to);
  // Bunlar genel bir HTML ayrıştırıcısı değil, açık derleme bloklarıdır. Sıra
  // önemli olduğundan async/module betik veya media'lı stil gelirse derleme durur.
  const pattern = kind === "scripts"
    ? /<script\s+src="(\.\/src\/[^"?#]+\.js)"\s*>\s*<\/script>/g
    : /<link\s+rel="stylesheet"\s+href="(\.\/src\/[^"?#]+\.css)"\s*\/?\s*>/g;
  const inputs = [...body.matchAll(pattern)].map((match) => match[1]);
  if (!inputs.length || new Set(inputs).size !== inputs.length || body.replace(pattern, "").trim()) {
    throw new Error(`${kind} bloğunda desteklenmeyen veya yinelenen etiket var.`);
  }
  return { inputs, text: html.slice(from, to + end.length) };
}

function sourceFile(source, relative) {
  const file = fs.realpathSync(path.resolve(source, relative));
  const within = path.relative(source, file);
  if (!within || within.startsWith("..") || path.isAbsolute(within)) {
    throw new Error(`İstemci dışına çıkan kaynak: ${relative}`);
  }
  return file;
}

function assertOutputDirectory(root, directory) {
  const resolved = path.resolve(directory);
  const name = path.basename(resolved);
  if (path.dirname(resolved) !== root || !(name === "dist" || name.startsWith(".client-build-"))) {
    throw new Error("Derleme yalnız proje içindeki yönetilen çıktı klasörüne yazabilir.");
  }
  if (fs.existsSync(resolved)) {
    const stat = fs.lstatSync(resolved);
    if (stat.isSymbolicLink() || !stat.isDirectory()) throw new Error("Çıktı klasörü gerçek bir dizin olmalıdır.");
  }
}

// Mobil ses türevlerini (tools/encode_mobile_audio.py) doğrular ve pakete
// alınmayacak kanonik WAV'ları döndürür. İstemci yalnız
// gridshard-audio-formats.js listesindeki türevi çalar; türevi her biçimde
// doğrulanan WAV pakete girmez. Türevi olmayan WAV'lar paket içinde kalır.
function compressedAudioReplacements(source, scripts, environment) {
  const replaced = new Set();
  if (!scripts.includes("./src/gridshard-audio.js") || !scripts.includes("./src/gridshard-audio-formats.js")) {
    return replaced;
  }
  const audioRoot = path.join(source, "assets", "audio");
  const manifestPath = path.join(audioRoot, "mobile", "manifest.json");
  if (!fs.existsSync(manifestPath)) return replaced; // Türev yok: istemci WAV çalar.
  const manifest = JSON.parse(readText(manifestPath));
  const formats = manifest.formats;
  if (manifest.version !== 1 || !Array.isArray(formats) || !formats.length
      || !formats.every((extension) => /^[a-z0-9]+$/.test(extension))
      || !manifest.sources || typeof manifest.sources !== "object") {
    throw new Error("Mobil ses manifesti geçersiz; python tools/encode_mobile_audio.py ile yeniden üretin.");
  }
  const context = vm.createContext({});
  vm.runInContext(readText(sourceFile(source, "./src/gridshard-audio-formats.js")), context);
  if(scripts.includes('./src/canon-data.js'))vm.runInContext(readText(sourceFile(source,'./src/canon-data.js')),context,{timeout:1000});
  const recoilEnabled=Boolean(context.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='recoil_cannon'));
  const emberEnabled=Boolean(context.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='ember_launcher'));
  const impactGuardEnabled=Boolean(context.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='impact_guard'));
  const recoveryBeaconEnabled=Boolean(context.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='recovery_beacon'));
  const thresholdShieldEnabled=Boolean(context.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='threshold_shield'));
  const runtime = context.GRIDSHARD_AUDIO_ENCODINGS;
  if (runtime?.version !== manifest.version
      || JSON.stringify(Object.keys(runtime.formats || {}).sort()) !== JSON.stringify([...formats].sort())) {
    throw new Error("Ses türevi listesi manifestle eşleşmiyor; python tools/encode_mobile_audio.py çalıştırın.");
  }
  const listed = formats.map((extension) => new Set(runtime.formats[extension]));
  for (const name of new Set(listed.flatMap((names) => [...names]))) {
    const entry = manifest.sources[name];
    if (!/^(?:[a-z0-9_-]+\/)*[a-z0-9_-]+$/.test(name) || !entry) throw new Error(`Manifestte olmayan ses türevi: ${name}`);
    if(name.startsWith('candidates-v1/recoil_cannon-')&&!recoilEnabled)continue;
    if(name.startsWith('candidates-v1/ember_launcher-')&&!emberEnabled)continue;
    if(name.startsWith('candidates-v1/impact_guard-')&&!impactGuardEnabled)continue;
    if(name.startsWith('candidates-v1/recovery_beacon-')&&!recoveryBeaconEnabled)continue;
    if(name.startsWith('candidates-v1/threshold_shield-')&&!thresholdShieldEnabled)continue;
    const wav = path.join(audioRoot, `${name}.wav`);
    if (!fs.existsSync(wav)) throw new Error(`Türevi listelenen sesin kanonik WAV dosyası yok: ${name}.wav`);
    if (digest(fs.readFileSync(wav)) !== entry.sha256) {
      throw new Error(`${name}.wav mobil türevinden yeni; önce python tools/encode_mobile_audio.py çalıştırın.`);
    }
    formats.forEach((extension, index) => {
      if (!listed[index].has(name)) return;
      const file = path.join(audioRoot, "mobile", `${name}.${extension}`);
      if (!fs.existsSync(file) || fs.statSync(file).size !== entry[`${extension}_bytes`]) {
        throw new Error(`Ses türevi eksik veya bozuk: ${name}.${extension}`);
      }
      if (entry[`${extension}_sha256`] && digest(fs.readFileSync(file)) !== entry[`${extension}_sha256`]) {
        throw new Error(`Ses türevi içeriği bozuk: ${name}.${extension}`);
      }
    });
    if (listed.every((names) => names.has(name))) replaced.add(path.resolve(wav));
  }
  // Kanonik WAV'ları korumak isteyen paket (ör. yedek çözümleme denemesi) için.
  return environment.GRIDSHARD_MOBILE_KEEP_WAV === "1" ? new Set() : replaced;
}

function runtimeAssets(source, html, scripts, omittedWav) {
  const assets = new Set();
  const moduleContext=vm.createContext({});
  if(scripts.includes('./src/canon-data.js'))vm.runInContext(readText(sourceFile(source,'./src/canon-data.js')),moduleContext,{timeout:1000});
  const recoilEnabled=Boolean(moduleContext.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='recoil_cannon'));
  const emberEnabled=Boolean(moduleContext.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='ember_launcher'));
  const impactGuardEnabled=Boolean(moduleContext.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='impact_guard'));
  const recoveryBeaconEnabled=Boolean(moduleContext.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='recovery_beacon'));
  const thresholdShieldEnabled=Boolean(moduleContext.GRIDSHARD_CANON_MODULES?.some(m=>m.id==='threshold_shield'));
  const add = (raw) => {
    const relative = String(raw).split(/[?#]/, 1)[0].replace(/^\.\//, "");
    if (!/^assets\/(?:[a-zA-Z0-9_-]+\/)*[a-zA-Z0-9_.-]+$/.test(relative)
        || relative.split("/").some((part) => part.startsWith("."))) {
      throw new Error(`Geçersiz paket varlığı: ${raw}`);
    }
    if (!/\.(?:png|jpe?g|webp|svg|gif|woff2?|wav|ogg|m4a)$/.test(relative)
        || /(?:^|[\/_-])(?:secret|private|test|debug|old|backup|keystore|credential|token|key)(?:[\/_-]|\.)/i.test(relative)) {
      throw new Error(`Paket için yasaklı varlık: ${raw}`);
    }
    // Validate even inactive paths above. Only admitted compiled content is
    // copied; a declaration cannot smuggle assets into the 24-card package.
    if(!recoilEnabled && /^assets\/(?:ui\/module-candidates-v1\/recoil_cannon|audio\/(?:mobile\/)?candidates-v1\/recoil_cannon)/.test(relative))return;
    if(!emberEnabled && /^assets\/(?:ui\/module-candidates-v1\/ember_launcher|audio\/(?:mobile\/)?candidates-v1\/ember_launcher)/.test(relative))return;
    if(!impactGuardEnabled && /^assets\/(?:ui\/module-candidates-v1\/impact_guard|audio\/(?:mobile\/)?candidates-v1\/impact_guard)/.test(relative))return;
    if(!recoveryBeaconEnabled && /^assets\/(?:ui\/module-candidates-v1\/recovery_beacon|audio\/(?:mobile\/)?candidates-v1\/recovery_beacon)/.test(relative))return;
    if(!thresholdShieldEnabled && /^assets\/(?:ui\/module-candidates-v1\/threshold_shield|audio\/(?:mobile\/)?candidates-v1\/threshold_shield)/.test(relative))return;
    // Bakır Şafak stays in source for a future listening review.
    if (/^assets\/audio\/(?:mobile\/)?menu_v2110_bakir_safak\.(?:wav|ogg|m4a)$/.test(relative)) return;
    let component = source;
    for (const part of relative.split("/")) {
      component = path.join(component, part);
      if (fs.lstatSync(component).isSymbolicLink()) throw new Error(`Paket varlığında sembolik bağlantı: ${raw}`);
    }
    const file = sourceFile(source, `./${relative}`);
    if (!fs.statSync(file).isFile()) throw new Error(`Paket varlığı dosya değil: ${raw}`);
    if (!omittedWav.has(file)) assets.add(relative);
  };
  for (const match of html.matchAll(/(?:src|href)="(\.\/assets\/[^"\s]+)"/g)) add(match[1]);
  // Authored cosmetics also retain canonical source paths for the server's
  // catalog hash check. CSS media-* copies alone do not satisfy that contract.
  if (scripts.includes("./src/liveops-cosmetic-catalog.js")) {
    const context = vm.createContext({});
    vm.runInContext(readText(sourceFile(source,"./src/liveops-cosmetic-catalog.js")),context,{timeout:1000});
    const pending = [context.GRIDSHARD_LIVEOPS_COSMETICS];
    while (pending.length) {
      const item = pending.pop();
      if (!item || typeof item !== "object") continue;
      for (const [key,value] of Object.entries(item)) {
        if (key === "asset") {
          if (!value || typeof value.path !== "string" || !/^[a-f0-9]{64}$/.test(value.sha256)) throw new Error("Kozmetik kaynak kaydı geçersiz.");
          add(value.path);
          if (digest(fs.readFileSync(sourceFile(source,"./"+value.path))) !== value.sha256) throw new Error("Kozmetik kaynak hash kaydı uyuşmuyor.");
        } else if (value && typeof value === "object") pending.push(value);
      }
    }
  }
  // Painted yaw frames are selected from generated data, so their paths do not
  // appear as HTML img tags. Include the actual registry in web/mobile bundles.
  if(scripts.includes("./src/module-layer-data.js")){
    const context=moduleContext;
    vm.runInContext(readText(sourceFile(source,"./src/module-layer-data.js")),context,{timeout:1000});
    if(scripts.includes('./src/battle/recoil-cannon-art-data.js'))
      vm.runInContext(readText(sourceFile(source,'./src/battle/recoil-cannon-art-data.js')),context,{timeout:1000});
    if(scripts.includes('./src/battle/ember-launcher-art-data.js'))
      vm.runInContext(readText(sourceFile(source,'./src/battle/ember-launcher-art-data.js')),context,{timeout:1000});
    if(scripts.includes('./src/battle/impact-guard-art-data.js'))
      vm.runInContext(readText(sourceFile(source,'./src/battle/impact-guard-art-data.js')),context,{timeout:1000});
    if(scripts.includes('./src/battle/recovery-beacon-art-data.js'))
      vm.runInContext(readText(sourceFile(source,'./src/battle/recovery-beacon-art-data.js')),context,{timeout:1000});
    if(scripts.includes('./src/battle/threshold-shield-art-data.js'))
      vm.runInContext(readText(sourceFile(source,'./src/battle/threshold-shield-art-data.js')),context,{timeout:1000});
    if(scripts.includes('./src/battle/lock-cannon-art-data.js'))
      vm.runInContext(readText(sourceFile(source,'./src/battle/lock-cannon-art-data.js')),context,{timeout:1000});
    if(scripts.includes('./src/battle/impact-brace-art-data.js'))
      vm.runInContext(readText(sourceFile(source,'./src/battle/impact-brace-art-data.js')),context,{timeout:1000});
    const pending=[context.GridshardModuleLayerData];
    while(pending.length){const item=pending.pop();if(!item||typeof item!=="object")continue;
      for(const [key,value]of Object.entries(item)){
        if(key==="src"&&typeof value==="string")add("./"+value.replace(/^\.\//,""));
        else if(value&&typeof value==="object")pending.push(value);
      }
    }
  }
  const webManifest = JSON.parse(readText(sourceFile(source, "./manifest.webmanifest")));
  for (const icon of webManifest.icons || []) add(icon.src);
  if (scripts.includes("./src/gridshard-audio.js")) {
    const audioScripts = [
      "./src/gridshard-audio.js",
      "./src/battle/module-presentation-profiles.js",
      "./src/expedition-audio-assets.js",
    ];
    const audioScript = audioScripts.filter(entry => scripts.includes(entry))
      .map(entry => readText(sourceFile(source, entry))).join("\n");
    const audioNames = new Set();
    for (const match of html.matchAll(/\.\/assets\/audio\/((?:[a-z0-9_-]+\/)*[a-z0-9_-]+)\.wav/g)) audioNames.add(match[1]);
    for (const match of audioScript.matchAll(/["']\.\/assets\/audio\/((?:[a-z0-9_-]+\/)*[a-z0-9_-]+)\.wav["']/g)) {
      audioNames.add(match[1]);
      add(`./assets/audio/${match[1]}.wav`);
    }
    if (scripts.includes("./src/gridshard-audio-formats.js")) {
      const context = vm.createContext({});
      vm.runInContext(readText(sourceFile(source, "./src/gridshard-audio-formats.js")), context);
      for (const [extension, names] of Object.entries(context.GRIDSHARD_AUDIO_ENCODINGS?.formats || {})) {
        for (const name of names) {
          if (audioNames.has(name)) add(`./assets/audio/mobile/${name}.${extension}`);
        }
      }
    }
  }
  return [...assets].sort();
}

function stripDevelopmentBlocks(script) {
  const start = "/* build:development-only */";
  const end = "/* /build:development-only */";
  const starts = script.split(start).length - 1;
  const ends = script.split(end).length - 1;
  if (starts !== ends) throw new Error("Geliştirme bloğu kapanışı geçersiz.");
  for (let i = 0; i < starts; i += 1) {
    const from = script.indexOf(start);
    const to = script.indexOf(end, from + start.length);
    if (to < from) throw new Error("Geliştirme bloğu sırası geçersiz.");
    script = script.slice(0, from) + script.slice(to + end.length);
  }
  return script;
}

async function buildClient({ root = path.resolve(__dirname, ".."), mobile = false, environment = process.env } = {}) {
  root = fs.realpathSync(root);
  const source = fs.realpathSync(path.join(root, "client"));
  const destination = path.join(root, "dist");
  const apiBase = apiBaseForBuild(environment, mobile);
  const html = readText(path.join(source, "index.html"));
  const release = clientVersion(root);
  assertClientVersion(html, release);
  const scripts = readBuildBlock(html, "scripts");
  // Retain native-store.js in source control; omit the SDK bridge from 2.5+.
  scripts.inputs = packagedScripts(scripts.inputs, release.versionName);
  const styles = readBuildBlock(html, "styles");
  const omittedWav = compressedAudioReplacements(source, scripts.inputs, environment);
  const runtimeTag = '<script src="./runtime-config.js"></script>';
  if (html.split(runtimeTag).length !== 2 || html.indexOf(runtimeTag) > html.indexOf(scripts.text)) {
    throw new Error("Runtime API ayarı uygulama betiklerinden önce, bir kez yüklenmelidir.");
  }
  assertOutputDirectory(root, destination);
  const staging = fs.mkdtempSync(path.join(root, ".client-build-"));
  try {
    const bundleDirectory = path.join(staging, "bundles");
    fs.mkdirSync(bundleDirectory);
    // Klasik betiklerin yürütme sırası ve window/globalThis dışa aktarımları
    // korunur. Ayırıcı, sondaki yorum/ASI kaynaklı sınır hatalarını da önler.
    const scriptSource = scripts.inputs.map((input) => stripDevelopmentBlocks(readText(sourceFile(source, input)))).join("\n;\n");
    const [javascript, css] = await Promise.all([
      esbuild.transform(scriptSource, {
        loader: "js", sourcefile: "gridshard.js", target: TARGETS,
        minify: true, keepNames: true, charset: "utf8", legalComments: "inline",
        sourcemap: false,
      }),
      esbuild.build({
        stdin: {
          contents: styles.inputs.map((input) => {
            sourceFile(source, input);
            return `@import ${JSON.stringify(input)};`;
          }).join("\n"),
          resolveDir: source, sourcefile: "gridshard.css", loader: "css",
        },
        outdir: bundleDirectory, bundle: true, minify: true, target: TARGETS,
        charset: "utf8", legalComments: "inline", sourcemap: false, write: false,
        assetNames: "media-[name]-[hash]",
        loader: { ".png": "file", ".jpg": "file", ".jpeg": "file", ".svg": "file", ".webp": "file", ".woff": "file", ".woff2": "file" },
      }),
    ]);
    const cssOutputs = css.outputFiles.filter((file) => file.path.endsWith(".css"));
    if (cssOutputs.length !== 1) throw new Error("Tek bir birleşik stil çıktısı bekleniyor.");
    const immutable = {};
    function writeBundle(extension, bytes) {
      const sha256 = digest(bytes);
      const relative = `bundles/gridshard-${sha256.slice(0, 16)}.${extension}`;
      fs.writeFileSync(path.join(staging, relative), bytes);
      immutable[relative] = { sha256, bytes: Buffer.byteLength(bytes) };
      return `./${relative}`;
    }
    const jsUrl = writeBundle("js", javascript.code);
    if (/__GRIDSHARD_TEST_API|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----|com\.example\.gridshard/.test(javascript.code)) {
      throw new Error("Derlenmiş JavaScript test kancası, eski kimlik veya özel anahtar içeriyor.");
    }
    const cssUrl = writeBundle("css", cssOutputs[0].contents);
    for (const file of css.outputFiles.filter((file) => !file.path.endsWith(".css"))) {
      if (path.dirname(file.path) !== bundleDirectory) throw new Error("Beklenmeyen CSS varlık yolu.");
      fs.writeFileSync(file.path, file.contents);
    }
    const outputHtml = html
      .replace(scripts.text, `<script src="${jsUrl}"></script>`)
      .replace(styles.text, `<link rel="stylesheet" href="${cssUrl}" />`);
    if (/(?:src|href)="\.\/src\//.test(outputHtml)) {
      throw new Error("Derleme bloğu dışında paketlenmemiş kaynak kaldı.");
    }
    fs.writeFileSync(path.join(staging, "index.html"), outputHtml);
    const runtime = `globalThis.GRIDSHARD_API_BASE_URL = ${JSON.stringify(apiBase)};\n`;
    fs.writeFileSync(path.join(staging, "runtime-config.js"), runtime);
    // Bilinçli izin listesi: testler, kaynak ağaçları, yerel önbellek ve
    // geliştirme raporları dağıtılmaz.
    for (const name of ["favicon.ico", "manifest.webmanifest"]) {
      fs.copyFileSync(sourceFile(source, `./${name}`), path.join(staging, name));
    }
    const assets = runtimeAssets(source, outputHtml, scripts.inputs, omittedWav);
    for (const relative of assets) {
      const output = path.join(staging, relative);
      fs.mkdirSync(path.dirname(output), { recursive: true });
      fs.copyFileSync(sourceFile(source, `./${relative}`), output);
    }
    const manifest = {
      schema_version: 1, project: "GRIDSHARD", platform: mobile ? "mobile" : "web",
      release,
      build_id: digest(outputHtml + runtime + JSON.stringify(immutable)).slice(0, 16),
      toolchain: { esbuild: esbuild.version, targets: TARGETS },
      inputs: { scripts: scripts.inputs, styles: styles.inputs },
      immutable,
      audio: {
        omitted_wav: [...omittedWav].map((file) => path.relative(source, file).split(path.sep).join("/")).sort(),
      },
      assets,
    };
    // Native WebView manifesti kullanmaz; mobil varlığa derleme girdilerini taşımayız.
    if (!mobile) fs.writeFileSync(path.join(staging, "client-build-manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
    // Önceki sürüme, bütün derleme/kopyalama başarıyla bitmeden dokunulmaz.
    assertOutputDirectory(root, destination);
    fs.rmSync(destination, { recursive: true, force: true });
    fs.renameSync(staging, destination);
    return { destination, manifest };
  } finally {
    assertOutputDirectory(root, staging);
    fs.rmSync(staging, { recursive: true, force: true });
  }
}

module.exports = { apiBaseForBuild, readBuildBlock, compressedAudioReplacements, runtimeAssets, buildClient };

if (require.main === module) {
  buildClient().then(({ destination, manifest }) => {
    const omitted = manifest.audio.omitted_wav.length;
    console.log(`Web paketi hazır: ${destination} (${manifest.build_id})`);
    if (omitted) console.log(`Ses türevi kullanılan ${omitted} WAV pakete alınmadı.`);
  }).catch((error) => {
    console.error(error.message);
    process.exitCode = 1;
  });
}
