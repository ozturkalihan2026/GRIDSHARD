(function (global) {
  "use strict";
  // Single source for package 8A. Stable IDs, never localized names, select art.
  // All paths are also declared in the inert HTML build allowlist.
  const ROOT = "./assets/ui/modules-physical-v1/";
  const VIEW_ROOT = "./assets/ui/modules-views-v3/";
  const NAMES = Object.freeze({"Sönümleyici":"armor","Onarım Modülü":"repair","Zırh":"armor","Lazer": "laser", "Darbe Topu": "pulse_cannon", "Ray Topu": "railgun", "Füze Fırlatıcı": "missile_launcher", "Dron Üssü": "drone_bay", "Ark Topu": "arc_cannon", "Plazma Havanı": "plasma_mortar", "Kuantum Tekrarlayıcı": "quantum_repeater", "Seri Top": "burst_cannon", "Kalkan Kırıcı": "shield_breaker", "Kalkan": "shield", "Zırh": "armor", "Bariyer": "barrier", "Yansıtıcı": "reflector", "Muhafız Kubbe": "guardian_dome", "Faz Zırhı": "phase_armor", "Tampon": "buffer_shield", "Son Siper": "last_bastion", "Onarım": "repair", "Güçlendirici": "amplifier", "EMP": "emp", "Yavaşlatıcı Virüs": "virus", "Arındırıcı": "cleanser", "Hız Rölesi": "speed_relay"});
  const ATLAS_IDS = new Set(["laser","shield","cooler","battery","amplifier","emp","repair","armor","pulse_cannon","missile_launcher"]);
  const IDS = new Set(["laser", "pulse_cannon", "railgun", "missile_launcher", "drone_bay", "arc_cannon", "plasma_mortar", "quantum_repeater", "burst_cannon", "shield_breaker", "shield", "armor", "barrier", "reflector", "guardian_dome", "phase_armor", "buffer_shield", "last_bastion", "repair", "amplifier", "emp", "virus", "cleanser", "speed_relay"]);
  const DIRECTIONS = new Set(["ne", "nw", "se", "sw"]);
  // Approved paintings as layers: fixed base + painted heading head (8A v1).
  // Registration is measured from the art by tools/prepare-module-layers.cjs.
  const LAYERS = global.GridshardModuleLayerData || (typeof module !== "undefined" && module.exports ? require("./module-layer-data.js") : null);
  for (const [id, layer] of Object.entries(LAYERS || {})) {
    if (!layer.core) IDS.add(id);
  }
  // Older reward/collection callers sometimes have a name only. Resolve
  // those through the admitted canon as well as historical spelling aliases;
  // registering new artwork must not leave those views on the generic chip.
  const CANON_NAMES = new Map();
  for (const row of global.GRIDSHARD_CANON_MODULES || []) {
    if (!IDS.has(row.id)) continue;
    for (const name of [row.name_tr, row.name_en]) {
      if (typeof name === 'string' && name) CANON_NAMES.set(name, row.id);
    }
  }
  // The painted stage is a little larger than the cell and rises above it,
  // like an upright object standing on its socket. Square, bottom anchored.
  // Both stand on one socket. The reactor is the visual anchor, rather than
  // shrinking it into the floor while ordinary devices tower over it.
  const STAGE = Object.freeze({ left:-.2, top:-.4, size:1.4 });
  const CORE_STAGE = Object.freeze({ left:-.3, top:-.58, size:1.6 });
  // Both circuits lie on one GROUND plane seen by the fixed battle camera.
  // A device turns only about its vertical axis: the painting whose ground
  // yaw is nearest to the target's ground direction is shown, never rotated
  // in screen space (that made barrels point at the sky/floor — user, 19 Oct).
  // Plane angles: x right, y toward the camera (south). Any of the eight
  // headings that has a painting is used; missing ones fall to the nearest.
  // 16-view paintings are keyed y00..y15: y00 = east, clockwise in 22.5° steps
  // on the ground (y04 = south/toward the camera, y12 = north/away).
  const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
  const GROUND_YAW = Object.freeze({ e:0, se:Math.PI/4, s:Math.PI/2, sw:3*Math.PI/4, w:Math.PI, nw:-3*Math.PI/4, n:-Math.PI/2, ne:-Math.PI/4,
    ...Object.fromEntries(Array.from({length:16},(_,i)=>["y"+String(i).padStart(2,"0"), wrap(i*Math.PI/8)])) });
  const KEEP_HEADING = 4 * Math.PI / 180;
  const pct = v => `${Math.round(v * 100000) / 1000}%`;
  function boxStyle(img, part) {
    if (!img.style) return;
    img.style.left=pct(part.left); img.style.top=pct(part.top);
    img.style.width=pct(part.size); img.style.height=pct(part.size);
  }
  const views = new WeakMap();
  const headingPlans = new WeakMap();
  // Direction paintings otherwise decode for the first time during a shot.
  // Retain only the current deck, never the whole collection. Work is bounded
  // and stops starting new requests as soon as the menu is no longer visible.
  const preparedArt = new Map();
  const preparingArt = new Set();
  let preparationQueue = [], wantedArt = new Set(), preparationAllowed = () => false;
  let preparedBytes = 0;
  const PREPARED_BYTE_LIMIT = 32 * 1024 * 1024;
  function prepareBattleArt(ids, coreId, canLoad = () => true) {
    if (typeof global.Image !== "function") return;
    const paths = [];
    for (const id of [...new Set(ids || []), coreId]) {
      const layer = LAYERS?.[id];
      if (!layer) continue;
      for (const part of [layer.base, layer.art, ...Object.values(layer.heads || {})]) {
        if (part?.src) paths.push("./" + part.src);
      }
    }
    wantedArt = new Set(paths.slice(0, 64));
    preparationAllowed = canLoad;
    for (const [src, entry] of preparedArt) {
      if (!wantedArt.has(src)) { preparedBytes -= entry.bytes; preparedArt.delete(src); }
    }
    preparationQueue = [...wantedArt].filter(src => !preparedArt.has(src) && !preparingArt.has(src));
    pumpPreparation();
  }
  function pumpPreparation() {
    while (preparingArt.size < 2 && preparationQueue.length && preparationAllowed()) {
      const src = preparationQueue.shift();
      preparingArt.add(src);
      const img = new global.Image();
      img.decoding = "async";
      let settled = false;
      const finish = ok => {
        if (settled) return;
        settled = true;
        global.clearTimeout(deadline);
        img.onload = img.onerror = null;
        if (!ok) img.removeAttribute?.("src");
        preparingArt.delete(src);
        const bytes = img.naturalWidth * img.naturalHeight * 4;
        if (ok && bytes > 0 && wantedArt.has(src) && preparedBytes + bytes <= PREPARED_BYTE_LIMIT) {
          preparedArt.set(src, {img, bytes}); preparedBytes += bytes;
        }
        pumpPreparation();
      };
      const deadline = global.setTimeout(() => finish(false), 2500);
      img.onerror = () => finish(false);
      img.onload = () => {
        if (typeof img.decode === "function") img.decode().then(() => finish(true), () => finish(false));
        else finish(true);
      };
      img.src = src;
    }
  }
  function headingsFor(layer) {
    let plan = headingPlans.get(layer);
    if (!plan) {
      plan = Object.entries(GROUND_YAW).filter(([heading]) => layer.heads[heading]);
      headingPlans.set(layer, plan);
    }
    return plan;
  }
  // Numeric yaw remains continuous. Illustrated volume is sampled at 45°:
  // E, SE, S, SW, W, NW, N, NE. Never rotate an upright painting in screen Z.
  const frameFor = angle => ((Math.round(angle / (Math.PI / 4)) % 8) + 8) % 8;
  function idFor(model) {
    const id = model?.definition_id || model?.definitionId || model?.id;
    if (IDS.has(id)) return id;
    // An explicit, different definition must NOT inherit another module's art.
    if (model?.definition_id || model?.definitionId) return null;
    const name = model?.nameTr || model?.name_tr;
    return NAMES[name] || CANON_NAMES.get(name) || null;
  }
  const V3_IDS = new Set(["burst_cannon","shield_breaker","buffer_shield","last_bastion","cleanser","speed_relay"]);
  const url = name => (V3_IDS.has(name) ? "./assets/ui/modules-physical-v3/" : ATLAS_IDS.has(name) ? ROOT : "./assets/ui/modules-physical-v2/") + name + ".webp";
  const iconUrl = id => LAYERS?.[id]?.icon ? './'+LAYERS[id].icon : url(id);
  function image(doc, className, src) {
    const img = doc.createElement("img");
    img.className = className; img.alt = ""; img.draggable = false;
    img.setAttribute("aria-hidden", "true"); img.decoding = "async"; img.src = src;
    return img;
  }
  function markup(model) {
    const id = idFor(model);
    return id ? `<img class="module-emblem module-device-icon" data-module-art="${id}" src="${iconUrl(id)}" alt="" aria-hidden="true" draggable="false" decoding="async">` : null;
  }
  function mount(host, model, enemy = false) {
    const id = idFor(model);
    if (!id) return false;
    const layer=LAYERS?.[id] || null;
    return build(host, id, enemy, layer, layer?.socketFit || STAGE);
  }
  // Upright approved reactor painting for a deployed core (no heading).
  function mountCore(host, coreType, { destroyed=false } = {}) {
    const intact=LAYERS?.[coreType];
    if (!intact?.core) return false;
    // Same registered canvas and floor anchor; only the death/rebirth boundary
    // changes artwork. Never fade an intact reactor into a ghost silhouette.
    const layer=destroyed ? {...intact, destroyed:true, art:{...intact.art,
      src:`assets/ui/cores-wrecked-v1/${coreType}.webp`}} : intact;
    // Bounds are measured offline from opaque pixels, not the padded canvas.
    // Limit the painted silhouette, not its transparent square. Some height
    // above the socket is intentional; its footprint remains on that socket.
    const size=layer.bounds ? 1/Math.max(layer.bounds.width,layer.bounds.height) : 1;
    const frame={left:(1-size)/2,top:1-size,size};
    return build(host, coreType, false, layer, frame);
  }
  function build(host, id, enemy, layer, frame) {
    const doc = host.ownerDocument;
    const rig = doc.createElement("span");
    rig.className = "module-device-rig"; rig.dataset.device = id;
    const heading = enemy ? "se" : "ne";
    rig.dataset.yaw="continuous";
    rig.dataset.renderer=layer?"layers":ATLAS_IDS.has(id)?"views8":"static";
    if (layer?.core) rig.dataset.core="true";
    if (layer?.destroyed) rig.dataset.destroyed="true";
    const shadow=doc.createElement("span"); shadow.className="module-device-ground-shadow";
    rig.appendChild(shadow);
    const billboard=doc.createElement("span"); billboard.className="module-device-billboard";
    const window=doc.createElement("span"); window.className="module-view-window";
    let stage=null,head=null,foot=null;
    if(layer){
      stage=doc.createElement("span"); stage.className="module-layer-stage";
      boxStyle(stage,{left:frame.left,top:frame.top,size:frame.size});
      if(layer.kind==="layered"){
        if (layer.base) { const base=image(doc,"module-layer-base","./"+layer.base.src); boxStyle(base,layer.base); stage.appendChild(base); }
        head=doc.createElement("img"); head.className="module-layer-head"; head.alt=""; head.draggable=false;
        head.setAttribute("aria-hidden","true"); head.decoding="async"; stage.appendChild(head); // src set by the first pose
        if(layer.recoilSplit){
          head.classList.add('module-recoil-sled');
          foot=doc.createElement('img');foot.className='module-recoil-pedestal';foot.alt='';foot.draggable=false;
          foot.setAttribute('aria-hidden','true');foot.decoding='async';stage.appendChild(foot);
        }
      }else{
        const art=image(doc,"module-layer-art","./"+layer.art.src); boxStyle(art,layer.art); stage.appendChild(art);
        // Working core: coloured stone pulse over the painting (CSS, --core-accent from the card).
        if(layer.core && !layer.destroyed){ const pulse=doc.createElement("span"); pulse.className="module-core-pulse"; pulse.setAttribute("aria-hidden","true");
          pulse.style.left=`${layer.emitter.x*100}%`; pulse.style.top=`${layer.emitter.y*100}%`; stage.appendChild(pulse); }
      }
      window.appendChild(stage);
    }else window.appendChild(image(doc,ATLAS_IDS.has(id)?"module-view-atlas":"module-device-icon",ATLAS_IDS.has(id)?VIEW_ROOT+id+".webp":url(id)));
    billboard.appendChild(window);
    rig.appendChild(billboard);
    for (const point of ["tl","tr","br","bl"]) {
      const marker=doc.createElement("span"); marker.className="laser-plane-point"; marker.dataset.corner=point;
      marker.setAttribute("aria-hidden","true"); rig.appendChild(marker);
      const spriteMarker=doc.createElement("span"); spriteMarker.className="sprite-plane-point"; spriteMarker.dataset.corner=point;
      spriteMarker.setAttribute("aria-hidden","true"); billboard.appendChild(spriteMarker);
    }
    host.replaceChildren(rig);
    host.classList.add("has-module-device");
    views.set(host, { id, rig, window, layer, headings:layer?.kind === "layered" ? headingsFor(layer) : null,
      stage:frame, head, foot, headKey:"", angle:enemy ? Math.PI/4 : -Math.PI/4, pose:"", frame:-1 });
    pose(host, { heading, phase:"rest", disabled:false });
    return true;
  }
  function pose(host, { heading = "ne", angle, targetPoint, plane, phase = "rest", frame = 0, aimProgress = 1, disabled = false, charged = false }) {
    const view = views.get(host);
    if (!view) return false;
    if (!DIRECTIONS.has(heading)) heading = "ne";
    if (IDS.has(view.id)) {
      const geometry=global.GridshardLaserAim;
      if (geometry && plane && (targetPoint || Number.isFinite(angle))) {
        const pivot=geometry.project(plane,geometry.PIVOT);
        const target=targetPoint || {x:pivot.x+Math.cos(angle)*1000,y:pivot.y+Math.sin(angle)*1000};
        const aimed=geometry.aim(plane,target,view.angle);
        if (aimed) {
          if (phase === "aim") {
            if (view.lastPhase !== "aim") view.turnStart=view.angle;
            const progress=Math.max(0,Math.min(1,Number.isFinite(aimProgress)?aimProgress:1));
            view.angle=view.turnStart+(geometry.nearestAngle(view.turnStart,aimed.angle)-view.turnStart)*progress;
          } else view.angle=aimed.angle;
        }
      }
      view.lastPhase=phase;
      if (view.layer?.kind === "layered") applyLayer(view, phase, charged && !disabled);
      const yawFrame=frameFor(view.angle);
      if (view.frame !== yawFrame) {
        if (!view.layer) {
          view.window.style?.setProperty("--view-x",`${-(yawFrame % 4)*100}%`);
          view.window.style?.setProperty("--view-y",`${-Math.floor(yawFrame / 4)*100}%`);
        }
        view.rig.dataset.view=String(yawFrame); view.frame=yawFrame;
        global.GridshardModuleVfx?.syncArt?.(view.rig);
      }
      const key=`${view.angle}:${phase}:${frame}:${Boolean(disabled)}`;
      if (view.pose === key) return true;
      view.pose=key;
      if (view.rig.dataset.phase!==phase) view.rig.dataset.phase=phase;
      if (view.rig.dataset.frame!==String(frame)) view.rig.dataset.frame=String(frame);
      if (view.rig.dataset.disabled!==String(Boolean(disabled))) view.rig.dataset.disabled=String(Boolean(disabled));
      return true;
    }
    return true;
  }
  function applyLayer(view, phase, charged) {
    const a=view.angle;
    // Repair/Cooler have painted working poses; missing directions keep the rest pose.
    let heading=null, bestDelta=Infinity;
    for (const [h,yaw] of view.headings) {
      const delta=Math.abs(wrap(a-yaw));
      if (delta < bestDelta) { heading=h; bestDelta=delta; }
    }
    if (!heading) return;
    const current=view.rig.dataset.heading;
    if (current && current !== heading && view.layer.heads[current] && Math.abs(wrap(a-GROUND_YAW[current])) <= bestDelta+KEEP_HEADING) heading=current;
    const suffix = charged ? "-ready" : phase === "work" ? "-work" : "";
    const key = view.layer.heads[heading + suffix] ? heading + suffix : heading;
    if (view.headKey !== key) {
      const part=view.layer.heads[key];
      boxStyle(view.head,part);
      view.head.src="./"+part.src;
      if(view.foot){boxStyle(view.foot,part);view.foot.src=view.head.src;}
      view.headKey=key; view.rig.dataset.heading=heading; view.rig.dataset.headPose=key;
      const yaw=GROUND_YAW[heading];
      const recoil=view.layer.recoilSplit ? 2 : 1;
      view.rig.style?.setProperty?.("--layer-recoil-x",`${Math.round(-Math.cos(yaw)*40*recoil)/10}%`);
      view.rig.style?.setProperty?.("--layer-recoil-y",`${Math.round(-Math.sin(yaw)*20*recoil)/10}%`);
      // No per-device squash timer on a heading change. A 70ms squeeze on
      // every painted view switch made a steady aim look like dropped frames.
    }
  }
  // Window-normalised muzzle/outlet of the CURRENT painting (rotated with the
  // head's lean), or null when this device is not a layered painting.
  function emitter(host) {
    const view=views.get(host);
    if (!view?.layer || view.layer.destroyed) return null;
    let p=view.layer.emitter;
    if (view.layer.kind === "layered") {
      const part=view.layer.heads[view.headKey];
      if (!part) return null;
      p=part.emitter;
    }
    const st=view.stage||STAGE;
    return { x:st.left+p.x*st.size, y:st.top+p.y*st.size };
  }
  function pair(host) {
    const view=views.get(host);
    const st=view?.stage||STAGE;
    return view?.layer?.pair ? view.layer.pair.map(p=>({ x:st.left+p.x*st.size, y:st.top+p.y*st.size })) : null;
  }
  function aimDevice(host, matrix, target) {
    const view=views.get(host), geometry=global.GridshardLaserAim;
    if (!view || !IDS.has(view.id) || !geometry) return null;
    const aimed=geometry.aim(matrix,target,view.angle);
    if (!aimed) return null;
    pose(host,{plane:matrix,targetPoint:target,phase:"work"});
    // A sprite's painted nozzle is not the end of a flat .9-radius rotor.
    // Resolve its registered per-view point on the camera-facing image plane.
    const registration=global.GridshardModuleViewData?.[view.id], layered=emitter(host);
    if (matrix.sprite && layered) aimed.muzzle=geometry.project(matrix.sprite,layered) || aimed.muzzle;
    else if (matrix.sprite && registration?.emitters?.[view.frame]) {
      aimed.muzzle=geometry.project(matrix.sprite,registration.emitters[view.frame]) || aimed.muzzle;
    }
    return aimed;
  }
  const aimLaser=(host,matrix,target)=>views.get(host)?.id === "laser" ? aimDevice(host,matrix,target) : null;
  global.GridshardModuleDeviceArt = Object.freeze({ idFor, markup, mount, pose, aimDevice, aimLaser, frameFor, emitter, pair, mountCore, prepareBattleArt, stage:STAGE, coreStage:CORE_STAGE, groundYaw:GROUND_YAW });
  if (typeof module !== "undefined" && module.exports) module.exports = global.GridshardModuleDeviceArt;
})(globalThis);
