(function(root){
  "use strict";
  const shieldSceneArt = {
    shield_breaker: "./assets/ui/modules-physical-v3/shield_breaker.webp",
    laser: "./assets/ui/modules-physical-v1/laser.webp",
    shield: "./assets/ui/modules-physical-v1/shield.webp",
    armor: "./assets/ui/modules-physical-v1/armor.webp",
    repair: "./assets/ui/modules-physical-v1/repair.webp",
    amplifier: "./assets/ui/modules-physical-v1/amplifier.webp",
  };
  // Each operation is bound to the signed player's current view owner.
  root.createDailyChallengeView = function(host, {playerId, request, onLab}) {
    const field = key => host.querySelector(`[data-challenge="${key}"]`);
    const en = () => document.documentElement.lang.startsWith("en");
    const text = (turkish, english) => en() ? english : turkish;
    let state = null, timer, pendingAction = null, generation = 0;
    let clockOffset = 0;
    const remainingMs = run => Date.parse(run.expires_at) - Date.now() - clockOffset;
    const syncClock = value => { if (value?.server_now) clockOffset = Date.parse(value.server_now) - Date.now(); };
    const activeStatus = remaining => {
      const seconds = Math.ceil(remaining / 1000);
      return text(`Açılış modülünü seç · Kalan süre ${seconds} sn`, `Choose an opening module · ${seconds}s left`);
    };

    function statusMessage(run, active, remaining, problem) {
      if (pendingAction?.owner === playerId()) {
        const action = pendingAction.path;
        if (action === "/start") return text("Deney başlatılıyor…", "Starting challenge…");
        if (action.endsWith("/resolve")) return text("Hamle değerlendiriliyor…", "Checking your move…");
        return text("Deney iptal ediliyor…", "Cancelling challenge…");
      }
      if (state.error) return state.error;
      if (active) return activeStatus(remaining);
      if (run?.status === "solved") {
        const result = run.result?.hp_damage > 0
          ? text(`Kalkan kırıldı ve ${run.result.hp_damage} CAN hasarı verildi. `,
                 `Shield broken, ${run.result.hp_damage} HP damage dealt. `) : "";
        return result + (run.first_success ? text("İlk başarı ödülü cüzdana eklendi.", "First success reward added to your wallet.")
          : text("Tekrar tamamlandı.", "Replay completed."));
      }
      if (run?.status === "failed") return text("Hedef tamamlanmadı. Tekrar deneyip farklı bir modül seçebilirsin.", "Objective incomplete. Try again with a different module.");
      if (["expired", "active"].includes(run?.status)) return text("Süre doldu.", "Time expired.");
      return problem && state.available ? text("Başlatınca bu kartta açılış modülünü seçeceksin.", "After starting, choose an opening module on this card.") : "";
    }

    function moduleName(id) {
      const module = root.GRIDSHARD_CANON_MODULES?.find(item => item.id === id);
      return (en() ? module?.name_en || root.GridshardI18n?.translateText(module?.name_tr || id, "en") : module?.name_tr) || id;
    }

    function drawShieldScene(problem, run) {
      const scene = problem?.shield_scene;
      const panel = field("shield-scene");
      panel.hidden = !scene;
      if (!scene) return;
      const attempt = run?.problem_id === problem.problem_id ? run : null;
      const selected = pendingAction?.owner === playerId() ? pendingAction?.definitionId : null;
      const card = selected || attempt?.opening_card;
      const shot = attempt?.result?.shot;
      const art = field("attacker-art");
      if (shieldSceneArt[card]) art.setAttribute("src", shieldSceneArt[card]);
      else art.removeAttribute("src");
      field("attacker-name").textContent = card ? moduleName(card) : text("Senin modülün", "Your module");
      field("target-name").textContent = text("Hedef Kalkan", "Target Shield");
      field("shield-label").textContent = text("Kalkan", "Barrier");
      field("hp-label").textContent = text("CAN", "HP");
      panel.dataset.phase = shot ? "hit" : "ready";
      panel.dataset.broken = String(shot?.shield_after === 0);

      const meter = (key, max, before, after) => {
        field(`${key}-value`).textContent = after === undefined ? max : `${before} → ${after}`;
        field(`${key}-fill`).style.width = `${100 * (after ?? max) / max}%`;
      };
      meter("shield", scene.shield_hp, shot?.shield_before, shot?.shield_after);
      meter("hp", scene.target_hp, shot?.hp_before, shot?.hp_after);

      const detail = field("shot-detail");
      const parts = [];
      if (shot?.shield_stripped) parts.push(text(
        `Kalkan Kırıcı periyodik bloğu aştı ve ${shot.shield_stripped} kalkan puanı söktü.`,
        `Shield Breaker bypassed the periodic block and stripped ${shot.shield_stripped} barrier points.`));
      if (shot?.damage_blocked) parts.push(text(
        `Periyodik blok ${shot.damage_blocked} hasarı kesti.`,
        `The periodic block stopped ${shot.damage_blocked} damage.`));
      if (shot?.shield_absorbed) parts.push(text(
        `Kalkan ${shot.shield_absorbed} hasarı emdi.`,
        `The barrier absorbed ${shot.shield_absorbed} damage.`));
      if (!shot && attempt?.status === "failed") parts.push(text(
        "Seçtiğin modül hedefe atış yapmadı.", "The selected module did not fire at the target."));
      detail.textContent = parts.join(" ");
      detail.hidden = !parts.length;
    }

    function draw() {
      clearTimeout(timer);
      host.hidden = !state;
      if (!state) return;
      const run = state.run;
      const remaining = run ? Math.max(0, remainingMs(run)) : 0;
      const active = run?.status === "active" && remaining > 0;
      const problem = active ? run : state.problem || run;
      const busy = pendingAction !== null;
      field("heading").textContent = text("Günlük Devre Deneyi", "Daily Circuit Challenge");
      field("journal-title").textContent = text("Keşif Günlüğü", "Discovery Journal");
      field("lab").textContent = text("Ödülsüz deste dene", "Practice deck without rewards");
      field("title").textContent = problem ? (en() ? problem.title_en : problem.title_tr) : text("Yeni deney bekleniyor", "Waiting for the next challenge");
      field("objective").textContent = problem ? (en() ? problem.objective_en : problem.objective_tr) : "";
      field("reward").textContent = problem ? text(`İlk başarı · ${problem.reward.circuit_credits} Devre Kredisi + ${problem.reward.flux_shards} Akı`,
        `First success · ${problem.reward.circuit_credits} Circuit Credits + ${problem.reward.flux_shards} Flux`) : "";
      field("status").textContent = statusMessage(run, active, remaining, problem);
      drawShieldScene(state.problem?.problem_id === problem?.problem_id ? state.problem : problem, run);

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
          button(moduleName(id), () => act(`/${run.id}/resolve`, {definition_id:id}));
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
          field("status").textContent = activeStatus(remaining);
          updateTimer(run);
        }
      }, 400);
    }

    const path = owner => `/profile/${encodeURIComponent(owner)}/daily-challenge`;

    async function refresh({retainOnError = false} = {}) {
      const owner = playerId();
      if (pendingAction && pendingAction.owner === owner) return;
      const ticket = ++generation;
      if (!owner) { state = null; draw(); return; }
      try {
        const value = await request(path(owner));
        if (ticket !== generation || owner !== playerId()) return;
        state = value;
        syncClock(value);
      } catch {
        if (ticket !== generation || owner !== playerId()) return;
        if (!retainOnError) state = null;
      }
      draw();
    }

    async function act(action, body) {
      const owner = playerId();
      if (!owner || !state || pendingAction) return;
      const ticket = ++generation;
      pendingAction = {owner, path:action, definitionId:body?.definition_id};
      let solved = false;
      state.error = "";
      draw();
      try {
        const run = await request(path(owner) + action, {method:"POST", ...(body ? {
          headers:{"content-type":"application/json"}, body:JSON.stringify(body),
        } : {})});
        if (owner !== playerId() || ticket !== generation) return;
        state.run = run;
        syncClock(run);
        solved = run.status === "solved";
      } catch (error) {
        if (owner === playerId() && ticket === generation) state.error = error.message;
      } finally {
        pendingAction = null;
        draw();
        if (action === "/start" && ticket === generation && state?.run?.status === "active") {
          field("actions").scrollIntoView({block:"nearest"});
        }
        if (action.endsWith("/resolve") && ticket === generation && !field("shield-scene").hidden) {
          field("shield-scene").scrollIntoView({block:"nearest"});
        }
      }
      if (solved) void refresh({retainOnError:true});
    }

    field("lab").addEventListener("click", onLab);
    return {refresh};
  };
})(globalThis);
