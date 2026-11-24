const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

class FakeAudio {
  constructor(src) {
    this.src = src;
    this.paused = true;
    this.currentTime = 0;
    this.volume = 0;
  }
  play() {
    this.paused = false;
    return Promise.resolve();
  }
  pause() { this.paused = true; }
}

class FakeEvents {
  constructor() { this.listeners = new Map(); }
  addEventListener(name, handler) {
    if (!this.listeners.has(name)) this.listeners.set(name, new Set());
    this.listeners.get(name).add(handler);
  }
  removeEventListener(name, handler) { this.listeners.get(name)?.delete(handler); }
  dispatch(name, value) { for (const handler of this.listeners.get(name) || []) handler(value); }
}

global.Audio = FakeAudio;
require("../src/gridshard-audio.js");

test("Capacitor game starts with both system bars hidden and uses the full viewport", () => {
  const root = path.resolve(__dirname, "../..");
  const config = require(path.join(root, "capacitor.config.js"));
  const html = fs.readFileSync(path.join(root, "client/index.html"), "utf8");
  const app = fs.readFileSync(path.join(root, "client/src/app.js"), "utf8");
  assert.equal(config.plugins.SystemBars.hidden, true);
  assert.match(html, /viewport-fit=cover/);
  assert.match(app, /systemBars\.hide\(\)/);
});

const flushLifecycle=()=>new Promise(resolve=>setImmediate(resolve));
function lifecycleSetup(plugin,native=true){
  const director=new global.GridshardAudioDirector(),doc=new FakeEvents(),win=new FakeEvents();
  doc.hidden=false;win.Capacitor={isNativePlatform:()=>native};
  director.bindAppLifecycle(doc,win,plugin);director.previewMusic('menu');
  return {director,doc,win};
}

test('native inactive state stops audio while WebView remains visible and late focus cannot resume it',async()=>{
  let changed;
  const plugin={addListener:(_event,listener)=>{changed=listener;return Promise.resolve({remove(){}});},getState:async()=>({isActive:false})};
  const {director,doc,win}=lifecycleSetup(plugin);
  await flushLifecycle();assert.equal(doc.hidden,false);assert.equal(director.currentTrack,null);
  assert.equal(director.triggerCue('laser_fire').played,false);
  win.dispatch('focus');win.dispatch('pageshow');doc.dispatch('visibilitychange');
  assert.equal(director.currentTrack,null);
  changed({isActive:true});assert.equal(director.currentTrack.paused,false);
  director.unbindAppLifecycle();director.setAppActive(false);
});

test('a stale async native snapshot cannot override a newer background event',async()=>{
  let changed,resolveState;
  const plugin={addListener:(_event,listener)=>{changed=listener;return Promise.resolve({remove(){}});},
    getState:()=>new Promise(resolve=>resolveState=resolve)};
  const {director}=lifecycleSetup(plugin);await flushLifecycle();
  changed({isActive:false});resolveState({isActive:true});await flushLifecycle();
  assert.equal(director.currentTrack,null);changed({isActive:true});
  assert.equal(director.currentTrack.paused,false);
  director.unbindAppLifecycle();director.setAppActive(false);
});

test('unbind removes a late native registration and discards its queued events',async()=>{
  let changed,registered,removals=0;
  const plugin={addListener:(_event,listener)=>{changed=listener;return new Promise(resolve=>registered=resolve);}};
  const {director}=lifecycleSetup(plugin),track=director.currentTrack;
  director.unbindAppLifecycle();registered({remove(){removals++;}});await flushLifecycle();
  changed({isActive:false});assert.equal(removals,1);assert.equal(director.currentTrack,track);
  assert.equal(track.paused,false);director.setAppActive(false);
});

test('an event during native registration takes precedence over the initial state query',async()=>{
  let changed,registered,queries=0;
  const plugin={addListener:(_event,listener)=>{changed=listener;return new Promise(resolve=>registered=resolve);},
    getState:async()=>{queries++;return {isActive:true};}};
  const {director}=lifecycleSetup(plugin);changed({isActive:false});
  registered({remove(){}});await flushLifecycle();
  assert.equal(queries,0);assert.equal(director.currentTrack,null);
  changed({isActive:true});assert.equal(director.currentTrack.paused,false);
  director.unbindAppLifecycle();director.setAppActive(false);
});

test('unavailable native App listener preserves blur/focus fallback without unhandled rejection',async()=>{
  const {director,win}=lifecycleSetup({addListener:()=>Promise.reject(Error('bridge unavailable'))});
  await flushLifecycle();win.dispatch('blur');assert.equal(director.currentTrack,null);
  win.dispatch('focus');assert.equal(director.currentTrack.paused,false);
  director.unbindAppLifecycle();director.setAppActive(false);
});

test('web binding does not call a native App bridge',async()=>{
  let calls=0;const {director,doc}=lifecycleSetup({addListener(){calls++;throw Error('native-only');}},false);
  await flushLifecycle();assert.equal(calls,0);doc.hidden=true;doc.dispatch('visibilitychange');
  assert.equal(director.currentTrack,null);director.unbindAppLifecycle();
});

test("native background stops music and effects; foreground restarts current state", async () => {
  const director = new global.GridshardAudioDirector();
  const doc = new FakeEvents();
  const win = new FakeEvents();
  doc.hidden = false;
  win.Capacitor = {isNativePlatform: () => true};
  assert.equal(director.bindAppLifecycle(doc, win), true);

  director.previewMusic("menu");
  const first = director.currentTrack;
  assert.equal(first.paused, false);
  director.triggerCue("laser_fire");
  await Promise.resolve();
  assert.ok([...director._activeSfx].some((audio) => !audio.paused));

  win.dispatch("blur");
  assert.equal(first.paused, true);
  assert.equal(director.currentTrack, null);
  assert.equal(director._activeSfx.size, 0);
  assert.equal(director.triggerCue("laser_fire").played, false);

  win.dispatch("focus");
  assert.notEqual(director.currentTrack, first);
  assert.equal(director.currentTrack.paused, false);

  doc.hidden = true;
  doc.dispatch("visibilitychange");
  assert.equal(director.currentTrack, null);
  doc.hidden = false;
  doc.dispatch("visibilitychange");
  assert.equal(director.currentTrack.paused, false);

  director.unbindAppLifecycle();
  director.setAppActive(false);
});
