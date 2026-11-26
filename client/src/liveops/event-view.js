(function(root){
  "use strict";
  // Each operation is bound to the signed player's current view owner.
  root.createDailyChallengeView = function(host, {playerId, request, onLab}) {
    const field = key => host.querySelector(`[data-challenge="${key}"]`);
    const en = () => document.documentElement.lang.startsWith("en");
    const text = (turkish, english) => en() ? english : turkish;
    let state = null, timer, busy = false, generation = 0;
    let clockOffset = 0;
    const remainingMs = run => Date.parse(run.expires_at) - Date.now() - clockOffset;
    const syncClock = value => { if (value?.server_now) clockOffset = Date.parse(value.server_now) - Date.now(); };

    function draw() {
      clearTimeout(timer);
      host.hidden = !state;
      if (!state) return;
      const run = state.run;
      const remaining = run ? Math.max(0, remainingMs(run)) : 0;
      const active = run?.status === "active" && remaining > 0;
      const problem = active ? run : state.problem || run;
      field("heading").textContent = text("Günlük Devre Deneyi", "Daily Circuit Challenge");
      field("journal-title").textContent = text("Keşif Günlüğü", "Discovery Journal");
      field("lab").textContent = text("Ödülsüz deste dene", "Practice deck without rewards");
      field("title").textContent = problem ? (en() ? problem.title_en : problem.title_tr) : text("Yeni deney bekleniyor", "Waiting for the next challenge");
      field("objective").textContent = problem ? (en() ? problem.objective_en : problem.objective_tr) : "";
      field("reward").textContent = problem ? text(`İlk başarı · ${problem.reward.circuit_credits} Devre Kredisi + ${problem.reward.flux_shards} Akı`,
        `First success · ${problem.reward.circuit_credits} Circuit Credits + ${problem.reward.flux_shards} Flux`) : "";
      field("status").textContent = state.error || (active ? text(`Kalan süre ${Math.ceil(remaining / 1000)} sn`, `${Math.ceil(remaining / 1000)}s left`)
        : run?.status === "solved" ? (run.first_success ? text("İlk başarı ödülü cüzdana eklendi.", "First success reward added to your wallet.") : text("Tekrar tamamlandı.", "Replay completed."))
          : run?.status === "failed" ? text("Hedef tamamlanmadı.", "Objective incomplete.")
            : run?.status === "expired" || run?.status === "active" ? text("Süre doldu.", "Time expired.") : "");

      const actions = field("actions");
      actions.replaceChildren();
      const button = (label, action) => {
        const node = document.createElement("button");
        node.type = "button";
        node.className = "event-register-button";
        node.textContent = label;
        node.disabled = busy;
        node.addEventListener("click", action);
        actions.appendChild(node);
      };
      if (active) {
        for (const id of run.deck) {
          const module = root.GRIDSHARD_CANON_MODULES?.find(item => item.id === id);
          const label = (en() ? module?.name_en || root.GridshardI18n?.translateText(module?.name_tr || id, "en") : module?.name_tr) || id;
          button(label, () => act(`/${run.id}/resolve`, {definition_id:id}));
        }
        button(text("İptal", "Cancel"), () => act(`/${run.id}/cancel`));
      } else if (state.available) {
        button(run ? text("Tekrar dene", "Try again") : text("Deneyi başlat", "Start challenge"), () => act("/start"));
      }
      const list = field("journal");
      list.replaceChildren(...state.journal.map(item => {
        const line = document.createElement("li");
        line.textContent = `${item.day} · ${(item.best_ms / 1000).toLocaleString(en() ? "en-US" : "tr-TR")} ${text("sn", "s")}`;
        return line;
      }));
      if (active && !busy) updateTimer(run);
    }

    function updateTimer(run) {
      timer = setTimeout(() => {
        const remaining = remainingMs(run);
        if (remaining <= 0) draw();
        else {
          field("status").textContent = text(`Kalan süre ${Math.ceil(remaining / 1000)} sn`, `${Math.ceil(remaining / 1000)}s left`);
          updateTimer(run);
        }
      }, 400);
    }

    const path = owner => `/profile/${encodeURIComponent(owner)}/daily-challenge`;

    async function refresh() {
      const owner = playerId(), ticket = ++generation;
      if (!owner) { state = null; draw(); return; }
      try {
        const value = await request(path(owner));
        if (ticket !== generation || owner !== playerId()) return;
        state = value;
        syncClock(value);
      } catch {
        if (ticket !== generation || owner !== playerId()) return;
        state = null;
      }
      draw();
    }

    async function act(action, body) {
      if (busy) return;
      const owner = playerId();
      ++generation;
      busy = true;
      state.error = "";
      draw();
      try {
        const run = await request(path(owner) + action, {method:"POST", ...(body ? {
          headers:{"content-type":"application/json"}, body:JSON.stringify(body),
        } : {})});
        if (owner !== playerId()) return;
        state.run = run;
        syncClock(run);
        if (run.status === "solved") await refresh();
      } catch (error) {
        if (owner === playerId()) state.error = error.message;
      } finally {
        busy = false;
        draw();
      }
    }

    field("lab").addEventListener("click", onLab);
    return {refresh};
  };
})(globalThis);
