(function (global) {
  "use strict";

  const GRIDSHARD_AUDIO_STATES = Object.freeze({
    MENU: "menu",
    POOL: "pool",
    MATCHMAKING: "matchmaking",
    BATTLE_INTRO: "battle_intro",
    BATTLE: "battle",
    BATTLE_PRESSURE: "battle_pressure",
    CRITICAL_CORE: "critical_core",
    VICTORY: "victory",
    DEFEAT: "defeat",
  });

  const GRIDSHARD_AUDIO_DIRECTION = Object.freeze({
    menu: { bpm:[92,100], intensity:0.25 },
    pool: { bpm:[96,100], intensity:0.35 },
    matchmaking: { bpm:[115,120], intensity:0.50 },
    battle_intro: { bpm:[120,126], intensity:0.65 },
    battle: { bpm:[126,132], intensity:0.75 },
    battle_pressure: { bpm:[126,132], intensity:0.88 },
    critical_core: { bpm:[126,132], intensity:1.00 },
    victory: { bpm:[118,122], stingSeconds:[9,11], intensity:1.00 },
    defeat: { stingSeconds:[5,7], intensity:0.72 },
  });

  const GRIDSHARD_AUDIO_MIX = Object.freeze({
    version:"shardglass-seamless-v22",
    crossfadeMs:1200,
    menuPoolCrossfadeMs:480,
    resultCrossfadeMs:320,
    // Menü çalma listesinde bir parçadan sıradakine geçiş.
    playlistCrossfadeMs:2400,
    musicBaseGain:0.72,
    sfxBaseGain:0.55,
    // Battle stems use a limited music bus; combat SFX use a separate
    // compressed bus with makeup compensation and bounded voice density.
    battleMusicGain:2.15,
    // v21: final listening trim, about 9% below the earlier 2.35 music bed.
    // Role-authored effects carry detail; cores own the larger sonic signature.
    // User sliders, compressor and bounded voice density stay unchanged.
    battleSfxGain:0.70,
    resultMusicGain:0.80,
    battlePriorityCueGain:1.4,
    sfxCompressor:Object.freeze({ threshold:-20, knee:12, ratio:4, attack:.004, release:.22 }),
    musicLimiter:Object.freeze({ threshold:-3, knee:0, ratio:20, attack:.003, release:.25 }),
    criticalLayerGain:0.28,
    criticalLayerMaxGain:0.52,
    musicPeakDbfs:-6,
    sfxPeakDbfs:-3,
  });

  // DynamicsCompressorNode çıkışına tarayıcı (Blink/WebKit/Gecko ortak
  // çekirdeği) otomatik bir "makeup" kazancı ekler: tam ölçekli girişteki
  // kazanç kaybının 0,6 kuvveti. Aynı statik eğri burada hesaplanır ki
  // savaşta sıkıştırıcı yalnız tepe seviyesini düşürsün, sesi yükseltmesin.
  function gridshardCompressorMakeupGain({threshold, knee, ratio}) {
    const dbToLinear = (db) => Math.pow(10, db / 20);
    const linearToDb = (value) => 20 * Math.log10(value);
    const linearThreshold = dbToLinear(threshold);
    const kneeCurve = (x, k) => (
      x < linearThreshold
        ? x
        : linearThreshold + (1 - Math.exp(-k * (x - linearThreshold))) / k
    );
    const slopeAt = (x, k) => {
      if (x < linearThreshold) return 1;
      const x2 = x * 1.001;
      return (
        linearToDb(kneeCurve(x2, k)) - linearToDb(kneeCurve(x, k))
      ) / (linearToDb(x2) - linearToDb(x));
    };
    const kneeStart = dbToLinear(threshold + knee);
    let minK = .1;
    let maxK = 10000;
    let k = 5;
    for (let index = 0; index < 15; index += 1) {
      if (slopeAt(kneeStart, k) < 1 / ratio) maxK = k;
      else minK = k;
      k = Math.sqrt(minK * maxK);
    }
    const kneeThresholdDb = threshold + knee;
    const kneeThreshold = dbToLinear(kneeThresholdDb);
    const kneeOutputDb = linearToDb(kneeCurve(kneeThreshold, k));
    const fullRangeGain = 1 < kneeThreshold
      ? kneeCurve(1, k)
      : dbToLinear(kneeOutputDb + (0 - kneeThresholdDb) / ratio);
    const makeup = Math.pow(1 / fullRangeGain, .6);
    return Number.isFinite(makeup) && makeup > 0 ? makeup : 1;
  }

  // Menü müziği çalma listesi. Tek parça varsa o parça kesintisiz döner.
  // Birden çok parça varsa her biri bir kez çalar ve bitmeden sıradakine
  // geçilir; savaştan menüye her dönüşte sıradaki parça başlar. Parçalar aynı
  // tempo ızgarasını (32 saniyede 52 vuruş) paylaşmalı ve süreleri 32
  // saniyenin katı olmalıdır: Menü ↔ Hazırlık geçişi fazı korur.
  // Parçaları tools/generate_menu_playlist_audio.py üretir (128 sn).
  const COPPER_DAWN_MENU_TRACK = "./assets/audio/menu_v2110_bakir_safak.wav";
  const GRIDSHARD_MENU_PLAYLIST = Object.freeze([
    "./assets/audio/menu_v8_01_durgun_devre.wav",
    "./assets/audio/menu_v8_02_akim_hatti.wav",
    "./assets/audio/menu_v8_03_cekirdek_odasi.wav",
    "./assets/audio/menu_v250_devrenin_ufku.wav",
  ]);
  const MENU_TRACK_TITLES = Object.freeze({
    [GRIDSHARD_MENU_PLAYLIST[0]]:"Durgun Devre",
    [GRIDSHARD_MENU_PLAYLIST[1]]:"Akım Hattı",
    [GRIDSHARD_MENU_PLAYLIST[2]]:"Çekirdek Odası",
    [GRIDSHARD_MENU_PLAYLIST[3]]:"Devrenin Ufku",
    "./assets/audio/menu_v270_derin_devre.wav":"Derin Devre",
    [COPPER_DAWN_MENU_TRACK]:"Bakır Şafak",
  });

  const GRIDSHARD_MUSIC_ASSETS = Object.freeze({
    menu:GRIDSHARD_MENU_PLAYLIST[0],
    pool:"./assets/audio/pool_ensemble_v6.wav",
    matchmaking:"./assets/audio/matchmaking_v9_akis.wav",
    // Savaş durumları katmanlı çalar; buradaki değer o durumu tanımlayan
    // imza stem'idir. Durumlar artık aynı dosyayı paylaşmaz.
    battle_intro:"./assets/audio/battle_v250_02_pulse.wav",
    battle:"./assets/audio/battle_v250_04_ostinato.wav",
    battle_pressure:"./assets/audio/battle_v250_06_dissonance.wav",
    critical_core:"./assets/audio/battle_v250_07_pressure.wav",
    victory:"./assets/audio/victory_v9_devre.wav",
    defeat:"./assets/audio/defeat_v9_devre.wav",
  });

  const GRIDSHARD_CRITICAL_LAYER =
    "./assets/audio/battle_v250_07_pressure.wav";

  const FIRST_SEASON_MENU_PLAYLIST = Object.freeze(GRIDSHARD_MENU_PLAYLIST.slice(0, 3));
  const FIRST_SEASON_LAYER_ASSETS = Object.freeze({
    sub:"./assets/audio/battle_v9_01_sub.wav",
    pulse:"./assets/audio/battle_v9_02_pulse.wav",
    percussion:"./assets/audio/battle_v9_03_percussion.wav",
    ostinato:"./assets/audio/battle_v9_04_ostinato.wav",
    shards:"./assets/audio/battle_v9_05_shards.wav",
    dissonance:"./assets/audio/battle_v9_06_dissonance.wav",
    pressure:"./assets/audio/battle_v9_07_pressure.wav",
  });
  const FIRST_SEASON_MUSIC_ASSETS = Object.freeze({
    ...GRIDSHARD_MUSIC_ASSETS,
    battle_intro:FIRST_SEASON_LAYER_ASSETS.pulse,
    battle:FIRST_SEASON_LAYER_ASSETS.ostinato,
    battle_pressure:FIRST_SEASON_LAYER_ASSETS.dissonance,
    critical_core:FIRST_SEASON_LAYER_ASSETS.pressure,
  });

  const GRIDSHARD_CONTINUOUS_LOOP_SECONDS = 32;
  const GRIDSHARD_BATTLE_MUSIC_ENABLED = true;

  // Her savaş durumu yalnız kendi stem kümesini duyurur; baskı değeri bu
  // küme içindeki kazançları değiştirir.
  const GRIDSHARD_BATTLE_STATE_LAYERS = Object.freeze({
    battle_intro:Object.freeze(["sub", "pulse", "percussion"]),
    battle:Object.freeze(["sub", "pulse", "percussion", "ostinato", "shards"]),
    battle_pressure:Object.freeze(["sub", "pulse", "percussion", "ostinato", "shards", "dissonance"]),
    critical_core:Object.freeze(["sub", "pulse", "percussion", "ostinato", "shards", "dissonance", "pressure"]),
  });

  // navigator.deviceMemory <= 2 GB cihazlarda çözülmüş PCM bütçesini
  // yarıya indirmek için yalnız omurga ve kritik stem'ler yüklenir.
  const GRIDSHARD_LOW_MEMORY_BATTLE_LAYERS = Object.freeze([
    "sub", "pulse", "percussion", "pressure",
  ]);

  // tools/encode_mobile_audio.py üretir: ./assets/audio/mobile/<ad>.<uzantı>
  const GRIDSHARD_AUDIO_ENCODING_PROBES = Object.freeze([
    {extension:"ogg", mime:'audio/ogg; codecs="vorbis"', accept:["probably"]},
    {extension:"m4a", mime:'audio/mp4; codecs="mp4a.40.2"', accept:["probably", "maybe"]},
  ]);

  let gridshardPreferredEncodingCache;

  function gridshardPreferredEncoding() {
    if (gridshardPreferredEncodingCache !== undefined) {
      return gridshardPreferredEncodingCache;
    }
    gridshardPreferredEncodingCache = null;
    const manifest = global.GRIDSHARD_AUDIO_ENCODINGS;
    if (!manifest?.formats || typeof global.Audio !== "function") {
      return gridshardPreferredEncodingCache;
    }
    let probe;
    try {
      probe = new global.Audio();
    } catch (_) {
      return gridshardPreferredEncodingCache;
    }
    if (typeof probe?.canPlayType !== "function") {
      return gridshardPreferredEncodingCache;
    }
    for (const candidate of GRIDSHARD_AUDIO_ENCODING_PROBES) {
      const available = manifest.formats[candidate.extension];
      if (!Array.isArray(available) || !available.length) continue;
      if (candidate.accept.includes(probe.canPlayType(candidate.mime))) {
        gridshardPreferredEncodingCache = {
          extension:candidate.extension,
          names:new Set(available),
        };
        break;
      }
    }
    return gridshardPreferredEncodingCache;
  }

  function gridshardResolveAudioAsset(asset) {
    const match = /^(.*\/assets\/audio\/)((?:[a-z0-9_-]+\/)*[a-z0-9_-]+)\.wav$/.exec(String(asset || ""));
    const encoding = match && gridshardPreferredEncoding();
    if (!encoding || !encoding.names.has(match[2])) return asset;
    return `${match[1]}mobile/${match[2]}.${encoding.extension}`;
  }

  function gridshardAudioCandidates(asset) {
    const resolved = gridshardResolveAudioAsset(asset);
    const result = [resolved];
    const match = /^(.*\/assets\/audio\/)((?:[a-z0-9_-]+\/)*[a-z0-9_-]+)\.wav$/.exec(String(asset || ""));
    if (match && resolved !== asset) {
      for (const extension of ["ogg", "m4a"]) {
        if (global.GRIDSHARD_AUDIO_ENCODINGS?.formats?.[extension]?.includes(match[2]))
          result.push(`${match[1]}mobile/${match[2]}.${extension}`);
      }
    }
    return [...new Set([...result, asset])];
  }

  function gridshardDecodeAudioAsset(context, asset) {
    const load = (src) => global.fetch(src)
      .then((response) => {
        if (!response.ok) {
          throw new Error(`Audio asset could not be loaded: ${src}`);
        }
        return response.arrayBuffer();
      })
      .then((bytes) => context.decodeAudioData(bytes));
    // Production omits source WAVs: try the other shipped codec first.
    return (async () => {
      let failure;
      for (const candidate of gridshardAudioCandidates(asset)) {
        try { return await load(candidate); } catch (error) { failure = error; }
      }
      throw failure;
    })();
  }

  function gridshardCachedAudioBuffer(context, cache, asset) {
    if (!cache.has(asset)) {
      const pending=gridshardDecodeAudioAsset(context,asset).catch(error=>{
        // Share concurrent loads, but never cache a transient failure forever.
        if (cache.get(asset)===pending) cache.delete(asset);
        throw error;
      });
      cache.set(asset,pending);
    }
    return cache.get(asset);
  }

  const GRIDSHARD_BATTLE_LAYERS = Object.freeze([
    // Menu-v8 instruments; 16 whole bars at 128 BPM (30 s, not the menu's
    // 32 s grid). Playback uses each decoded buffer's actual duration.
    // Seven voices / low-memory subset and all mix gains remain unchanged.
    {id:"sub", asset:"./assets/audio/battle_v250_01_sub.wav", baseGain:.41, pressureGain:.10},
    {id:"pulse", asset:"./assets/audio/battle_v250_02_pulse.wav", baseGain:.35, pressureGain:.14},
    {id:"percussion", asset:"./assets/audio/battle_v250_03_percussion.wav", baseGain:.31, pressureGain:.18},
    {id:"ostinato", asset:"./assets/audio/battle_v250_04_ostinato.wav", baseGain:.28, pressureGain:.20},
    {id:"shards", asset:"./assets/audio/battle_v250_05_shards.wav", baseGain:.18, pressureGain:.24},
    {id:"dissonance", asset:"./assets/audio/battle_v250_06_dissonance.wav", baseGain:.15, pressureGain:.27},
    {id:"pressure", asset:"./assets/audio/battle_v250_07_pressure.wav", baseGain:.07, pressureGain:.36},
  ]);
  const FIRST_SEASON_BATTLE_LAYERS = Object.freeze(GRIDSHARD_BATTLE_LAYERS.map(
    layer => ({ ...layer, asset:FIRST_SEASON_LAYER_ASSETS[layer.id] })
  ));

  // Savaşta iki tarafın her saldırısı ateş ve isabet efekti çalar; yığılan
  // efektler müziği bastırıyordu. Aynı efekt kısa aralıkla tekrar çalmaz ve
  // rutin efektler (ateş, isabet, akım) kısa bir pencerede sınırlanır.
  // Önemli olaylar sınıra takılmaz.
  const GRIDSHARD_SFX_VOICE_LIMIT = Object.freeze({
    retriggerMs:90,
    // v14: öncelikli olaylar sınırdan muaf ama aynı olay 240 ms'den sık
    // çalmaz; geç savaşta art arda gelen çekirdek isabetleri müziği örtmez.
    priorityRetriggerMs:240,
    // v14: rutin efektler 420 ms'lik pencerede en fazla 3 (önceden 320 ms).
    voiceWindowMs:420,
    maxRoutineVoices:3,
    // One quiet support pulse per window leaves at least two routine starts
    // available for real shots/hits. No extra voices or a second mixing bus.
    supportRetriggerMs:420,
    supportCues:Object.freeze([
      "module_buffer_shield", "module_cleanser", "module_speed_relay",
      "battery_charge", "amplifier_charge", "repair_beam", "cooling_air",
      "omega_link", "chrono_shift", "target_lock", "nano_pulse",
      ...["battery","amplifier","repair","cooler","capacitor","current_balancer",
        "targeting_computer","overclock_unit","nano_medic","chrono_relay",
        "precision_matrix","omega_amplifier","phoenix_repair"].map(id=>"module_"+id),
    ]),
    priorityCues:Object.freeze([
      "core_resonance_activate", "core_guardian_activate", "core_overdrive_activate", "core_disruptor_activate", "core_capacitor_activate", "core_phoenix_activate", "core_quantum_activate",
      "core_resonance_shot", "core_guardian_shot", "core_overdrive_shot", "core_disruptor_shot", "core_capacitor_shot", "core_phoenix_shot", "core_quantum_shot",
      "core_hit", "kill_confirm", "module_lost", "warning",
      "shield_activate", "phoenix_revive", "core_rebirth", "emp", "module_recovery_beacon",
      "lock_cannon_aim", "lock_cannon_release", "lock_cannon_cancel",
      "countershot_charge_1", "countershot_charge_2", "countershot_ready", "countershot_release",
      "impact_brace_latch", "impact_brace_transfer", "impact_brace_release",
      "signal_line_zone",
    ]),
  });

  const GRIDSHARD_SFX_CUES = Object.freeze({
    countershot_charge_1:{asset:"./assets/audio/candidates-v1/countershot_cannon-charge-1.wav",gain:.58,identity:"Karşı Atış Topu · ilk yük"},
    countershot_charge_2:{asset:"./assets/audio/candidates-v1/countershot_cannon-charge-2.wav",gain:.64,identity:"Karşı Atış Topu · ikinci yük"},
    countershot_ready:{asset:"./assets/audio/candidates-v1/countershot_cannon-ready.wav",gain:.78,identity:"Karşı Atış Topu · hazır mandalı"},
    countershot_release:{asset:"./assets/audio/candidates-v1/countershot_cannon-release.wav",gain:.88,identity:"Karşı Atış Topu · karşı atış"},
    impact_brace_latch:{asset:"./assets/audio/candidates-v1/impact_brace-latch.wav",gain:.76,identity:"Darbe Payandası · kelepçe kapanışı"},
    impact_brace_transfer:{asset:"./assets/audio/candidates-v1/impact_brace-transfer.wav",gain:.84,identity:"Darbe Payandası · yük darbesi"},
    impact_brace_release:{asset:"./assets/audio/candidates-v1/impact_brace-release.wav",gain:.64,identity:"Darbe Payandası · bağ kopuşu"},
    signal_line_zone:{asset:"./assets/audio/candidates-v1/signal_line-zone.wav",gain:.74,identity:"Sinyal Hattı · sonraki röle"},
    lock_cannon_normal:{asset:"./assets/audio/candidates-v1/lock_cannon-normal.wav",gain:.78,identity:"Kilit Topu · mekanik atış"},
    lock_cannon_aim:{asset:"./assets/audio/candidates-v1/lock_cannon-aim.wav",gain:.68,identity:"Kilit Topu · üç nişan tıkı"},
    lock_cannon_release:{asset:"./assets/audio/candidates-v1/lock_cannon-release.wav",gain:.84,identity:"Kilit Topu · tek ağır atış"},
    lock_cannon_cancel:{asset:"./assets/audio/candidates-v1/lock_cannon-cancel.wav",gain:.62,identity:"Kilit Topu · nişan iptali"},
    ...(global.GridshardModulePresentation?.recoil_cannon?{
      recoil_cannon_hit:{asset:"./assets/audio/candidates-v1/recoil_cannon-hit.wav",gain:.32,identity:'Geri Tepme Topu · metal isabeti'}
    }:{}),
    ...(global.GridshardModulePresentation?.ember_launcher?{
      ember_launcher_hit:{asset:"./assets/audio/candidates-v1/ember_launcher-hit.wav",gain:.28,identity:'Kor Fırlatıcı · kor isabeti'}
    }:{}),
    ...(global.GRIDSHARD_CANON_MODULES?.some(module => module.id === "impact_guard")?{
      impact_guard_ready:{asset:"./assets/audio/candidates-v1/impact_guard-ready.wav",gain:.34,identity:'Darbe Muhafızı · koruma hazır'},
      impact_guard_blocked:{asset:"./assets/audio/candidates-v1/impact_guard-block.wav",gain:.43,identity:'Darbe Muhafızı · koruma emişi'}
    }:{}),
    core_resonance_activate:{asset:"./assets/audio/core_resonance_activate.wav",gain:0.78,identity:"core v6 resonance activate"},
    core_resonance_shot:{asset:"./assets/audio/core_resonance_shot.wav",gain:0.58,identity:"core v6 resonance shot"},
    core_guardian_activate:{asset:"./assets/audio/core_guardian_activate.wav",gain:0.78,identity:"core v6 guardian activate"},
    core_guardian_shot:{asset:"./assets/audio/core_guardian_shot.wav",gain:0.58,identity:"core v6 guardian shot"},
    core_overdrive_activate:{asset:"./assets/audio/core_overdrive_activate.wav",gain:0.78,identity:"core v6 overdrive activate"},
    core_overdrive_shot:{asset:"./assets/audio/core_overdrive_shot.wav",gain:0.58,identity:"core v6 overdrive shot"},
    core_disruptor_activate:{asset:"./assets/audio/core_disruptor_activate.wav",gain:0.78,identity:"core v6 disruptor activate"},
    core_disruptor_shot:{asset:"./assets/audio/core_disruptor_shot.wav",gain:0.58,identity:"core v6 disruptor shot"},
    core_capacitor_activate:{asset:"./assets/audio/core_capacitor_activate.wav",gain:0.78,identity:"core v6 capacitor activate"},
    core_capacitor_shot:{asset:"./assets/audio/core_capacitor_shot.wav",gain:0.58,identity:"core v6 capacitor shot"},
    core_phoenix_activate:{asset:"./assets/audio/core_phoenix_activate.wav",gain:0.78,identity:"core v6 phoenix activate"},
    core_phoenix_shot:{asset:"./assets/audio/core_phoenix_shot.wav",gain:0.58,identity:"core v6 phoenix shot"},
    core_quantum_activate:{asset:"./assets/audio/core_quantum_activate.wav",gain:0.78,identity:"core v6 quantum activate"},
    core_quantum_shot:{asset:"./assets/audio/core_quantum_shot.wav",gain:0.58,identity:"core v6 quantum shot"},
    ...Object.fromEntries(Object.values(global.GridshardModulePresentation || {}).map(p=>[p.cue,{asset:p.asset,gain:p.gain,identity:p.id+" · "+p.shape}])),
    cooling_air:{
      asset:"./assets/audio/cooling_air.wav",
      gain:0.55,
      identity:"kısa, yumuşak soğuk hava üflemesi",
    },
    repair_beam:{
      asset:"./assets/audio/repair_beam.wav",
      gain:0.30,
      identity:"odaklanan yeşil onarım ışını",
    },
    energy_transfer:{
      asset:"./assets/audio/energy_transfer.wav",
      identity:"kısa dijital akım",
    },
    battery_charge:{
      asset:"./assets/audio/energy_transfer.wav",
      gain:0.055,
      identity:"arka planda kalan batarya üretim darbesi",
    },
    amplifier_charge:{
      asset:"./assets/audio/modules/amplifier.wav",
      // Sustained production/support sources must sit below a short laser shot.
      // The untrimmed UI/core-ready energy_transfer alias remains unchanged.
      gain:0.28,
      identity:"kısa akım bobini gerilimi",
    },
    laser_fire:{
      asset:"./assets/audio/laser_pulse_v2.wav",
      gain:0.65,
      identity:"kısa ve yumuşak enerji darbesi; uzun cızırtı ve metalik çınlama yok",
    },
    pulse_cannon_fire:{
      asset:"./assets/audio/pulse_cannon_fire.wav",
      gain:0.50,
      identity:"çift plazma basıncı → tok darbe",
    },
    railgun_fire:{
      asset:"./assets/audio/railgun_fire.wav",
      identity:"manyetik ray yükselişi → metalik kırbaç",
    },
    missile_fire:{
      asset:"./assets/audio/rocket_launch.wav",
      gain:0.50,
      identity:"basınçlı roket motoru ve kısa hava yarılması",
    },
    missile_explosion:{
      asset:"./assets/audio/missile_explosion.wav",
      gain:0.45,
      identity:"tok basınç patlaması ve kısa enkaz kuyruğu",
    },
    kinetic_hit:{
      asset:"./assets/audio/kinetic_hit.wav",
      gain:0.45,
      identity:"kısa tok gövde darbesi, tonal çınlama yok",
    },
    electrical_hit:{
      asset:"./assets/audio/electrical_hit.wav",
      identity:"kısa elektrik arkı ve yüzey çatırdaması",
    },
    shield_absorb:{
      asset:"./assets/audio/shield_absorb.wav",
      gain:0.40,
      identity:"plazma kalkanına emilen enerji, camsı zil sesi yok",
    },
    drone_fire:{
      asset:"./assets/audio/drone_fire.wav",
      identity:"üçlü mikro taret salvosu",
    },
    arc_cannon_fire:{
      asset:"./assets/audio/arc_cannon_fire.wav",
      identity:"iyon yükü → dallanan elektrik çatlağı",
    },
    shield_hit:{
      asset:"./assets/audio/shield_hit.wav",
      identity:"camsı / plazma savunma darbesi",
    },
    emp:{
      asset:"./assets/audio/emp.wav",
      // The authored power-down includes battle priority; keep EMP below shots.
      gain:0.25,
      identity:"yuvarlak güç kesilmesi ve kısa elektrik sönümü",
    },
    virus_glitch:{
      asset:"./assets/audio/virus_glitch.wav",
      identity:"dijital glitch",
    },
    core_hit:{
      asset:"./assets/audio/core_hit.wav",
      identity:"derin bass transient + elektrik çatlağı",
    },
    module_hit:{
      asset:"./assets/audio/kinetic_hit.wav",
      identity:"yedek tok gövde darbesi; akım aktarım sesi değil",
    },
    // Beta.72 — imza ipuçları. Yeni ses dosyası yoktur; her ad mevcut bir
    // varlığa bağlanır, böylece mobil ogg/m4a seçimi aynen çalışır.
    plasma_mortar_fire:{
      asset:"./assets/audio/missile_fire.wav",
      identity:"ağır plazma havan fırlatması",
    },
    quantum_repeater_fire:{
      asset:"./assets/audio/laser_fire.wav",
      identity:"kısa kuantum atımı",
    },
    ion_spear_fire:{
      asset:"./assets/audio/railgun_fire.wav",
      identity:"delici iyon mızrağı",
    },
    swarm_fabricator_fire:{
      asset:"./assets/audio/drone_fire.wav",
      identity:"sürü dronu salvosu",
    },
    quantum_cannon_fire:{
      asset:"./assets/audio/pulse_cannon_fire.wav",
      identity:"kuantum top boşalması",
    },
    quantum_charge:{
      asset:"./assets/audio/pulse_cannon_fire.wav",
      identity:"birikmiş kuantum yükünün çöküşü",
    },
    repeat_echo:{
      asset:"./assets/audio/laser_fire.wav",
      identity:"aynı hedefe kuantum yankısı",
    },
    swarm_release:{
      asset:"./assets/audio/drone_fire.wav",
      identity:"depolanan dronların toplu salınımı",
    },
    phoenix_revive:{
      asset:"./assets/audio/tier_up.wav",
      identity:"yükselen diriliş tonu",
    },
    prism_shield:{
      asset:"./assets/audio/shield_hit.wav",
      identity:"prizmanın hasarı enerjiye çevirmesi",
    },
    phase_evade:{
      asset:"./assets/audio/shield_hit.wav",
      identity:"faz penceresinde boşa çıkan vuruş",
    },
    singularity_field:{
      asset:"./assets/audio/emp.wav",
      identity:"tekillik alanının ikinci sisteme sıçraması",
    },
    sabotage_echo:{
      asset:"./assets/audio/virus_glitch.wav",
      identity:"kesinti yankısı",
    },
    omega_link:{
      asset:"./assets/audio/port_connect.wav",
      gain:0.12,
      identity:"omega rezonans bağlantısı",
    },
    chrono_shift:{
      asset:"./assets/audio/port_connect.wav",
      gain:0.12,
      identity:"kronos penceresinin açılması",
    },
    target_lock:{
      asset:"./assets/audio/port_connect.wav",
      gain:0.12,
      identity:"hedefe kilitlenme",
    },
    nano_pulse:{
      asset:"./assets/audio/energy_transfer.wav",
      gain:0.055,
      identity:"nano onarım darbesi",
    },
    kill_confirm:{
      asset:"./assets/audio/core_hit.wav",
      identity:"rakip modülün yok edilmesi",
    },
    module_lost:{
      asset:"./assets/audio/energy_transfer.wav",
      gain:0.18,
      identity:"kendi modülünün düşmesi",
    },
    shield_activate:{
      asset:"./assets/audio/shield_hit.wav",
      identity:"çekirdek gücünün devreye girmesi",
    },
    warning:{
      asset:"./assets/audio/emp.wav",
      identity:"devre gerilimi uyarısı",
    },
    core_rebirth:{
      asset:"./assets/audio/tier_up.wav",
      identity:"Anka Çekirdeğinin küllerden doğuşu",
    },
    overdrive_chain:{
      asset:"./assets/audio/arc_cannon_fire.wav",
      identity:"Aşırı Yük zincirinin uzaması",
    },
  });

  class GridshardSeamlessLoopTrack {
    constructor(context, asset, bufferCache, output = context.destination) {
      this.context = context;
      this.src = asset;
      this._bufferCache = bufferCache;
      this._buffer = null;
      this._source = null;
      this._offset = 0;
      this._startedAt = 0;
      this._volume = 0;
      this._playbackRate = 1;
      this._playToken = 0;
      this.loop = true;
      this.paused = true;
      this.preload = "auto";
      this._gain = context.createGain();
      this._gain.gain.value = 0;
      this._output = output || context.destination;
      this._gainConnected = false;
    }

    get volume() {
      return this._volume;
    }

    set volume(value) {
      this._volume = Math.max(0, Math.min(1, Number(value || 0)));
      this._gain.gain.value = this._volume;
    }

    get playbackRate() {
      return this._playbackRate;
    }

    set playbackRate(value) {
      this._playbackRate = Math.max(.25, Math.min(4, Number(value || 1)));
      if (this._source) {
        this._source.playbackRate.value = this._playbackRate;
      }
    }

    get duration() {
      return this._buffer ? this._buffer.duration : NaN;
    }

    get currentTime() {
      if (!this.paused && this._buffer) {
        const elapsed = Math.max(0, this.context.currentTime - this._startedAt);
        return (
          this._offset
          + elapsed * this._playbackRate
        ) % this._buffer.duration;
      }
      return this._offset;
    }

    set currentTime(value) {
      const next = Math.max(0, Number(value || 0));
      this._offset = this._buffer?.duration
        ? next % this._buffer.duration
        : next;
      if (!this.paused && this._buffer) {
        this._startSource();
      }
    }

    _loadBuffer() {
      return gridshardCachedAudioBuffer(this.context,this._bufferCache,this.src);
    }

    _stopSource() {
      const source = this._source;
      this._source = null;
      try { source?.stop(); } catch (_) {}
      try { source?.disconnect(); } catch (_) {}
      if (this._gainConnected) {
        try { this._gain.disconnect(); } catch (_) {}
        this._gainConnected = false;
      }
    }

    _startSource(when = 0) {
      if (!this._buffer || this.paused) return;
      this._stopSource();
      const source = this.context.createBufferSource();
      source.buffer = this._buffer;
      source.loop = this.loop;
      source.loopStart = 0;
      source.loopEnd = this._buffer.duration;
      source.playbackRate.value = this._playbackRate;
      this._source = source;
      try {
        this._gain.connect(this._output);
        this._gainConnected = true;
        source.connect(this._gain);
        this._startedAt = Math.max(when, this.context.currentTime);
        source.start(when, this._offset % this._buffer.duration);
      } catch (error) {
        this._stopSource();
        throw error;
      }
    }

    // Katman grubunun bütün stem'leri aynı bağlam zamanında başlar; bağlam
    // askıdaysa saat ilerlemediği için devam ettiğinde de birlikte başlarlar.
    startAt(buffer, when, offset = 0) {
      this.paused = false;
      this._playToken += 1;
      this._buffer = buffer;
      this._offset = offset % buffer.duration;
      this._startSource(when);
    }

    async play() {
      this.paused = false;
      const token = ++this._playToken;
      if (this.context.state === "suspended") {
        await this.context.resume();
      }
      const buffer = await this._loadBuffer();
      if (this.paused || token !== this._playToken) return;
      this._buffer = buffer;
      this._offset %= buffer.duration;
      this._startSource();
    }

    pause() {
      if (!this.paused && this._buffer) {
        this._offset = this.currentTime;
      }
      this.paused = true;
      this._playToken += 1;
      this._stopSource();
    }
  }

  class GridshardAudioDirector {
    constructor({menuPlaylist, followupSeasonMusic = true, onMenuTrackChange}={}) {
      // Menü çalma listesi: sıradaki parça, bitiş denetimi ve (arka plandan ya
      // da Hazırlık ekranından dönüşte) kalınan yer.
      this._followupSeasonMusic = followupSeasonMusic;
      this._menuPlaylist = [...(menuPlaylist ?? this._seasonMenuPlaylist())];
      this._menuPlaylistIndex = -1;
      this._menuAdvanceTimer = null;
      this._menuResume = null;
      this._lastAnnouncedMenuAsset = null;
      this._onMenuTrackChange = onMenuTrackChange;
      this._htmlVolumeControl = undefined;
      this.state = GRIDSHARD_AUDIO_STATES.MENU;
      this.enabled = true;
      this.sfxEnabled = true;
      this.musicMuted = false;
      this.soundMuted = false;
      this.masterVolume = 1.0;
      this.musicVolume = 0.05;
      this.battleMusicVolume = 0.50;
      this.sfxVolume = 1.0;
      this.currentTrack = null;
      this.criticalLayerTrack = null;
      this.battleLayerTracks = [];
      this._battleLayerStart = null;
      this._battleLayerState = null;
      this.battlePressure = .32;
      this._fadeTimers = new Set();
      this._fadeTimerByAudio = new Map();
      this._musicContext = null;
      this._musicBufferCache = new Map();
      this._sfxGainNode = null;
      this._sfxTrimNode = null;
      this._sfxMakeupGain = 1;
      this._resultGainNode = null;
      this._musicOutputNode = null;
      this._battleMusicBusNode = null;
      this._activeBufferSources = new Set();
      this._resultBufferSource = null;
      this._resultBufferOutcome = null;
      this._resultPlaybackPromise = null;
      this._pendingResultOutcome = null;
      this._resultPlaybackGeneration = 0;
      this._resultSuppressed = false;
      this._pendingPlayback = new Map();
      this._activeSfx = new Set();
      this._sfxPlaybackGeneration = 0;
      this._sfxLastTriggeredAt = new Map();
      this._routineSfxStarts = [];
      this._lastSupportSfxAt = -Infinity;
      this._resultTrack = null;
      this._lastPlaybackError = null;
      this._unlockTarget = null;
      this._unlockHandler = null;
      this._gestureObserved = false;
      this._appActive = true;
      this._lifecycleDocument = null;
      this._lifecycleWindow = null;
      this._lifecycleHandlers = null;
    }

    _seasonMenuPlaylist() {
      const expedition = this._expeditionMenuMusic && global.GridshardExpeditionAudio?.menu;
      const base = this._followupSeasonMusic || expedition ? GRIDSHARD_MENU_PLAYLIST : FIRST_SEASON_MENU_PLAYLIST;
      return [...base, ...(expedition ? [expedition] : []), ...(this._copperDawnMusic ? [COPPER_DAWN_MENU_TRACK] : [])];
    }

    get _musicAssets() {
      return this._followupSeasonMusic ? GRIDSHARD_MUSIC_ASSETS : FIRST_SEASON_MUSIC_ASSETS;
    }

    get _criticalLayerAsset() {
      return this._followupSeasonMusic ? GRIDSHARD_CRITICAL_LAYER : FIRST_SEASON_LAYER_ASSETS.pressure;
    }

    setFollowupSeasonMusic(enabled) {
      const next = enabled === true;
      if (next === this._followupSeasonMusic) return;
      this._stopAllMusic();
      this._followupSeasonMusic = next;
      this._menuPlaylist = [...this._seasonMenuPlaylist()];
      this._menuPlaylistIndex = -1;
      this._menuResume = null;
      this._transitionToStateAsset(this.state);
    }

    setExpeditionMenuMusic(enabled) {
      const next = enabled === true;
      if (next === Boolean(this._expeditionMenuMusic)) return;
      this._expeditionMenuMusic = next;
      this._refreshMenuPlaylist();
    }

    _refreshMenuPlaylist() {
      const selected = this._menuPlaylist[this._menuPlaylistIndex];
      this._menuPlaylist = this._seasonMenuPlaylist();
      this._menuPlaylistIndex = this._menuPlaylist.indexOf(selected);
    }

    setCopperDawnMusic(enabled) {
      const next = enabled === true;
      if (next === Boolean(this._copperDawnMusic)) return;
      this._copperDawnMusic = next;
      this._refreshMenuPlaylist();
      if (!next && this.currentTrack?._gridshardAsset === COPPER_DAWN_MENU_TRACK) {
        this._transitionToStateAsset(this.state);
      }
      if (!next) this._musicBufferCache.delete(COPPER_DAWN_MENU_TRACK);
    }

    setExpeditionBattle(sessionId) {
      if (sessionId === (this._expeditionBattleId || null)) return;
      this._expeditionBattleId = sessionId;
      if (sessionId && sessionId !== this._lastExpeditionBattleId) {
        this._expeditionScore = ((this._expeditionScore ?? -1) + 1) % 2;
        this._lastExpeditionBattleId = sessionId;
      }
      if (this.battleLayerTracks.length) {
        this._stopBattleLayers({fade:false});
        if (sessionId && this._isLayeredBattleState(this.state)) this._transitionToBattleLayers(this.state);
      }
    }

    setAppActive(active) {
      const next = Boolean(active);
      if (this._appActive === next) return {active:next, changed:false};
      this._appActive = next;
      if (!next) {
        // Android WebView may keep HTMLAudioElement and AudioContext alive after
        // the Activity is backgrounded. Stop both paths, including fading tracks.
        this._rememberMenuPosition();
        this._stopAllMusic();
        for (const track of [...this._fadeTimerByAudio.keys()]) this._stopAudio(track);
        this._stopActiveSfx();
        const context = this._musicContext;
        if (context && context.state === "running") {
          Promise.resolve(context.suspend()).then(() => {
            if (this._appActive) this._resumeAudioContext();
          }).catch(() => {});
        }
      } else if (this.enabled && !this.musicMuted && this._musicVolumeForState() > 0) {
        if ([GRIDSHARD_AUDIO_STATES.VICTORY, GRIDSHARD_AUDIO_STATES.DEFEAT].includes(this.state)) {
          this.playResultSting(this.state, {restart:true});
        } else {
          this._transitionToStateAsset(this.state);
        }
      }
      return {active:next, changed:true};
    }

    bindAppLifecycle(targetDocument=global.document, targetWindow=global, nativeApp=null) {
      if (!targetDocument?.addEventListener || !targetWindow?.addEventListener) return false;
      this.unbindAppLifecycle();
      const binding = {nativeActive:true, revision:0, nativeListener:null};
      const visible = () => this.setAppActive(!targetDocument.hidden && binding.nativeActive);
      const hidden = () => this.setAppActive(false);
      const native = Boolean(targetWindow.Capacitor?.isNativePlatform?.());
      targetDocument.addEventListener("visibilitychange", visible);
      targetWindow.addEventListener("pagehide", hidden);
      targetWindow.addEventListener("pageshow", visible);
      // Some Android WebViews blur before visibilityState changes on Home/Recents.
      if (native) {
        targetWindow.addEventListener("blur", hidden);
        targetWindow.addEventListener("focus", visible);
      }
      this._lifecycleDocument = targetDocument;
      this._lifecycleWindow = targetWindow;
      Object.assign(binding, {visible, hidden, native});
      this._lifecycleHandlers = binding;
      visible();
      if (native && typeof nativeApp?.addListener === "function") {
        const current = () => this._lifecycleHandlers === binding;
        const remove = listener => {
          try { Promise.resolve(listener?.remove?.()).catch(() => {}); } catch (_) {}
        };
        const changed = state => {
          if (!current() || typeof state?.isActive !== "boolean") return;
          binding.nativeActive = state.isActive;
          binding.revision += 1;
          visible();
        };
        // Android may leave document.hidden false after Home. The native App
        // signal also prevents a late DOM focus from restarting background audio.
        try {
          Promise.resolve(nativeApp.addListener("appStateChange", changed)).then(listener => {
            if (!current()) { remove(listener); return; }
            binding.nativeListener = listener;
            if (typeof nativeApp.getState !== "function" || binding.revision !== 0) return;
            const revision = binding.revision;
            // A newer native event wins over an older async initial snapshot.
            return Promise.resolve().then(() => nativeApp.getState()).then(state => {
              if (current() && binding.revision === revision) changed(state);
            });
          }).catch(() => {}); // DOM lifecycle remains the fallback if unavailable.
        } catch (_) {}
      }
      return true;
    }

    unbindAppLifecycle() {
      const doc = this._lifecycleDocument;
      const win = this._lifecycleWindow;
      const handlers = this._lifecycleHandlers;
      if (!doc || !win || !handlers) return false;
      doc.removeEventListener("visibilitychange", handlers.visible);
      win.removeEventListener("pagehide", handlers.hidden);
      win.removeEventListener("pageshow", handlers.visible);
      if (handlers.native) {
        win.removeEventListener("blur", handlers.hidden);
        win.removeEventListener("focus", handlers.visible);
      }
      this._lifecycleDocument = null;
      this._lifecycleWindow = null;
      this._lifecycleHandlers = null;
      try { Promise.resolve(handlers.nativeListener?.remove?.()).catch(() => {}); } catch (_) {}
      return true;
    }

    _ensureAudioContext() {
      if (this._musicContext) return this._musicContext;
      const AudioContextClass =
        global.AudioContext
        || global.webkitAudioContext;
      if (typeof AudioContextClass !== "function") return null;
      try {
        this._musicContext = new AudioContextClass();
        this._sfxGainNode = this._musicContext.createGain();
        this._sfxTrimNode = this._musicContext.createGain();
        this._resultGainNode = this._musicContext.createGain();
        this._sfxTrimNode.connect(this._musicContext.destination);
        this._sfxGainNode.connect(
          this._createSfxCompressor(this._musicContext, this._sfxTrimNode)
        );
        this._resultGainNode.connect(this._musicContext.destination);
        this._musicOutputNode = this._createMusicLimiter(this._musicContext);
        // Savaş katmanları kendi kanalında toplanır; kanal kazancı 1'i
        // aşabilir, tepe seviyesi müzik sınırlayıcısında tutulur.
        this._battleMusicBusNode = this._musicContext.createGain();
        this._battleMusicBusNode.connect(this._musicOutputNode);
        this._syncWebAudioVolumes();
        this._musicContext.addEventListener?.(
          "statechange",
          ()=>this._publishPlaybackState()
        );
        this._publishPlaybackState();
      } catch (error) {
        this._musicContext = null;
        this._sfxGainNode = null;
        this._sfxTrimNode = null;
        this._sfxMakeupGain = 1;
        this._resultGainNode = null;
        this._musicOutputNode = null;
        this._battleMusicBusNode = null;
        this._lastPlaybackError = {
          name:String(error?.name || "AudioContextError"),
          message:String(error?.message || error || "Audio context could not be created."),
          src:"AudioContext",
          at:Date.now(),
        };
      }
      return this._musicContext;
    }

    // Katmanlı savaş müziğinin toplam tepesini -3 dBFS altında tutar; tarayıcı
    // desteklemiyorsa müzik doğrudan çıkışa bağlanır.
    _createMusicLimiter(context) {
      if (typeof context.createDynamicsCompressor !== "function") {
        return context.destination;
      }
      try {
        const limiter = context.createDynamicsCompressor();
        const settings = GRIDSHARD_AUDIO_MIX.musicLimiter;
        limiter.threshold.value = settings.threshold;
        limiter.knee.value = settings.knee;
        limiter.ratio.value = settings.ratio;
        limiter.attack.value = settings.attack;
        limiter.release.value = settings.release;
        limiter.connect(context.destination);
        return limiter;
      } catch (_) {
        return context.destination;
      }
    }

    // Üst üste binen efektlerin tepe seviyesini yumuşatır; tarayıcı
    // desteklemiyorsa efekt kanalı doğrudan ayar düğümüne bağlanır.
    _createSfxCompressor(context, output = context.destination) {
      this._sfxMakeupGain = 1;
      if (typeof context.createDynamicsCompressor !== "function") {
        return output;
      }
      try {
        const compressor = context.createDynamicsCompressor();
        const settings = GRIDSHARD_AUDIO_MIX.sfxCompressor;
        compressor.threshold.value = settings.threshold;
        compressor.knee.value = settings.knee;
        compressor.ratio.value = settings.ratio;
        compressor.attack.value = settings.attack;
        compressor.release.value = settings.release;
        compressor.connect(output);
        this._sfxMakeupGain = gridshardCompressorMakeupGain(settings);
        return compressor;
      } catch (_) {
        return output;
      }
    }

    // Savaşta önemli olaylar (çekirdek isabeti, yok etme, uyarı…) kısılmış
    // rutin efektlerin ve müziğin üstünde duyulur.
    _cueGain(name) {
      const trim = Math.max(0, Math.min(1, Number(GRIDSHARD_SFX_CUES[name]?.gain ?? 1)));
      return trim * (GRIDSHARD_BATTLE_STATE_LAYERS[this.state]
        && GRIDSHARD_SFX_VOICE_LIMIT.priorityCues.includes(name)
        ? GRIDSHARD_AUDIO_MIX.battlePriorityCueGain
        : 1);
    }

    // Efekt çalınacaksa true döner ve zamanını kaydeder.
    _admitSfxVoice(name) {
      const now = Date.now();
      const rules = GRIDSHARD_SFX_VOICE_LIMIT;
      const lastAt = this._sfxLastTriggeredAt.get(name) ?? -Infinity;
      const priority = rules.priorityCues.includes(name);
      const support = Boolean(GRIDSHARD_BATTLE_STATE_LAYERS[this.state]) && rules.supportCues.includes(name);
      if (support && now - this._lastSupportSfxAt < rules.supportRetriggerMs) return false;
      const retriggerMs = priority ? rules.priorityRetriggerMs : rules.retriggerMs;
      if (now - lastAt < retriggerMs) return false;
      if (!priority) {
        this._routineSfxStarts = this._routineSfxStarts.filter(
          (startedAt) => now - startedAt < rules.voiceWindowMs
        );
        if (this._routineSfxStarts.length >= rules.maxRoutineVoices) return false;
        this._routineSfxStarts.push(now);
      }
      this._sfxLastTriggeredAt.set(name, now);
      if (support) this._lastSupportSfxAt = now;
      return true;
    }

    _publishPlaybackState() {
      const body=global.document?.body;
      if (!body?.dataset) return;
      // Savaşta saniyede onlarca ses başlar ve biter; değişmeyen değer gövde
      // özniteliğine yeniden yazılmaz.
      const publish = (key, value) => {
        if (body.dataset[key] !== value) body.dataset[key] = value;
      };
      publish("audioContextState", this._musicContext?.state || "unavailable");
      publish("audioResult", this._resultBufferOutcome || "none");
      publish("audioActiveSources", String(this._activeBufferSources.size));
    }

    _createMusicTrack(asset, {seamless=false}={}) {
      const context = this._ensureAudioContext();
      if (
        seamless
        && context
        && typeof global.fetch === "function"
      ) {
        return new GridshardSeamlessLoopTrack(
          context,
          asset,
          this._musicBufferCache,
          this._musicOutputNode
        );
      }
      return this._createHtmlAudio(asset);
    }

    _menuPlaylistEnabled() {
      return this._menuPlaylist.length > 1;
    }

    // Uzun çalma listesi parçaları belleğe açılmadan akıtılır (HTML ses
    // öğesi). HTML ses seviyesi ayarlanamayan ortamda (iOS) geçişler ve müzik
    // ayarı çalışmayacağı için Web Audio yolu kullanılır.
    _htmlVolumeControllable() {
      if (this._htmlVolumeControl === undefined) {
        this._htmlVolumeControl = false;
        try {
          const probe = new global.Audio();
          probe.volume = .5;
          this._htmlVolumeControl = probe.volume === .5;
        } catch (_) {
          // Ses öğesi yoksa çağıran zaten çalmaz.
        }
      }
      return this._htmlVolumeControl;
    }

    _createMenuPlaylistTrack(asset) {
      return this._htmlVolumeControllable()
        ? this._createHtmlAudio(asset)
        : this._createMusicTrack(asset, {seamless:true});
    }

    // Menüye girişte çalınacak parça ve başlangıç konumu. Kalınan yer
    // hatırlanıyorsa aynı parça oradan sürer; yoksa sıradaki parça başlar.
    _selectMenuTrack({advance=false}={}) {
      const resume = this._menuResume;
      this._menuResume = null;
      const count = this._menuPlaylist.length;
      if (!advance && resume && this._menuPlaylist.includes(resume.asset)) {
        let index = this._menuPlaylist.indexOf(resume.asset);
        // Hazırlık ekranı aynı ızgarada çalmayı sürdürdü; geçen süre eklenir.
        const elapsed = resume.running ? (Date.now() - resume.at) / 1000 : 0;
        let position = Math.max(0, resume.position + elapsed);
        // Parça o arada bittiyse liste de ilerlemiş sayılır.
        if (resume.duration > 0 && position >= resume.duration) {
          index = (index + Math.floor(position / resume.duration)) % count;
          position %= resume.duration;
        }
        this._menuPlaylistIndex = index;
        return {asset:this._menuPlaylist[index], position};
      }
      this._menuPlaylistIndex = this._menuPlaylistIndex < 0
        ? Math.floor(Math.random() * count) % count
        : (this._menuPlaylistIndex + 1) % count;
      return {asset:this._menuPlaylist[this._menuPlaylistIndex], position:0};
    }

    _rememberMenuPosition({running=false}={}) {
      const track = this.currentTrack;
      if (
        !this._menuPlaylistEnabled()
        || track?._gridshardState !== GRIDSHARD_AUDIO_STATES.MENU
      ) {
        return;
      }
      this._menuResume = {
        asset:track._gridshardAsset,
        position:Math.max(0, Number(track.currentTime) || 0),
        // Yüklenmemiş parçada NaN: taşma denetimi atlanır.
        duration:Number(track.duration),
        at:Date.now(),
        running,
      };
    }

    // Web Audio yolunda çözülmüş parçalar büyüktür; çalmayanlar bırakılır.
    _releaseMenuBuffers(keep=null) {
      for (const asset of this._menuPlaylist) {
        if (asset !== keep) this._musicBufferCache.delete(asset);
      }
    }

    _clearMenuAdvance() {
      if (this._menuAdvanceTimer === null) return;
      if (typeof global.clearInterval === "function") {
        global.clearInterval(this._menuAdvanceTimer);
      }
      this._menuAdvanceTimer = null;
    }

    _armMenuAdvance() {
      this._clearMenuAdvance();
      if (typeof global.setInterval !== "function") return;
      const timer = global.setInterval(() => this._checkMenuAdvance(), 500);
      // Node testlerinde süreç bu zamanlayıcı yüzünden açık kalmasın.
      timer?.unref?.();
      this._menuAdvanceTimer = timer;
    }

    // Çalan menü parçası sonuna yaklaştıysa sıradakine geçer.
    _checkMenuAdvance() {
      const track = this.currentTrack;
      if (
        this.state !== GRIDSHARD_AUDIO_STATES.MENU
        || track?._gridshardState !== GRIDSHARD_AUDIO_STATES.MENU
        || !this._menuPlaylistEnabled()
      ) {
        this._clearMenuAdvance();
        return false;
      }
      const lead = GRIDSHARD_AUDIO_MIX.playlistCrossfadeMs / 1000;
      const duration = Number(track.duration);
      // Süre henüz bilinmiyorsa (parça yükleniyor) beklenir.
      if (!Number.isFinite(duration) || duration <= lead * 2) return false;
      if (Number(track.currentTime) < duration - lead) return false;
      this._transitionToStateAsset(
        GRIDSHARD_AUDIO_STATES.MENU,
        {playlistAdvance:true}
      );
      return true;
    }

    _createHtmlAudio(asset) {
      const resolved = gridshardResolveAudioAsset(asset);
      const audio = new global.Audio(resolved);
      audio._gridshardAsset = asset;
      if (resolved !== asset && typeof audio.addEventListener === "function") {
        // Mobil türev yüklenemezse aynı öğe kanonik WAV ile yeniden denenir.
        audio.addEventListener("error", () => {
          audio.src = asset;
          if (typeof audio.load === "function") {
            try { audio.load(); } catch (_) {}
          }
          if (audio._gridshardPlayRequested) this._safePlay(audio);
        }, {once:true});
      }
      return audio;
    }

    _canPlayAudio() {
      return (
        typeof global.Audio
        === "function"
      );
    }

    _syncWebAudioVolumes() {
      const context=this._musicContext;
      if (!context) return;
      const now=context.currentTime;
      const setGain=(node,value)=>{
        if (!node?.gain) return;
        const normalized=Math.max(0,Math.min(1,Number(value || 0)));
        if (typeof node.gain.setValueAtTime === "function") {
          node.gain.setValueAtTime(normalized,now);
        } else {
          node.gain.value=normalized;
        }
      };
      setGain(
        this._sfxGainNode,
        this.soundMuted || !this.sfxEnabled
          ? 0
          : this._sfxTargetVolume()
      );
      setGain(
        this._resultGainNode,
        this.musicMuted
          ? 0
          : this._resultMusicTargetVolume()
      );
      // Bu iki kazanç 1'i aşabildiği için 0–1 kırpmasından geçmez.
      const setRawGain=(node,value)=>{
        if (!node?.gain) return;
        const safe=Math.max(0,Number(value) || 0);
        if (typeof node.gain.setValueAtTime === "function") {
          node.gain.setValueAtTime(safe,now);
        } else {
          node.gain.value=safe;
        }
      };
      setRawGain(
        this._sfxTrimNode,
        this._usesCombatSfxMix()
          ? 1 / this._sfxMakeupGain
          : 1
      );
      setRawGain(
        this._battleMusicBusNode,
        GRIDSHARD_AUDIO_MIX.battleMusicGain
      );
    }

    _loadAudioBuffer(asset) {
      const context=this._ensureAudioContext();
      if (!context || typeof global.fetch !== "function") {
        return Promise.reject(new Error("Web Audio is unavailable."));
      }
      return gridshardCachedAudioBuffer(context,this._musicBufferCache,asset);
    }

    async _resumeAudioContext() {
      if (!this._appActive) return false;
      const context=this._ensureAudioContext();
      if (!context) return false;
      if (
        context.state !== "running"
        && context.state !== "closed"
      ) {
        try {
          await context.resume();
        } catch (error) {
          this._lastPlaybackError = {
            name:String(error?.name || "AudioContextError"),
            message:String(error?.message || error || "Audio context could not resume."),
            src:"AudioContext",
            at:Date.now(),
          };
          return false;
        }
      }
      if (!this._appActive) {
        if (context.state === "running") await context.suspend().catch(() => {});
        return false;
      }
      this._publishPlaybackState();
      return context.state === "running";
    }

    async _playAudioBuffer(asset,{channel="sfx",outcome=null,gain=1,resultGeneration=null,sfxGeneration=this._sfxPlaybackGeneration,pan=0}={}) {
      if (!this._appActive) return false;
      const context=this._ensureAudioContext();
      const destination=channel === "result"
        ? this._resultGainNode
        : this._sfxGainNode;
      if (!context || !destination) return false;
      let source=null, voiceGain=null, panner=null, released=false;
      const release=()=>{
        if (!source || released) return;
        released=true;
        source.onended=null;
        this._activeBufferSources.delete(source);
        for (const node of [source,voiceGain,panner]) {
          try { node?.disconnect(); } catch (_) {}
        }
        if (this._resultBufferSource===source) {
          this._resultBufferSource=null;
          this._resultPlaybackPromise=null;
        }
        this._publishPlaybackState();
      };
      try {
        const buffer=await this._loadAudioBuffer(asset);
        if (!this._appActive) return false;
        if (channel === "sfx" && sfxGeneration !== this._sfxPlaybackGeneration) return false;
        if (channel === "result" && (this._resultSuppressed || this._resultBufferOutcome !== outcome || this._resultPlaybackGeneration !== resultGeneration)) {
          return false;
        }
        if (!await this._resumeAudioContext() || !this._appActive) return false;
        if (channel === "sfx" && sfxGeneration !== this._sfxPlaybackGeneration) return false;
        // A stop/new battle can occur while decode or context resume awaits.
        if (channel === "result" && (this._resultSuppressed || this._resultBufferOutcome !== outcome || this._resultPlaybackGeneration !== resultGeneration)) return false;
        source=context.createBufferSource();
        source.buffer=buffer;
        source.loop=false;
        // Battle SFX: small natural pitch spread so repeated shots never sound copied.
        if (channel === "sfx" && source.playbackRate && typeof source.playbackRate.value === "number") {
          source.playbackRate.value=1+(Math.random()-.5)*.06;
        }
        // Optional left/right placement from the device's screen position.
        let output=destination;
        const panValue=Math.max(-1,Math.min(1,Number(pan) || 0));
        if (channel === "sfx" && panValue !== 0 && typeof context.createStereoPanner === "function") {
          panner=context.createStereoPanner();
          panner.pan.value=panValue;
          panner.connect(destination);
          output=panner;
        }
        if ((gain !== 1 || channel === "result") && typeof context.createGain === "function") {
          voiceGain=context.createGain();
          const target=Math.max(0,Number(gain) || 0);
          if (channel === "result" && typeof voiceGain.gain.linearRampToValueAtTime === "function") {
            voiceGain.gain.setValueAtTime(0,context.currentTime);
            voiceGain.gain.linearRampToValueAtTime(target,context.currentTime + GRIDSHARD_AUDIO_MIX.resultCrossfadeMs / 1000);
          } else {
            voiceGain.gain.value=target;
          }
          source.connect(voiceGain);
          voiceGain.connect(output);
        } else {
          source.connect(output);
        }
        this._activeBufferSources.add(source);
        if (channel === "result") {
          this._resultBufferSource=source;
          this._pendingResultOutcome=null;
        }
        this._publishPlaybackState();
        source.onended=release;
        source.start(0);
        this._lastPlaybackError=null;
        return true;
      } catch (error) {
        release();
        this._lastPlaybackError = {
          name:String(error?.name || "AudioBufferPlaybackError"),
          message:String(error?.message || error || "Audio buffer could not play."),
          src:String(asset),
          at:Date.now(),
        };
        return false;
      }
    }

    _createPlaybackAudio(asset) {
      // HTML fallback voices are created on demand. Web Audio owns its own
      // bounded decoded-buffer cache; no second, unused preload pool is needed.
      const audio=this._createHtmlAudio(asset);
      audio.preload="none";
      return audio;
    }

    _musicVolumeForState(state=this.state) {
      return this._isLayeredBattleState(state)
        || [GRIDSHARD_AUDIO_STATES.VICTORY, GRIDSHARD_AUDIO_STATES.DEFEAT].includes(state)
        ? this.battleMusicVolume : this.musicVolume;
    }

    _musicTargetVolume(state=this.state) {
      return Math.max(
        0,
        Math.min(
          1,
          this.masterVolume
          * this._musicVolumeForState(state)
          * GRIDSHARD_AUDIO_MIX.musicBaseGain
        )
      );
    }

    _battleMusicTargetVolume() {
      return Math.max(
        0,
        Math.min(
          1,
          this._musicTargetVolume(GRIDSHARD_AUDIO_STATES.BATTLE)
          * GRIDSHARD_AUDIO_MIX.battleMusicGain
        )
      );
    }

    _resultMusicTargetVolume() {
      return this._musicTargetVolume(GRIDSHARD_AUDIO_STATES.VICTORY) * GRIDSHARD_AUDIO_MIX.resultMusicGain;
    }

    _usesCombatSfxMix() {
      return this._isLayeredBattleState(this.state)
        || [GRIDSHARD_AUDIO_STATES.VICTORY, GRIDSHARD_AUDIO_STATES.DEFEAT].includes(this.state);
    }

    _sfxTargetVolume() {
      // Combat uses its own tested balance beneath the unchanged user slider.
      const battleDuck = this._usesCombatSfxMix()
        ? GRIDSHARD_AUDIO_MIX.battleSfxGain
        : 1;
      return Math.max(
        0,
        Math.min(
          1,
          this.masterVolume
          * this.sfxVolume
          * GRIDSHARD_AUDIO_MIX.sfxBaseGain
          * battleDuck
        )
      );
    }

    _safePlay(audio) {
      if (!this._appActive || !audio || typeof audio.play !== "function") {
        return Promise.resolve(false);
      }
      audio._gridshardPlayRequested=true;
      const playGeneration=audio._gridshardPlayGeneration || 0;
      let result;
      try {
        result=audio.play();
      } catch (error) {
        this._recordPlaybackFailure(audio, error);
        return Promise.resolve(false);
      }
      return Promise.resolve(result)
        .then(() => {
          if (playGeneration !== (audio._gridshardPlayGeneration || 0)) return false;
          if (!this._appActive || !audio._gridshardPlayRequested) {
            audio.pause();
            return false;
          }
          if (audio===this._resultTrack && audio._gridshardResultStarting) {
            // Start the attack at actual playback, not during network loading
            // or an autoplay rejection. Gesture retries take this same path.
            audio._gridshardResultStarting=false;
            audio._gridshardResultAttackUntil=Date.now() + GRIDSHARD_AUDIO_MIX.resultCrossfadeMs;
            this._retargetResultTrack(audio);
          }
          this._pendingPlayback.delete(audio);
          this._lastPlaybackError = null;
          this._announceMenuTrack(audio);
          return true;
        })
        .catch((error) => {
          if (playGeneration !== (audio._gridshardPlayGeneration || 0)) return false;
          if (!audio._gridshardPlayRequested) return false;
          this._recordPlaybackFailure(audio, error);
          return false;
        });
    }

    _announceMenuTrack(audio) {
      const asset = audio._gridshardAsset;
      const title = MENU_TRACK_TITLES[asset];
      if (!title || this.currentTrack !== audio || audio.paused || this.musicMuted
          || audio._gridshardState !== GRIDSHARD_AUDIO_STATES.MENU
          || asset === this._lastAnnouncedMenuAsset) return;
      this._lastAnnouncedMenuAsset = asset;
      this._onMenuTrackChange?.(title);
    }

    _recordPlaybackFailure(audio, error) {
      const failure = {
        name:String(error?.name || "PlaybackError"),
        message:String(error?.message || error || "Audio playback failed."),
        src:String(audio?.src || audio?._gridshardAsset || ""),
        at:Date.now(),
      };
      this._pendingPlayback.set(audio, failure);
      this._lastPlaybackError = failure;
      return failure;
    }

    async unlock() {
      if (!this._appActive) return {ok:false, attempted:0, pending:0, state:this.state};
      this._gestureObserved = true;
      const contextReady=await this._resumeAudioContext();
      this._syncWebAudioVolumes();
      const candidates = new Set([
        ...this._pendingPlayback.keys(),
        ...[
          this.currentTrack,
          this._resultTrack,
          this.criticalLayerTrack,
          ...this.battleLayerTracks,
        ].filter((audio) => audio && audio.paused !== false),
      ]);
      // A Web Audio score is one synchronized unit, including after a failed
      // download. Individual gesture retries would start stems out of phase.
      const battleTracks = this.battleLayerTracks;
      const webBattle = battleTracks[0] instanceof GridshardSeamlessLoopTrack;
      if (webBattle) {
        for (const track of battleTracks) candidates.delete(track);
      }
      const battleRetry = webBattle && (
        this._battleLayerStart || battleTracks.some(track => track.paused)
      ) ? this._startBattleLayerTracks(battleTracks) : null;
      const results = await Promise.all(
        [...candidates].map((audio) => this._safePlay(audio)).concat(battleRetry ? [battleRetry] : [])
      );
      if (
        contextReady
        && this._pendingResultOutcome
        && this.state === this._pendingResultOutcome
      ) {
        this.playResultSting(this._pendingResultOutcome,{restart:true});
      }
      return {
        ok:contextReady || results.every(Boolean),
        attempted:results.length,
        pending:this._pendingPlayback.size,
        state:this.state,
      };
    }

    prepareBattlePlayback() {
      this._gestureObserved=true;
      const context=this._ensureAudioContext();
      const resumePromise=this._resumeAudioContext();
      this._syncWebAudioVolumes();
      return {
        ok:Boolean(context),
        contextState:context?.state || "unavailable",
        ready:resumePromise,
      };
    }

    bindUserGestureUnlock(target=global.document) {
      if (!target || typeof target.addEventListener !== "function") {
        return { ok:false, reason:"Gesture target is unavailable." };
      }
      if (this._unlockTarget === target && this._unlockHandler) {
        return { ok:true, bound:true };
      }
      this.unbindUserGestureUnlock();
      this._unlockHandler = () => {
        this._ensureAudioContext();
        this.unlock();
      };
      this._unlockTarget = target;
      for (const eventName of ["pointerdown", "keydown", "touchstart"]) {
        target.addEventListener(eventName, this._unlockHandler, {
          capture:true,
          passive:true,
        });
      }
      return { ok:true, bound:true };
    }

    unbindUserGestureUnlock() {
      if (!this._unlockTarget || !this._unlockHandler) return false;
      for (const eventName of ["pointerdown", "keydown", "touchstart"]) {
        this._unlockTarget.removeEventListener(
          eventName,
          this._unlockHandler,
          { capture:true }
        );
      }
      this._unlockTarget = null;
      this._unlockHandler = null;
      return true;
    }

    playbackStatus() {
      return {
        state:this.state,
        gestureObserved:this._gestureObserved,
        pending:this._pendingPlayback.size,
        contextState:this._musicContext?.state || "unavailable",
        decodedAssets:this._musicBufferCache.size,
        activeSfx:this._activeBufferSources.size,
        currentAsset:String(
          (
            this._resultBufferOutcome
              ? this._musicAssets[this._resultBufferOutcome]
              : ""
          )
          || this._resultTrack?.src
          || this.currentTrack?.src
          || this.currentTrack?._gridshardAsset
          || ""
        ),
        lastError:this._lastPlaybackError
          ? { ...this._lastPlaybackError }
          : null,
      };
    }

    _stopAudio(audio) {
      if (!audio) return;
      audio._gridshardPlayRequested=false;
      audio._gridshardPlayGeneration=(audio._gridshardPlayGeneration || 0) + 1;
      this._pendingPlayback.delete(audio);
      this._cancelFade(audio);
      try {
        audio.pause();
        audio.currentTime=0;
      } catch (_) {
        // Browser implementation detail.
      }
    }

    _fade(
      audio,
      from,
      to,
      durationMs,
      onDone=null
    ) {
      if (!audio) {
        if (onDone) onDone();
        return;
      }

      this._cancelFade(audio);

      audio.volume=Math.max(
        0,
        Math.min(1,from)
      );

      if (
        durationMs <= 0
        || typeof global.setInterval
          !== "function"
      ) {
        audio.volume=Math.max(
          0,
          Math.min(1,to)
        );
        if (onDone) onDone();
        return;
      }

      const started=Date.now();
      const timer=global.setInterval(
        () => {
          const progress=Math.min(
            1,
            (
              Date.now()-started
            )/durationMs
          );
          audio.volume=
            from
            + (
              to-from
            )*progress;

          if (progress>=1) {
            global.clearInterval(
              timer
            );
            this._fadeTimers.delete(
              timer
            );
            if (this._fadeTimerByAudio.get(audio) === timer) {
              this._fadeTimerByAudio.delete(audio);
            }
            if (onDone) onDone();
          }
        },
        30
      );
      this._fadeTimers.add(timer);
      this._fadeTimerByAudio.set(audio, timer);
    }

    _stopCriticalLayer({
      fade=true,
    }={}) {
      const layer=
        this.criticalLayerTrack;
      if (!layer) return;

      this.criticalLayerTrack=null;

      if (this.battleLayerTracks.includes(layer)) {
        return;
      }

      const finish=()=>{
        this._stopAudio(
          layer
        );
      };

      if (fade) {
        this._fade(
          layer,
          Number(layer.volume || 0),
          0,
          GRIDSHARD_AUDIO_MIX.crossfadeMs,
          finish
        );
      } else {
        finish();
      }
    }

    _startCriticalLayer() {
      if (
        !this.enabled
        || this.musicMuted
        || this._musicVolumeForState(GRIDSHARD_AUDIO_STATES.CRITICAL_CORE)<=0
        || !this._canPlayAudio()
      ) {
        return;
      }

      if (this.battleLayerTracks.length) {
        this._battleLayerState = GRIDSHARD_AUDIO_STATES.CRITICAL_CORE;
        this.criticalLayerTrack = this._battleLayerTrack("pressure");
        this._applyBattleLayerMix(1);
        return;
      }

      if (
        this.criticalLayerTrack
        && !this.battleLayerTracks.includes(this.criticalLayerTrack)
      ) {
        return;
      }

      const layer=
        this._createHtmlAudio(
          this._criticalLayerAsset
        );
      layer.loop=true;
      layer.volume=0;
      this.criticalLayerTrack=layer;
      this._safePlay(layer);

      this._fade(
        layer,
        0,
        this._battleMusicTargetVolume()
          * GRIDSHARD_AUDIO_MIX
            .criticalLayerGain,
        GRIDSHARD_AUDIO_MIX
          .crossfadeMs
      );
    }

    _isLayeredBattleState(state) {
      return [
        GRIDSHARD_AUDIO_STATES.BATTLE_INTRO,
        GRIDSHARD_AUDIO_STATES.BATTLE,
        GRIDSHARD_AUDIO_STATES.BATTLE_PRESSURE,
        GRIDSHARD_AUDIO_STATES.CRITICAL_CORE,
      ].includes(state);
    }

    _battlePressureForState(state) {
      if (state === GRIDSHARD_AUDIO_STATES.CRITICAL_CORE) return 1;
      if (state === GRIDSHARD_AUDIO_STATES.BATTLE_PRESSURE) {
        return Math.max(.72, this.battlePressure);
      }
      if (state === GRIDSHARD_AUDIO_STATES.BATTLE_INTRO) return .24;
      return Math.max(.32, this.battlePressure);
    }

    _battleLayerSet() {
      const expedition = this._expeditionBattleId && global.GridshardExpeditionAudio?.battles?.[this._expeditionScore];
      const layers = expedition ? GRIDSHARD_BATTLE_LAYERS.map(layer => ({...layer, asset:expedition[layer.id]}))
        : this._followupSeasonMusic ? GRIDSHARD_BATTLE_LAYERS : FIRST_SEASON_BATTLE_LAYERS;
      const memory = Number(global.navigator?.deviceMemory);
      if (Number.isFinite(memory) && memory > 0 && memory <= 2) {
        return layers.filter(
          layer => GRIDSHARD_LOW_MEMORY_BATTLE_LAYERS.includes(layer.id)
        );
      }
      return [...layers];
    }

    _battleLayerTrack(id) {
      return this.battleLayerTracks.find(
        track => track._gridshardLayer?.id === id
      ) || null;
    }

    _applyBattleLayerMix(pressure=this.battlePressure, {fade=false}={}) {
      const normalized = Math.max(0, Math.min(1, Number(pressure)));
      this.battlePressure = normalized;
      const activeIds =
        GRIDSHARD_BATTLE_STATE_LAYERS[this._battleLayerState]
        || GRIDSHARD_BATTLE_STATE_LAYERS[GRIDSHARD_AUDIO_STATES.BATTLE];
      for (const track of this.battleLayerTracks) {
        const layer = track?._gridshardLayer;
        if (!layer) continue;
        // Web Audio izlerinde savaş kazancı kanalda uygulanır; HTML ses
        // yedeğinde iz sesi 0–1 aralığında kalmak zorundadır.
        const busApplied =
          track instanceof GridshardSeamlessLoopTrack
          && Boolean(this._battleMusicBusNode);
        // HTML only clamps the final per-stem level. Clamping the boosted
        // bus first silently erased battle-gain changes at default volume.
        const base = this._musicTargetVolume(GRIDSHARD_AUDIO_STATES.BATTLE)
          * (busApplied ? 1 : GRIDSHARD_AUDIO_MIX.battleMusicGain);
        const target = activeIds.includes(layer.id)
          ? Math.min(
              1,
              base
                * (layer.baseGain + layer.pressureGain * normalized)
            )
          : 0;
        if (fade) {
          this._fade(track, Number(track.volume || 0), target, 420);
        } else {
          // Süren bir geçiş, yeni baskı değerini bitişinde ezmemeli.
          this._cancelFade(track);
          track.volume = target;
        }
        if ("playbackRate" in track) track.playbackRate = 1;
      }
    }

    _cancelFade(audio) {
      const timer = this._fadeTimerByAudio.get(audio);
      if (timer === undefined) return;
      if (typeof global.clearInterval === "function") {
        global.clearInterval(timer);
      }
      this._fadeTimers.delete(timer);
      this._fadeTimerByAudio.delete(audio);
    }

    _stopBattleLayers({fade=true}={}) {
      const tracks = [...this.battleLayerTracks];
      this._battleLayerStart = null;
      this.battleLayerTracks = [];
      this._battleLayerState = null;
      if (tracks.includes(this.currentTrack)) this.currentTrack = null;
      if (tracks.includes(this.criticalLayerTrack)) this.criticalLayerTrack = null;
      for (const track of tracks) {
        if (fade) {
          this._fade(
            track,
            Number(track.volume || 0),
            0,
            GRIDSHARD_AUDIO_MIX.crossfadeMs,
            () => this._stopAudio(track)
          );
        } else {
          this._stopAudio(track);
        }
      }
    }

    _createBattleLayerTracks() {
      const context = this._ensureAudioContext();
      const webAudio = Boolean(context) && typeof global.fetch === "function";
      return this._battleLayerSet().map(layer => {
        const track = webAudio
          ? new GridshardSeamlessLoopTrack(
              context,
              layer.asset,
              this._musicBufferCache,
              this._battleMusicBusNode || this._musicOutputNode
            )
          : this._createHtmlAudio(layer.asset);
        track._gridshardLayer = layer;
        track._gridshardAsset = layer.asset;
        track.loop = true;
        track.volume = 0;
        return track;
      });
    }

    _startBattleLayerTracks(tracks) {
      if (!tracks.length || this.battleLayerTracks !== tracks || !this._appActive) return Promise.resolve(false);
      if (!(tracks[0] instanceof GridshardSeamlessLoopTrack)) {
        // Web Audio yoksa HTML öğeleri ayrı başlar; senkron garanti edilmez.
        return Promise.all(tracks.map(track => this._safePlay(track))).then(results => results.every(Boolean));
      }
      if (this._battleLayerStart?.tracks === tracks) return this._battleLayerStart.promise;
      const start = { tracks, promise:null };
      this._battleLayerStart = start;
      // Stem'ler tek tek oynatılırsa çözümleme süreleri faz kayması yaratır.
      // Hepsi çözülene kadar beklenir ve aynı bağlam zamanında başlatılır.
      // paused=false, unlock() yolunun stem'leri tek tek başlatmasını önler.
      for (const track of tracks) track.paused = false;
      const context = tracks[0].context;
      start.promise = Promise.all(tracks.map(track => track._loadBuffer()))
        .then((buffers) => {
          if (this._battleLayerStart !== start || this.battleLayerTracks !== tracks || !this._appActive) return false;
          const when = context.currentTime + .05;
          tracks.forEach((track, index) => track.startAt(buffers[index], when, 0));
          this._lastPlaybackError = null;
          return true;
        })
        .catch((error) => {
          if (this._battleLayerStart !== start || this.battleLayerTracks !== tracks) return false;
          // startAt may fail after earlier stems have started. Release the
          // whole group, and leave it paused so the next gesture can retry.
          for (const track of tracks) track.pause();
          this._lastPlaybackError = {
            name:String(error?.name || "AudioBufferError"),
            message:String(error?.message || error || "Battle layers could not be loaded."),
            src:"battle_layers",
            at:Date.now(),
          };
          return false;
        })
        .finally(() => {
          if (this._battleLayerStart === start) this._battleLayerStart = null;
        });
      this._resumeAudioContext();
      return start.promise;
    }

    _transitionToBattleLayers(state) {
      if (
        !this.enabled
        || this.musicMuted
        || this._musicVolumeForState(state) <= 0
        || !this._canPlayAudio()
      ) return;

      const pressure = this._battlePressureForState(state);
      if (this.battleLayerTracks.length) {
        this._battleLayerState = state;
        this.currentTrack = this.battleLayerTracks[0];
        this.criticalLayerTrack =
          state === GRIDSHARD_AUDIO_STATES.CRITICAL_CORE
            ? this._battleLayerTrack("pressure")
            : null;
        this._applyBattleLayerMix(pressure, {fade:true});
        if (this.battleLayerTracks.some(track => track.paused)) {
          this._startBattleLayerTracks(this.battleLayerTracks);
        }
        return;
      }

      const previous = this.currentTrack;
      this._stopCriticalLayer({fade:false});
      this._stopBattleLayers({fade:false});
      const tracks = this._createBattleLayerTracks();
      this.battleLayerTracks = tracks;
      this._battleLayerState = state;
      this.currentTrack = tracks[0] || null;
      this.criticalLayerTrack =
        state === GRIDSHARD_AUDIO_STATES.CRITICAL_CORE
          ? this._battleLayerTrack("pressure")
          : null;
      this._applyBattleLayerMix(pressure, {fade:true});
      this._startBattleLayerTracks(tracks);

      if (previous && !tracks.includes(previous)) {
        this._fade(
          previous,
          Number(previous.volume || 0),
          0,
          GRIDSHARD_AUDIO_MIX.crossfadeMs,
          () => this._stopAudio(previous)
        );
      }
    }

    _transitionToStateAsset(
      state,
      {playlistAdvance=false}={}
    ) {
      if (
        !this._appActive
        ||
        !this.enabled
        || this.musicMuted
        || this._musicVolumeForState(state)<=0
        || !this._canPlayAudio()
      ) {
        this._stopAllMusic();
        return;
      }

      if (state !== GRIDSHARD_AUDIO_STATES.MENU) {
        this._clearMenuAdvance();
      }

      if (
        this._isLayeredBattleState(state)
        && !GRIDSHARD_BATTLE_MUSIC_ENABLED
      ) {
        this._stopAllMusic();
        return;
      }

      this._stopResultTrack();
      this._stopResultBuffer();

      if (this._isLayeredBattleState(state)) {
        // Savaş katmanları bellekte yer tutar; çalma listesinin çözülmüş
        // parçaları bırakılır (tek parçalı listede döngü önbellekte kalır).
        if (this._menuPlaylistEnabled()) this._releaseMenuBuffers();
        this._transitionToBattleLayers(state);
        return;
      }

      const previous=
        this.currentTrack;
      const previousState = previous?._gridshardState || null;
      const menu = state === GRIDSHARD_AUDIO_STATES.MENU;
      const pool = state === GRIDSHARD_AUDIO_STATES.POOL;
      if (!playlistAdvance && this._copperDawnMusic && (menu || pool)
        && previous?._gridshardAsset === COPPER_DAWN_MENU_TRACK) {
        if (menu) this._armMenuAdvance();
        return;
      }
      const copperDawnResume = pool && this._copperDawnMusic && this._menuResume?.asset === COPPER_DAWN_MENU_TRACK;
      const playlistTrack =
        (menu || copperDawnResume)
        && this._menuPlaylistEnabled();
      if (
        state === GRIDSHARD_AUDIO_STATES.POOL
        && previousState === GRIDSHARD_AUDIO_STATES.MENU
      ) {
        this._rememberMenuPosition({running:true});
      }
      const selection = playlistTrack
        ? this._selectMenuTrack({advance:playlistAdvance})
        : null;
      // Tek parçalı listede menü o parçayı kesintisiz döndürür.
      const asset=selection
        ? selection.asset
        : (
            state === GRIDSHARD_AUDIO_STATES.MENU
            && this._menuPlaylist[0]
          )
          || this._musicAssets[
            state
          ];
      if (!asset) return;

      const leavingLayeredBattle = this.battleLayerTracks.length > 0;
      if (leavingLayeredBattle) {
        this._stopBattleLayers();
      }
      const seamlessState = [
        GRIDSHARD_AUDIO_STATES.MENU,
        GRIDSHARD_AUDIO_STATES.POOL,
        GRIDSHARD_AUDIO_STATES.MATCHMAKING,
      ].includes(state);
      const next=playlistTrack
        ? this._createMenuPlaylistTrack(asset)
        : this._createMusicTrack(
            asset,
            {seamless:seamlessState}
          );
      // Listeden yeni seçilen parça baştan başlar; fazı yalnız kaldığı yerden
      // süren parça devralır.
      const freshPlaylistTrack =
        Boolean(selection) && !(selection.position > 0);
      const phaseLockedTransition =
        [GRIDSHARD_AUDIO_STATES.MENU, GRIDSHARD_AUDIO_STATES.POOL]
          .includes(previousState)
        && [GRIDSHARD_AUDIO_STATES.MENU, GRIDSHARD_AUDIO_STATES.POOL]
          .includes(state)
        && !freshPlaylistTrack;
      const transitionMs =
        playlistAdvance
          ? GRIDSHARD_AUDIO_MIX.playlistCrossfadeMs
          : phaseLockedTransition
          ? GRIDSHARD_AUDIO_MIX.menuPoolCrossfadeMs
          : (
              [
                GRIDSHARD_AUDIO_STATES.VICTORY,
                GRIDSHARD_AUDIO_STATES.DEFEAT,
              ].includes(state)
                ? GRIDSHARD_AUDIO_MIX.resultCrossfadeMs
                : GRIDSHARD_AUDIO_MIX.crossfadeMs
            );

      next._gridshardState = copperDawnResume ? GRIDSHARD_AUDIO_STATES.MENU : state;
      next._gridshardAsset = asset;
      next.preload = "auto";
      if (selection && selection.position > 0) {
        // Kalınan yer: arka plandan ya da Hazırlık ekranından dönüş.
        next.currentTime = selection.position;
      } else if (
        phaseLockedTransition
        && Number.isFinite(Number(previous?.currentTime))
      ) {
        next.currentTime = (
          Math.max(0, Number(previous.currentTime))
          % GRIDSHARD_CONTINUOUS_LOOP_SECONDS
        );
      }
      if (playlistTrack) {
        this._releaseMenuBuffers(asset);
      }

      next.loop=
        ![
          GRIDSHARD_AUDIO_STATES
            .VICTORY,
          GRIDSHARD_AUDIO_STATES
            .DEFEAT,
        ].includes(state);

      const terminalState=[
        GRIDSHARD_AUDIO_STATES.VICTORY,
        GRIDSHARD_AUDIO_STATES.DEFEAT,
      ].includes(state);
      next.volume=terminalState
        ? this._musicTargetVolume()
        : 0;
      this.currentTrack=next;
      this._safePlay(next);
      if (playlistTrack && menu) {
        this._armMenuAdvance();
      } else {
        this._clearMenuAdvance();
      }

      if (!terminalState) {
        this._fade(
          next,
          0,
          this._musicTargetVolume(),
          transitionMs
        );
      }

      if (
        previous
        && !leavingLayeredBattle
        && previous!==next
      ) {
        this._fade(
          previous,
          Number(
            previous.volume || 0
          ),
          0,
          transitionMs,
          ()=>{
            this._stopAudio(
              previous
            );
          }
        );
      }

      if (
        state
        === GRIDSHARD_AUDIO_STATES
          .CRITICAL_CORE
      ) {
        this._startCriticalLayer();
      } else {
        this._stopCriticalLayer();
      }
    }

    ensureResultPlayback(outcome) {
      if (
        ![
          GRIDSHARD_AUDIO_STATES.VICTORY,
          GRIDSHARD_AUDIO_STATES.DEFEAT,
        ].includes(outcome)
      ) {
        return Promise.resolve(false);
      }
      if (
        this._resultSuppressed
        || !this.enabled
        || this.musicMuted
        || this._musicVolumeForState(outcome)<=0
      ) {
        return Promise.resolve(false);
      }
      if (
        this._resultBufferOutcome===outcome
        && this._resultBufferSource
      ) {
        return Promise.resolve(true);
      }
      if (
        this._resultBufferOutcome===outcome
        && this._resultPlaybackPromise
      ) {
        return this._resultPlaybackPromise;
      }
      return this.playResultSting(outcome,{restart:false});
    }

    _stopResultTrack() {
      const track=this._resultTrack;
      this._resultTrack=null;
      if (this.currentTrack===track) this.currentTrack=null;
      if (track) this._stopAudio(track);
    }

    _stopResultBuffer() {
      this._resultPlaybackGeneration++;
      const source=this._resultBufferSource;
      this._resultBufferSource=null;
      this._resultBufferOutcome=null;
      this._resultPlaybackPromise=null;
      this._pendingResultOutcome=null;
      if (!source) {
        this._publishPlaybackState();
        return;
      }
      this._stopBufferSource(source);
      this._publishPlaybackState();
    }

    _playHtmlResultSting(outcome) {
      if (this._resultSuppressed || !this._appActive || !this._canPlayAudio()) return Promise.resolve(false);
      this._stopResultTrack();
      const asset=this._musicAssets[outcome];
      const track=this._createPlaybackAudio(asset);
      track._gridshardState=outcome;
      track._gridshardAsset=asset;
      track.loop=false;
      track.volume=0;
      track._gridshardResultStarting=true;
      track._gridshardResultTarget=undefined;
      this._resultTrack=track;
      this.currentTrack=track;
      this._pendingResultOutcome=null;
      if (typeof track.addEventListener === "function") {
        track.addEventListener("ended",()=>{
          if (this._resultTrack===track) this._resultTrack=null;
          if (this.currentTrack===track) this.currentTrack=null;
        },{once:true});
      }
      const playback=this._safePlay(track);
      this._resultPlaybackPromise=playback;
      return playback;
    }

    _retargetResultTrack(track=this._resultTrack) {
      if (!track) return;
      if (track._gridshardResultStarting) return;
      const target=this._resultMusicTargetVolume();
      if (track._gridshardResultTarget===target) return;
      track._gridshardResultTarget=target;
      const remaining=Math.max(0,(track._gridshardResultAttackUntil || 0) - Date.now());
      if (remaining>0) this._fade(track,Number(track.volume || 0),target,remaining);
      else {
        this._cancelFade(track);
        track.volume=target;
      }
    }

    stopResultPlayback() {
      // Reward-ad press is a per-result stop, not a change to user settings.
      // Render, unlock, preference and foreground handlers must not restart it.
      this._resultSuppressed=true;
      this._stopResultTrack();
      this._stopResultBuffer();
    }

    playResultSting(outcome,{restart=true}={}) {
      if (
        this._resultSuppressed
        || !this._appActive
        ||
        ![
          GRIDSHARD_AUDIO_STATES.VICTORY,
          GRIDSHARD_AUDIO_STATES.DEFEAT,
        ].includes(outcome)
        || !this.enabled
        || this.musicMuted
        || this._musicVolumeForState(outcome)<=0
      ) {
        return Promise.resolve(false);
      }

      if (
        !restart
        && this._resultBufferOutcome===outcome
      ) {
        if (this._resultBufferSource) return Promise.resolve(true);
        if (this._resultPlaybackPromise) return this._resultPlaybackPromise;
      }
      if (
        !restart
        && this._resultTrack?._gridshardState===outcome
      ) {
        // Do not bypass an in-progress soft attack on repeated render calls.
        this._retargetResultTrack();
        return this._safePlay(this._resultTrack);
      }

      this._stopAllMusic();
      const asset=this._musicAssets[outcome];
      const resultGeneration=this._resultPlaybackGeneration;
      if (this._ensureAudioContext()) {
        this._resultBufferOutcome=outcome;
        this._pendingResultOutcome=outcome;
        this._publishPlaybackState();
        const playback=this._playAudioBuffer(
          asset,
          {channel:"result",outcome,resultGeneration}
        ).then((played)=>{
          if (played) return true;
          if (
            this._resultSuppressed
            || this._resultPlaybackGeneration!==resultGeneration
            || this.state!==outcome
            || this._resultBufferOutcome!==outcome
          ) {
            return false;
          }
          return this._playHtmlResultSting(outcome);
        });
        this._resultPlaybackPromise=playback;
        return playback;
      }
      this._resultBufferOutcome=outcome;
      this._publishPlaybackState();
      return this._playHtmlResultSting(outcome);
    }

    _stopAllMusic() {
      this._clearMenuAdvance();
      const current=
        this.currentTrack;
      this.currentTrack=null;
      if (current) {
        this._stopAudio(
          current
        );
      }
      this._stopBattleLayers({fade:false});
      this._stopCriticalLayer({
        fade:false,
      });
      this._stopResultTrack();
      this._stopResultBuffer();
    }

    setState(state) {
      if (
        !Object.values(
          GRIDSHARD_AUDIO_STATES
        ).includes(state)
      ) {
        return {
          ok:false,
          reason:
            "Bilinmeyen GRIDSHARD audio state.",
        };
      }

      const changed=
        this.state!==state;
      if (changed) this._resultSuppressed=false;
      this.state=state;
      // Savaşa girişte/çıkışta efekt kanalının kısma çarpanı güncellenir.
      if (changed) this._syncWebAudioVolumes();
      // Menüden gerçekten çıkıldıysa (eşleşme, savaş, sonuç) kalınan yer
      // unutulur; dönüşte sıradaki parça başlar.
      if (
        ![
          GRIDSHARD_AUDIO_STATES.MENU,
          GRIDSHARD_AUDIO_STATES.POOL,
        ].includes(state)
      ) {
        this._menuResume=null;
      }

      if (
        [
          GRIDSHARD_AUDIO_STATES.VICTORY,
          GRIDSHARD_AUDIO_STATES.DEFEAT,
        ].includes(state)
      ) {
        this.playResultSting(state,{restart:changed});
        return {
          ok:true,
          state,
          asset:this._musicAssets[state],
          criticalLayer:null,
          direction:GRIDSHARD_AUDIO_DIRECTION[state],
          mix:GRIDSHARD_AUDIO_MIX,
        };
      }

      if (changed || (!this.currentTrack && !this.battleLayerTracks.length)) {
        this._transitionToStateAsset(
          state
        );
      } else if (
        state
        === GRIDSHARD_AUDIO_STATES
          .CRITICAL_CORE
      ) {
        this._startCriticalLayer();
      }

      return {
        ok:true,
        state,
        asset:
          this._musicAssets[
            state
          ],
        criticalLayer:
          state
          === GRIDSHARD_AUDIO_STATES
            .CRITICAL_CORE
            ? this._criticalLayerAsset
            : null,
        direction:
          GRIDSHARD_AUDIO_DIRECTION[
            state
          ],
        mix:
          GRIDSHARD_AUDIO_MIX,
      };
    }

    _playHtmlCue(cue,{gain=1}={}) {
      if (!this._appActive || !cue || !this._canPlayAudio()) return Promise.resolve(false);
      const audio=this._createPlaybackAudio(cue.asset);
      audio.volume=Math.min(1,this._sfxTargetVolume() * gain);
      this._activeSfx.add(audio);
      const release=()=>{
        this._activeSfx.delete(audio);
        if (typeof audio.removeEventListener === "function") {
          audio.removeEventListener("ended",release);
          audio.removeEventListener("error",release);
        }
      };
      if (typeof audio.addEventListener === "function") {
        audio.addEventListener("ended",release);
        audio.addEventListener("error",release);
      }
      return this._safePlay(audio).then((played)=>{
        // Short combat cues have no value after a later gesture/network
        // recovery. Keep music retryable, but never retain/replay failed shots.
        if (!played) {
          this._stopAudio(audio);
          release();
        }
        return played;
      });
    }

    _stopBufferSource(source) {
      // Keep the owner's cleanup before detaching onended: stopping only the
      // source leaves its per-voice gain/panner connected to the audio graph.
      const release=source.onended;
      source.onended=null;
      try { source.stop(); } catch (_) {}
      if (typeof release==="function") release();
      else {
        this._activeBufferSources.delete(source);
        try { source.disconnect(); } catch (_) {}
      }
    }

    _stopActiveSfx() {
      this._sfxPlaybackGeneration++;
      for (const source of [...this._activeBufferSources]) {
        if (source === this._resultBufferSource) continue;
        this._stopBufferSource(source);
      }
      for (const audio of [...this._activeSfx]) {
        this._activeSfx.delete(audio);
        this._stopAudio(audio);
      }
      this._publishPlaybackState();
    }

    triggerCue(name,{pan=0}={}) {
      const cue=GRIDSHARD_SFX_CUES[name];

      if (!cue) {
        return {
          ok:false,
          reason:"Bilinmeyen GRIDSHARD ses efekti.",
        };
      }

      const audible=
        this._appActive
        && this.enabled
        && this.sfxEnabled
        && !this.soundMuted
        && this.sfxVolume>0;
      const played=audible && this._admitSfxVoice(name);
      let playback=Promise.resolve(false);
      if (played) {
        const gain=this._cueGain(name);
        if (this._ensureAudioContext()) {
          const sfxGeneration=this._sfxPlaybackGeneration;
          playback=this._playAudioBuffer(cue.asset,{channel:"sfx",gain,sfxGeneration,pan})
            .then((played)=>{
              if (!played && sfxGeneration===this._sfxPlaybackGeneration) return this._playHtmlCue(cue,{gain});
              return played;
            });
        } else {
          playback=this._playHtmlCue(cue,{gain});
        }
      }

      return {
        ok:true,
        name,
        played,
        playback,
        suppression:!audible ? "preferences_or_inactive" : !played ? "voice_limit" : null,
        normalizedPeakDbfs:
          GRIDSHARD_AUDIO_MIX
            .sfxPeakDbfs,
        ...cue,
      };
    }

    previewMusic(
      state=GRIDSHARD_AUDIO_STATES.MENU
    ) {
      if (
        !this._musicAssets[
          state
        ]
      ) {
        return {
          ok:false,
          reason:
            "Önizlenecek müzik state'i bulunamadı.",
        };
      }

      this._transitionToStateAsset(
        state
      );

      return {
        ok:true,
        state,
        asset:
          this._musicAssets[
            state
          ],
      };
    }

    previewSfx(
      cue="core_hit"
    ) {
      return this.triggerCue(
        cue
      );
    }

    setBattlePressure(value=0.5) {
      const pressure=Math.max(
        0,
        Math.min(
          1,
          Number(value)
        )
      );

      const stage=
        pressure >= .72
          ? "high"
          : (
              pressure >= .38
                ? "medium"
                : "low"
            );

      this.battlePressure = pressure;
      if (this.battleLayerTracks.length) {
        // Durumun taban baskısı (ör. kritik çekirdekte tam baskı) korunur;
        // çağıran yalnız savaşın gerilimini yükseltebilir.
        this._applyBattleLayerMix(
          this._battleLayerState
            ? this._battlePressureForState(this._battleLayerState)
            : pressure
        );
      }

      if (
        this.criticalLayerTrack
        && !this.battleLayerTracks.includes(this.criticalLayerTrack)
      ) {
        const stageGain={
          low:
            GRIDSHARD_AUDIO_MIX
              .criticalLayerGain,
          medium:
            (
              GRIDSHARD_AUDIO_MIX
                .criticalLayerGain
              + GRIDSHARD_AUDIO_MIX
                .criticalLayerMaxGain
            ) / 2,
          high:
            GRIDSHARD_AUDIO_MIX
              .criticalLayerMaxGain,
        }[stage];

        this.criticalLayerTrack.volume=
          this._battleMusicTargetVolume()
          * stageGain;

        if (
          "playbackRate"
          in this.criticalLayerTrack
        ) {
          this.criticalLayerTrack
            .playbackRate={
              low:.96,
              medium:1.0,
              high:1.06,
            }[stage];
        }
      }

      return {
        pressure,
        stage,
      };
    }

    setPreferences({
      soundVolume =
        this.sfxVolume,
      musicVolume =
        this.musicVolume,
      battleMusicVolume =
        this.battleMusicVolume,
      soundMuted =
        this.soundMuted,
      musicMuted =
        this.musicMuted,
    }={}) {
      this.sfxVolume=Math.max(
        0,
        Math.min(
          1,
          Number(soundVolume)
        )
      );
      this.musicVolume=Math.max(
        0,
        Math.min(
          1,
          Number(musicVolume)
        )
      );
      this.battleMusicVolume=Math.max(0,Math.min(1,Number(battleMusicVolume)));
      this.soundMuted=
        Boolean(soundMuted);
      this.musicMuted=
        Boolean(musicMuted);
      this._syncWebAudioVolumes();

      if (
        this.soundMuted
        || this.sfxVolume<=0
      ) {
        this._stopActiveSfx();
      }

      if (
        this.musicMuted
        || this._musicVolumeForState()<=0
      ) {
        if (this.currentTrack?._gridshardAsset === COPPER_DAWN_MENU_TRACK) this._rememberMenuPosition();
        this._stopAllMusic();
      } else if (
        [
          GRIDSHARD_AUDIO_STATES.VICTORY,
          GRIDSHARD_AUDIO_STATES.DEFEAT,
        ].includes(this.state)
      ) {
        this._retargetResultTrack();
        this.ensureResultPlayback(this.state);
      } else if (
        this.battleLayerTracks.length
      ) {
        this._applyBattleLayerMix(this.battlePressure);
      } else if (
        this.currentTrack
      ) {
        this.currentTrack.volume=
          this._musicTargetVolume();

        if (
          this.criticalLayerTrack
        ) {
          this.criticalLayerTrack
            .volume=
              this._battleMusicTargetVolume()
              * GRIDSHARD_AUDIO_MIX
                .criticalLayerGain;
        }
      } else {
        this._transitionToStateAsset(
          this.state
        );
      }

      return this.preferences();
    }

    preferences() {
      return {
        soundVolume:
          this.sfxVolume,
        musicVolume:
          this.musicVolume,
        battleMusicVolume:
          this.battleMusicVolume,
        soundMuted:
          this.soundMuted,
        musicMuted:
          this.musicMuted,
        mixVersion:
          GRIDSHARD_AUDIO_MIX
            .version,
      };
    }

    setMasterVolume(value) {
      this.masterVolume=Math.max(
        0,
        Math.min(
          1,
          Number(value)
        )
      );

      this._syncWebAudioVolumes();

      if (this.currentTrack) {
        if (this.currentTrack===this._resultTrack) this._retargetResultTrack();
        else this.currentTrack.volume=this._musicTargetVolume();
      }
      if (this.battleLayerTracks.length) {
        this._applyBattleLayerMix(this.battlePressure);
      }
      if (
        this.criticalLayerTrack
        && !this.battleLayerTracks.includes(this.criticalLayerTrack)
      ) {
        this.criticalLayerTrack
          .volume=
            this._battleMusicTargetVolume()
            * GRIDSHARD_AUDIO_MIX
              .criticalLayerGain;
      }

      return this.masterVolume;
    }
  }

  global.GRIDSHARD_SFX_VOICE_LIMIT=
    GRIDSHARD_SFX_VOICE_LIMIT;
  global.GRIDSHARD_AUDIO_STATES=
    GRIDSHARD_AUDIO_STATES;
  global.GRIDSHARD_AUDIO_DIRECTION=
    GRIDSHARD_AUDIO_DIRECTION;
  global.GRIDSHARD_AUDIO_MIX=
    GRIDSHARD_AUDIO_MIX;
  global.GRIDSHARD_MUSIC_ASSETS=
    GRIDSHARD_MUSIC_ASSETS;
  global.GRIDSHARD_MENU_PLAYLIST=
    GRIDSHARD_MENU_PLAYLIST;
  global.GRIDSHARD_CRITICAL_LAYER=
    GRIDSHARD_CRITICAL_LAYER;
  global.GRIDSHARD_CONTINUOUS_LOOP_SECONDS=
    GRIDSHARD_CONTINUOUS_LOOP_SECONDS;
  global.GRIDSHARD_BATTLE_LAYERS=
    GRIDSHARD_BATTLE_LAYERS;
  global.GRIDSHARD_BATTLE_STATE_LAYERS=
    GRIDSHARD_BATTLE_STATE_LAYERS;
  global.GRIDSHARD_BATTLE_MUSIC_ENABLED=
    GRIDSHARD_BATTLE_MUSIC_ENABLED;
  global.gridshardResolveAudioAsset=
    gridshardResolveAudioAsset;
  global.GRIDSHARD_SFX_CUES=
    GRIDSHARD_SFX_CUES;
  global.GridshardAudioDirector=
    GridshardAudioDirector;
})(
  typeof window!=="undefined"
    ? window
    : globalThis
);
