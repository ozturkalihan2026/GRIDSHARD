(function(root) {
  "use strict";
  root.createS3ActivityView = function(host, {playerId, request, onMatch, rewardVisuals}) {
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
      field("closed").hidden = Boolean(event);
      field("lab").textContent = text("Ödülsüz deste dene", "Practice deck without rewards");
      if (!event) return;
      field("reward").replaceChildren(
        event.rewarded ? text("Bugünün galibiyet ödülü alındı.", "Today's win reward has been earned.")
          : text("İlk galibiyet", "First win"),
        rewardVisuals(event.reward),
      );
      field("start").textContent = text("Rastgele desteyle savaş", "Battle with a random deck");
    }

    field("start").addEventListener("click", () => onMatch(true));
    field("lab").addEventListener("click", () => onMatch(false));
    return {refresh};
  };

  root.createExpeditionView = function(host, {playerId, request, onBattle, onReward, rewardVisuals}) {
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
        season_8_route_final: text("Seçilen rotanın ödülü", "Selected route reward"),
        season_12_route_final: text("Seçilen rotanın ödülü", "Selected route reward"),
        season_10_protection_final: text("Koruma Rotası final ödülü", "Protection Route final reward"),
      };
      host.setAttribute("aria-label", text("Sefer ödülleri", "Expedition rewards"));
      const claim = (reward, option_id = null) => update(`/rewards/${encodeURIComponent(reward.node_id)}`, {option_id});
      for (const reward of rewards) {
        const section = document.createElement("div");
        const heading = document.createElement("h3");
        heading.textContent = titles[reward.node_id];
        section.append(heading);
        const optionLabel = option => {
          if (option.contents.circuit_credits) return creditLabel(option.contents.circuit_credits);
          const name = isEnglish() ? option.name_en : option.name_tr;
          const amount = option.contents.module_shards;
          return text(`${name} · ${amount} parça`, `${name} · ${amount} shards`);
        };
        const creditLabel = amount => text(`${amount} Devre Kredisi`, `${amount} Circuit Credits`);
        if (reward.status === "claimed") {
          const detail = document.createElement("p");
          detail.append(text("Alındı", "Claimed"), rewardVisuals(reward.receipt.rewards));
          section.append(detail);
        } else if (["season_8_route_final", "season_12_route_final"].includes(reward.node_id)) {
          const button = actionButton(section, text("Ödülü al", "Claim reward"), () => claim(reward));
          button.append(rewardVisuals(reward.contents));
        } else if (reward.options) {
          const options = document.createElement("div");
          options.className = "expedition-reward-options event-reward-choices";
          for (const option of reward.options) {
            const node = actionButton(options, optionLabel(option), () => {
              selectedOption = option.option_id;
              for (const choice of options.children) choice.setAttribute("aria-pressed", String(choice === node));
              confirm.disabled = false;
            });
            node.className = "expedition-reward-option event-reward-choice";
            node.setAttribute("aria-pressed", String(selectedOption === option.option_id));
            node.setAttribute("aria-label", optionLabel(option));
            node.replaceChildren(rewardVisuals(option.contents));
          }
          section.append(options);
          const confirm = actionButton(section, text("Seçimi onayla", "Confirm reward"),
            () => claim(reward, selectedOption), !reward.options.some(option => option.option_id === selectedOption));
        } else {
          const amount = creditLabel(reward.contents.circuit_credits);
          const button = actionButton(section, text(`${amount} al`, `Claim ${amount}`), () => claim(reward));
          button.setAttribute("aria-label", button.textContent);
          button.replaceChildren(text("Al", "Claim"), rewardVisuals(reward.contents));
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
      let objective = text("Ana Kasa’yı yen ve ilk sefer ödülünü seç.", "Defeat the Core Vault and choose your first expedition reward.");
      if (run) objective = text("Bütün duraklar tamamlandı.", "All encounters cleared.");
      else if (state.nodes.some(node => node.bonus)) {
        objective = text("Üç karşılaşma kazan ve bonus rotayı aç.", "Win three encounters to unlock the bonus route.");
      }
      field("objective").textContent = current ? (isEnglish() ? current.objective_en : current.objective_tr) : objective;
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
      } else if (state.reward_routes?.length) {
        const healing = Math.min(state.repair_hp, state.core_max_hp - run.core_hp);
        const heading = document.createElement("strong");
        heading.textContent = text("İlk final rotasını seç", "Choose your first final route");
        actions.append(heading);
        const list = document.createElement("div");
        list.className = "expedition-route-choices";
        for (const route of state.reward_routes) {
          const repair = route.id === "repair";
          const title = repair ? text("İkmal Rotası", "Supply Route") : text("Atölye Rotası", "Workshop Route");
          const effect = repair
            ? healing > 0 ? text(`Çekirdeğe +${healing} CAN`, `+${healing} core HP`) : text("Mevcut deste", "Current deck")
            : text("Zırh yerine Bariyer", "Barrier replaces Armor");
          const choice = actionButton(list, title, () => choose(route.id));
          choice.classList.add("expedition-route-choice");
          const detail = document.createElement("span");
          detail.textContent = effect;
          choice.append(detail);
          if (route.contents) choice.append(rewardVisuals(route.contents));
        }
        if (state.reward_routes[0].contents) {
          const condition = document.createElement("p");
          condition.textContent = text("Ödül için Ana Kasa’yı yen. Seçimin bu sefer boyunca geçerli.",
            "Defeat the Core Vault for the reward. Your route applies for the rest of this expedition.");
          actions.append(condition);
        }
        actions.append(list);
      } else if (state.route_choices.includes("protection")) {
        const choice = button(text("Koruma Rotası", "Protection Route"), () => choose("protection"));
        const detail = document.createElement("span");
        detail.textContent = text("Zırh yerine Darbe Payandası. İlk finalde Kredi veya modül parçası seç.",
          "Impact Brace replaces Armor. Choose Credits or module shards at your first final.");
        choice.append(detail);
      } else if (state.route_choices.length) {
        const healing = Math.min(state.repair_hp, state.core_max_hp - run.core_hp);
        const repair = healing > 0 ? text(`Çekirdeği onar · +${healing} CAN`, `Repair core · +${healing} HP`)
          : text("Mevcut desteyle devam et", "Keep current deck");
        button(repair, () => choose("repair"));
        button(text("Bariyer takviyesi", "Add Barrier"), () => choose("reinforcement"));
      } else {
        if (current) button(run.attempt ? text("Karşılaşmaya dön", "Resume encounter")
          : text("Karşılaşmaya gir", "Enter encounter"), () => onBattle({run_id:run.id, node_id:current.id}));
        if (state.main_completed && !run.attempt && state.can_start && !state.season_run_available) {
          button(text("Yeni sefer", "New expedition"), () => update("", {restart_from:run.id}));
        }
      }
      if (state.season_run_available) {
        const season = state.reward_season || 8;
        button(text(`Sezon ${season} seferine başla`, `Start Season ${season} expedition`), () => update("", {restart_from:run.id}));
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
  root.createMirrorCircuitView = function(host, {playerId, request, preview, onBattle, onReward, rewardVisuals}) {
    const english = () => document.documentElement.lang.startsWith("en");
    const text = (tr, en) => english() ? en : tr;
    const path = owner => `/profile/${encodeURIComponent(owner)}/mirror-circuit`;
    const start = host.querySelector("[data-mirror-start]");
    const container = host.querySelector("[data-mirror-rewards]");
    let revision = 0;

    start.addEventListener("click", () => {
      if (!host.hidden && !start.hidden) onBattle();
    });

    function renderReward(section, reward, owner) {
      section.replaceChildren();
      section.hidden = !reward || owner !== playerId();
      if (section.hidden) return;
      const label = option => {
        const role = english() ? option.name_en : option.name_tr;
        const name = english() && option.module_name_en && option.module_name_en !== option.module_definition_id
          ? option.module_name_en
          : english() ? root.GridshardI18n?.translateText(option.module_name_tr, "en") || option.module_name_tr : option.module_name_tr;
        return `${role} · ${name} ×${option.module_shards}`;
      };
      const heading = document.createElement("h3");
      section.append(heading);
      if (reward.receipt) {
        heading.textContent = text("Ödül teslim edildi", "Reward claimed");
        const option = reward.options.find(item => item.option_id === reward.receipt.option_id);
        if (option) {
          const detail = document.createElement("p");
          detail.append(rewardVisuals(reward.receipt.rewards || option));
          section.append(detail);
        }
        return;
      }
      heading.textContent = text("İlk galibiyet ödülü", "First win reward");
      const actions = document.createElement("div");
      actions.className = "expedition-actions event-reward-choices";
      const status = document.createElement("p");
      status.setAttribute("role", "status");
      for (const option of reward.options) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "event-register-button event-reward-choice";
        button.setAttribute("aria-label", label(option));
        button.title = label(option);
        button.append(text(option.name_tr, option.name_en), rewardVisuals(option));
        button.addEventListener("click", async () => {
          if (owner !== playerId()) return;
          for (const choice of actions.children) choice.disabled = true;
          status.textContent = "";
          try {
            const {receipt} = await request(`${path(owner)}/rewards/${encodeURIComponent(reward.period_id)}`, {
              method: "POST", headers: {"content-type": "application/json"},
              body: JSON.stringify({option_id: option.option_id}),
            });
            if (owner !== playerId() || !actions.isConnected) return;
            renderReward(section, {...reward, receipt}, owner);
            onReward();
          } catch (_error) {
            if (owner !== playerId() || !actions.isConnected) return;
            status.textContent = text("Ödül doğrulanamadı. Tekrar dene.", "Couldn't verify the reward. Try again.");
            for (const choice of actions.children) choice.disabled = false;
          }
        });
        actions.append(button);
      }
      section.append(actions, status);
    }

    async function refresh() {
      const owner = playerId();
      const ticket = ++revision;
      host.hidden = true;
      if (!owner) return;
      const payload = await request(path(owner) + (preview ? "?preview=true" : "")).catch(() => null);
      if (ticket !== revision || owner !== playerId() || !payload?.event) return;
      const event = payload.event;
      host.querySelector("[data-mirror-rule]").textContent = event.preview
        ? text("Test savaşı ödülsüzdür.", "Test battles carry no rewards.")
        : text("İlk galibiyetinde bir rolün modül parçalarını seç.",
               "Choose one role's module shards after your first win.");
      start.hidden = !event.can_start;
      start.textContent = event.preview ? text("Test savaşına gir", "Enter test battle") : text("Savaşa gir", "Enter battle");
      container.replaceChildren();
      const rewards = [...event.pending];
      if (event.current?.receipt) rewards.push(event.current);
      for (const reward of rewards) {
        const section = document.createElement("section");
        container.append(section);
        renderReward(section, reward, owner);
      }
      host.hidden = false;
    }

    return {refresh, renderReward};
  };
})(globalThis);
