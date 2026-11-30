(function(root) {
  "use strict";
  root.createS3ActivityView = function(host, {playerId, request, onMatch}) {
    const field = key => host.querySelector('[data-activity="' + key + '"]');
    const text = (tr, en) => document.documentElement.lang.startsWith("en") ? en : tr;
    let generation = 0;

    async function refresh() {
      const owner = playerId();
      const ticket = ++generation;
      if (!owner) {
        host.hidden = true;
        return;
      }
      const state = await request('/profile/' + encodeURIComponent(owner) + '/s3-activities').catch(() => null);
      if (ticket !== generation || owner !== playerId()) return;
      host.hidden = !state;
      if (!state) return;

      const event = state.random_deck;
      field("event").hidden = !event;
      field("lab").textContent = text("Ödülsüz deste dene", "Practice deck without rewards");
      if (!event) return;
      field("title").textContent = text("Rastgele Deste", "Random Deck");
      field("description").textContent = text(
        "Dengeli bir rastgele desteyle AI rakibinin çekirdeğini yık. Modüller eşit seviyede, giriş ücretsiz.",
        "Destroy the AI core with a balanced random deck. Modules are level-matched and entry is free."
      );
      const {circuit_credits: credits, flux_shards: flux} = event.reward;
      field("reward").textContent = event.rewarded
        ? text("Bugünün galibiyet ödülü alındı.", "Today's win reward has been earned.")
        : text("İlk galibiyet · " + credits + " Devre Kredisi ve " + flux + " Akı",
               "First win · " + credits + " Circuit Credits and " + flux + " Flux");
      field("start").textContent = text("Rastgele desteyle savaş", "Battle with a random deck");
    }

    field("start").addEventListener("click", () => onMatch(true));
    field("lab").addEventListener("click", () => onMatch(false));
    return {refresh};
  };

  root.createExpeditionView = function(host, {playerId, request, onBattle, onReward}) {
    const field = key => host.querySelector(`[data-expedition="${key}"]`);
    const isEnglish = () => document.documentElement.lang.startsWith("en");
    const text = (tr, en) => isEnglish() ? en : tr;
    const path = owner => `/profile/${encodeURIComponent(owner)}/expedition`;
    let generation = 0;
    let state = null;
    let pendingOwner = null;
    let error = "";
    let selectedOption = null;

    function actionButton(parent, label, action, disabled = false) {
      const node = document.createElement("button");
      node.type = "button";
      node.className = "event-register-button";
      node.disabled = disabled || pendingOwner !== null;
      node.textContent = label;
      node.addEventListener("click", action);
      parent.append(node);
      return node;
    }

    function drawRewards() {
      const host = field("rewards");
      const rewards = state.rewards || [];
      host.hidden = !rewards.length;
      host.replaceChildren();
      const titles = {
        core_vault: text("İlk final ödülü", "First final reward"),
        core_vault_repeat: text("Tekrar finali ödülü", "Repeat final reward"),
        relay_cache: text("Röle İkmali ödülü", "Relay Cache reward"),
      };
      host.setAttribute("aria-label", text("Sefer ödülleri", "Expedition rewards"));
      const claim = (reward, option_id = null) => update(`/rewards/${encodeURIComponent(reward.node_id)}`, {option_id});
      for (const reward of rewards) {
        const section = document.createElement("div");
        const heading = document.createElement("h3");
        heading.textContent = titles[reward.node_id];
        section.append(heading);
        const optionLabel = option => {
          const name = isEnglish() ? option.name_en : option.name_tr;
          const amount = option.contents.module_shards;
          return text(`${name} · ${amount} parça`, `${name} · ${amount} shards`);
        };
        const creditLabel = amount => text(`${amount} Devre Kredisi`, `${amount} Circuit Credits`);
        if (reward.status === "claimed") {
          const detail = document.createElement("p");
          const option = reward.options?.find(value => value.option_id === reward.receipt.option_id);
          const delivered = option ? optionLabel(option) : creditLabel(reward.receipt.rewards.circuit_credits);
          detail.textContent = text(`Alındı · ${delivered}`, `Claimed · ${delivered}`);
          section.append(detail);
        } else if (reward.options) {
          const options = document.createElement("div");
          options.className = "expedition-reward-options";
          for (const option of reward.options) {
            const node = actionButton(options, optionLabel(option), () => {
              selectedOption = option.option_id;
              for (const choice of options.children) choice.setAttribute("aria-pressed", String(choice === node));
              confirm.disabled = false;
            });
            node.className = "expedition-reward-option";
            node.setAttribute("aria-pressed", String(selectedOption === option.option_id));
          }
          section.append(options);
          const confirm = actionButton(section, text("Seçimi onayla", "Confirm reward"),
            () => claim(reward, selectedOption), !reward.options.some(option => option.option_id === selectedOption));
        } else {
          const amount = creditLabel(reward.contents.circuit_credits);
          actionButton(section, text(`${amount} al`, `Claim ${amount}`), () => claim(reward));
        }
        host.append(section);
      }
    }

    function draw() {
      host.hidden = !state;
      if (!state) return;
      const run = state.run;
      const current = state.nodes.find(node => node.id === state.next_node);
      const progress = state.nodes.filter(node => node.cleared && !node.bonus).length;
      const count = state.nodes.filter(node => !node.bonus).length;
      field("title").textContent = text("Devre Seferi", "Circuit Expedition");
      const hp = `${run?.core_hp ?? state.core_max_hp}/${state.core_max_hp}`;
      field("progress").textContent = text(`${progress}/${count} ana durak · Çekirdek ${hp} CAN`,
        `${progress}/${count} main encounters · Core ${hp} HP`);
      field("nodes").replaceChildren(...state.nodes.map(node => {
        const item = document.createElement("li");
        item.dataset.cleared = String(node.cleared);
        if (node === current) item.setAttribute("aria-current", "step");
        const title = document.createElement("strong");
        title.textContent = isEnglish() ? node.title_en : node.title_tr;
        const status = document.createElement("span");
        status.textContent = node.cleared ? text("Tamamlandı", "Cleared") : node === current
          ? text("Sıradaki", "Next") : text("Kilitli", "Locked");
        item.append(title, status);
        return item;
      }));
      field("objective").textContent = current ? (isEnglish() ? current.objective_en : current.objective_tr)
        : run ? text("Bütün duraklar tamamlandı.", "All encounters cleared.")
          : text("Üç karşılaşma kazan ve bonus rotayı aç.", "Win three encounters to unlock the bonus route.");
      let status = "";
      if (!run && !state.can_start) status = text("Yeni seferler geçici olarak kapalı.", "New expeditions are temporarily closed.");
      if (run?.last_result?.won === false && !run.attempt) {
        status = text("Kaldığın duraktan yeniden deneyebilirsin.", "Retry from your saved checkpoint.");
      }
      field("status").textContent = error || status;

      const actions = field("actions");
      actions.replaceChildren();
      const button = (label, action) => actionButton(actions, label, action);
      if (!run) {
        if (state.can_start) button(text("Sefere başla", "Start expedition"), () => update("", {}));
      } else if (state.route_choices.length) {
        const healing = Math.min(state.repair_hp, state.core_max_hp - run.core_hp);
        const repair = healing > 0 ? text(`Çekirdeği onar · +${healing} CAN`, `Repair core · +${healing} HP`)
          : text("Mevcut desteyle devam et", "Keep current deck");
        button(repair, () => choose("repair"));
        button(text("Bariyer takviyesi", "Add Barrier"), () => choose("reinforcement"));
      } else {
        if (current) button(run.attempt ? text("Karşılaşmaya dön", "Resume encounter")
          : text("Karşılaşmaya gir", "Enter encounter"), () => onBattle({run_id:run.id, node_id:current.id}));
        if (state.main_completed && !run.attempt && state.can_start) {
          button(text("Yeni sefer", "New expedition"), () => update("", {restart_from:run.id}));
        }
      }
      drawRewards();
    }

    async function refresh() {
      const owner = playerId();
      if (pendingOwner && pendingOwner === owner) return;
      const ticket = ++generation;
      if (!owner) {
        state = null;
        draw();
        return;
      }
      const response = await request(path(owner)).catch(() => null);
      if (ticket !== generation || owner !== playerId()) return;
      state = response;
      selectedOption = null;
      error = "";
      draw();
    }

    function choose(route) {
      void update(`/${encodeURIComponent(state.run.id)}/route`, {route});
    }

    async function update(suffix, data) {
      const owner = playerId();
      if (pendingOwner || !owner) return;
      const ticket = ++generation;
      pendingOwner = owner;
      error = "";
      draw();
      try {
        const response = await request(path(owner) + suffix, {method:"POST", body:JSON.stringify(data)});
        if (owner === playerId() && ticket === generation) {
          state = response;
          if (response.receipt) {
            selectedOption = null;
            onReward?.();
          }
        }
      } catch (reason) {
        if (owner === playerId() && ticket === generation) error = isEnglish()
          ? reason.messageEn || "Could not update the expedition. Try again." : reason.message;
      } finally {
        pendingOwner = null;
        draw();
      }
    }

    return {refresh};
  };
})(globalThis);
