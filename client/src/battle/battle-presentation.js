(function (global) {
  "use strict";

  // Coalesce transport updates into one presentation. A stalled frame may
  // delay particles, but must not block the authoritative board and clock.
  const IMPORTANT_EVENTS = new Set([
    "command_rejected", "inactivity_warning", "player_inactive",
    "battle_forfeited",
  ]);
  // Rare events that explain a visible state change; they keep the long age
  // window. Everything else is routine combat feedback: after a stall (slow
  // frame, network hiccup, return from background) only its newest part is
  // shown, so a late batch never plays back as a pile of effects.
  const DECISIVE_EVENTS = new Set([
    "module_destroyed",
    "core_power_ready", "core_power_activated", "core_power_used",
    "battle_emoji",
  ]);
  const BATTLE_PRESENTATION_STALL_MS = 250;
  // Live snapshots are sent about once a second. A larger jump means the
  // board missed intermediate states and should reconcile without old effects.
  const BATTLE_SNAPSHOT_GAP_MS = 2500;

  class GridshardBattlePresentationQueue {
    static missedSnapshots(previousElapsed, elapsed) {
      return previousElapsed != null && elapsed - previousElapsed > BATTLE_SNAPSHOT_GAP_MS;
    }
    static isNotice(event) {
      return IMPORTANT_EVENTS.has(event.type);
    }
    constructor({
      requestFrame, cancelFrame, present, rememberEvents = () => {},
      setTimer = () => null, clearTimer = () => {}, now = () => performance.now(),
      canAnimate = () => true,
      maxEffects = 80, maxAgeMs = 1200, routineMaxAgeMs = 500, maxRoutinePerFrame = 36,
      // Event types the presenter draws nothing for; they must not use up the
      // effect budgets (about a third of a dense battle's events).
      ignoredTypes = [],
    }) {
      Object.assign(this, {
        requestFrame, cancelFrame, present, rememberEvents,
        setTimer, clearTimer, now, canAnimate,
        maxEffects, maxAgeMs, routineMaxAgeMs, maxRoutinePerFrame,
      });
      this.ignoredTypes = new Set(ignoredTypes);
      this.reset();
    }
    reset() {
      this.cancelWakeup();
      this.sessionId = null;
      this.snapshot = null;
      this.lastSnapshotElapsed = null;
      this.snapshotChanged = false;
      this.destructionsChanged = false;
      this.stateOnly = false;
      this.effects = [];
      this.important = new Map();
      this.droppedEffects = 0;
    }
    cancelWakeup() {
      if (this.frame != null) this.cancelFrame(this.frame);
      if (this.timer != null) this.clearTimer(this.timer);
      this.frame = this.timer = null;
      this.queuedAt = null;
    }
    // Drops the queued particles but keeps the newest state, e.g. when the
    // page was hidden and nothing of the backlog should be replayed.
    discardEffects() {
      this.droppedEffects += this.effects.length;
      this.effects = [];
      this.stateOnly = true;
    }
    push(message, result = {}) {
      if (!["snapshot", "events", "reconnect_state"].includes(message?.type)) return false;
      const payload = message.payload || {};
      // A delayed reconnect snapshot can be stale while its event page still
      // contains new events. Keep those events, but never roll state back.
      const snapshot = result.ignored ? null : message.type === "snapshot" ? payload : payload.snapshot;
      const events = result.events || [];
      if (!snapshot?.players && !events.length) return false;
      if (snapshot?.session_id && snapshot.session_id !== this.sessionId) {
        this.reset();
        this.sessionId = snapshot.session_id;
      }
      if (snapshot?.players) {
        this.snapshot = snapshot;
        this.snapshotChanged = true;
      }
      this.destructionsChanged = this.rememberEvents(events) === true || this.destructionsChanged;
      if (message.type === "reconnect_state") this.discardEffects();
      for (const event of events) {
        if (GridshardBattlePresentationQueue.isNotice(event)) this.important.set(`${event.type}:${event.data?.player_id || ""}`, event);
        else if (!this.ignoredTypes.has(event.type)) this.effects.push(event);
      }
      if (this.effects.length > this.maxEffects) {
        this.droppedEffects += this.effects.length - this.maxEffects;
        this.effects.splice(0, this.effects.length - this.maxEffects);
      }
      if (this.frame == null) {
        this.queuedAt = this.now();
        this.frame = this.requestFrame(() => this.flush());
      }
      if (this.timer == null && this.canAnimate()) {
        this.timer = this.setTimer(() => {
          this.timer = null;
          if (this.canAnimate()) this.flush({ stateOnly:true });
        }, BATTLE_PRESENTATION_STALL_MS);
      }
      return true;
    }
    flush({ stateOnly = false } = {}) {
      const delayed = this.queuedAt !== null && this.now() - this.queuedAt >= BATTLE_PRESENTATION_STALL_MS;
      this.cancelWakeup();
      const snapshot = this.snapshot;
      const elapsed = Number(snapshot?.elapsed_ms || 0);
      const skippedSnapshots = GridshardBattlePresentationQueue.missedSnapshots(this.lastSnapshotElapsed, elapsed);
      const suppressEffects = stateOnly || this.stateOnly || delayed || skippedSnapshots || !this.canAnimate();
      if (suppressEffects) this.discardEffects();
      // Snapshots arrive about once a second and events every tick, so the
      // newest battle time is the later of the two.
      let latest = elapsed;
      for (const event of this.effects) latest = Math.max(latest, Number(event.at_ms || 0));
      const decisiveCutoff = latest - this.maxAgeMs;
      const routineCutoff = latest - this.routineMaxAgeMs;
      let effects = this.effects.filter(event => (
        Number(event.at_ms || 0) >= (DECISIVE_EVENTS.has(event.type) ? decisiveCutoff : routineCutoff)
      ));
      let routineExcess = effects.reduce((count, event) => count + (DECISIVE_EVENTS.has(event.type) ? 0 : 1), 0)
        - this.maxRoutinePerFrame;
      if (routineExcess > 0) {
        // Events are queued in arrival order: the oldest routine ones go first.
        effects = effects.filter(event => DECISIVE_EVENTS.has(event.type) || routineExcess-- <= 0);
      }
      this.droppedEffects += this.effects.length - effects.length;
      const events = [...this.important.values(), ...effects].sort((a, b) => Number(a.at_ms || 0) - Number(b.at_ms || 0));
      const snapshotChanged = this.snapshotChanged;
      const destructionsChanged = this.destructionsChanged;
      this.effects = [];
      this.important.clear();
      this.snapshotChanged = false;
      this.destructionsChanged = false;
      this.stateOnly = false;
      if (snapshot && (snapshotChanged || destructionsChanged || events.length || suppressEffects)) {
        this.lastSnapshotElapsed = elapsed;
        this.present({ snapshot, events, snapshotChanged, destructionsChanged, suppressEffects });
      }
    }
  }

  class GridshardBattleVfxQueue {
    constructor({
      receive, attack, beforeFlush, hidden,
      defer = run => typeof queueMicrotask === "function" ? queueMicrotask(run) : Promise.resolve().then(run),
    }) {
      Object.assign(this, { receive, attack, beforeFlush, hidden, defer });
      this.reset();
    }
    reset() {
      this.pending = null;
    }
    push(events, snapshot) {
      if (this.pending) {
        for (const event of events || []) this.pending.events.push(event);
        this.pending.snapshot = snapshot;
        return;
      }
      const batch = { events: [...(events || [])], snapshot, attacks: [] };
      this.pending = batch;
      this.defer(() => {
        if (this.pending !== batch) return;
        this.pending = null;
        if (this.hidden()) return;
        this.beforeFlush();
        this.receive(batch.events, batch.snapshot);
        for (const args of batch.attacks) this.attack(...args);
      });
    }
    queueAttack(...args) {
      if (!this.pending) return false;
      this.pending.attacks.push(args);
      return true;
    }
  }

  global.GridshardBattlePresentationQueue = GridshardBattlePresentationQueue;
  global.GridshardBattleVfxQueue = GridshardBattleVfxQueue;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { GridshardBattlePresentationQueue, GridshardBattleVfxQueue };
  }
})(typeof window !== "undefined" ? window : globalThis);
