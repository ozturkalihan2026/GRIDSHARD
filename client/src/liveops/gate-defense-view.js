(() => {
  "use strict";

  const boosts = {
    charge_core: [["Çekirdek gücünü doldur", "%100 güç"], ["Charge core power", "100% charge"]],
    extra_current: [["Ek Akım al", "+2 Akım"], ["Gain Current", "+2 Current"]],
    weaken_line: [["Hattı zayıflat", "Sahadaki savunmalara %20 CAN hasarı"], ["Weaken the line", "20% HP damage to active defenders"]],
  };

  globalThis.createGateDefenseBattleView = (hud, panel, {choose, remove, merge, localize}) => {
    const fields = ["level", "kills", "breaches"].map(field => hud.querySelector(`[data-gate="${field}"]`));
    const title = panel.querySelector("h3");
    const options = panel.querySelector('[data-gate="offers"]');
    const notice = panel.querySelector('[data-gate="notice"]');
    const arena = hud.closest(".duel-arena");
    const playerBoard = arena.querySelector("#board");
    const actions = arena.querySelector("#gate-defense-actions");
    const removal = arena.querySelector("#gate-defense-remove");
    const merger = arena.querySelector("#gate-defense-merge");
    const deployment = arena.querySelector("#gate-defense-deployment-level");
    const mergePanel = arena.querySelector("#gate-defense-merge-panel");
    const mergePreview = mergePanel.querySelector('[data-gate-merge="preview"]');
    const mergeStatus = mergePanel.querySelector('[data-gate-merge="status"]');
    const mergeCancel = mergePanel.querySelector('[data-gate-merge="cancel"]');
    const mergeConfirm = mergePanel.querySelector('[data-gate-merge="confirm"]');
    let current = null;
    let owner = null;
    let finished = false;
    let language = "";
    let signature = "";
    let busy = false;
    let action = null;
    let actionPending = false;
    let picked = [];
    let mergeFailed = false;
    let replacementKey = null;
    let replacementCell = null;

    const text = (tr, en) => language.startsWith("en") ? en : tr;
    const setText = (node, value) => { if (node.textContent !== value) node.textContent = value; };
    const canAct = () => current && !finished && !current.offers.length;
    const compatible = (first, second) => first.instance_id !== second.instance_id
      && first.definition_id === second.definition_id && first.level === second.level;

    function renderActions() {
      const units = new Map((owner?.modules || []).filter(unit => unit.category === "saldırı"
        && unit.status === "active" && unit.hp > 0).map(unit => [unit.instance_id, unit]));
      const mergeable = [...units.values()].filter(unit => current?.merge_costs?.[unit.level]);
      picked = picked.filter(id => units.has(id));
      const first = units.get(picked[0]);
      const matching = new Set(mergeable.filter(unit => first ? compatible(first, unit)
        : mergeable.some(other => compatible(other, unit))).map(unit => unit.instance_id));
      if (first && !matching.size) picked = [];
      const preview = picked.length === 2 && first && matching.has(picked[1]);
      const cost = preview ? current.merge_costs[first.level] : 0;

      actions.hidden = !current || finished || Boolean(current.offers.length);
      deployment.hidden = !(current?.deployment_level > 1);
      if (!deployment.hidden) setText(deployment, text(`Yeni kartlar Sv.${current.deployment_level}`,
        `New cards Lv.${current.deployment_level}`));
      removal.disabled = actionPending || !canAct();
      merger.disabled = actionPending || !canAct() || (!matching.size && action !== "merge");
      merger.title = text("Aynı tür ve seviyede iki saldırı modülü gerekir.", "Two attack modules of the same type and level are required.");
      removal.setAttribute("aria-pressed", String(action === "remove"));
      merger.setAttribute("aria-pressed", String(action === "merge"));
      arena.classList.toggle("gate-defense-removing", action === "remove");
      setText(removal, action === "remove" ? text("Sökülecek modülü seç", "Select a module to remove")
        : current?.replacement_cell ? text("Yerine bir kart seç", "Pick a replacement card")
          : text("Modül sök", "Remove module"));
      setText(merger, action === "merge"
        ? text("Eş modülü seç", "Select a matching module") : text("Birleştir", "Merge"));
      mergePanel.hidden = action !== "merge" || !preview;
      if (!mergePanel.hidden) {
        const name = localize(first.name_tr);
        setText(mergePanel.querySelector("h3"), text("Modülleri birleştir", "Merge modules"));
        setText(mergePreview, text(`${name} · Sv. ${first.level} → ${first.level + 1} · ${cost} Akım`,
          `${name} · Lv. ${first.level} → ${first.level + 1} · ${cost} Current`));
        setText(mergeCancel, text("Vazgeç", "Cancel"));
        setText(mergeConfirm, text("Onayla", "Confirm"));
        mergeCancel.disabled = actionPending;
        mergeConfirm.disabled = actionPending || owner.current < cost;
        mergeStatus.hidden = !mergeFailed && owner.current >= cost;
        setText(mergeStatus, mergeFailed ? text("Birleştirme tamamlanamadı. Tekrar dene.", "Could not merge. Try again.")
          : text("Yeterli Akım bekleniyor.", "Waiting for enough Current."));
      }
      for (const card of playerBoard.querySelectorAll(".module-card[data-module-id]")) {
        const id = card.dataset.moduleId;
        const unit = units.get(id);
        card.classList.toggle("gate-defense-merge-target", action === "merge" && matching.has(id));
        card.classList.toggle("gate-defense-merge-selected", picked.includes(id));
        let badge = card.querySelector(".gate-defense-module-level");
        if (unit && unit.level > 1) {
          if (!badge) {
            badge = document.createElement("span");
            badge.className = "gate-defense-module-level";
            card.appendChild(badge);
          }
          badge.dataset.level = unit.level;
          setText(badge, text(`Sv.${unit.level}`, `Lv.${unit.level}`));
        } else badge?.remove();
      }
    }

    function selectAction(next) {
      action = action === next ? null : next;
      picked = [];
      mergeFailed = false;
      renderActions();
    }
    removal.addEventListener("click", () => selectAction("remove"));
    merger.addEventListener("click", () => selectAction("merge"));
    mergeCancel.addEventListener("click", () => {
      selectAction(null);
      merger.focus({preventScroll:true});
    });
    mergeConfirm.addEventListener("click", async () => {
      if (mergeConfirm.disabled || picked.length !== 2 || !canAct()) return;
      const [first, second] = picked;
      const level = owner.modules.find(unit => unit.instance_id === first)?.level;
      actionPending = true;
      mergeFailed = false;
      renderActions();
      const accepted = await merge(first, second, level);
      if (accepted) {
        action = null;
        picked = [];
      } else {
        mergeFailed = true;
      }
      actionPending = false;
      renderActions();
      if (accepted && !actions.hidden) merger.focus({preventScroll:true});
    });

    async function selectCell(event) {
      if (!action || actionPending || !canAct()) return;
      if (event.type === "keydown" && !["Enter", " "].includes(event.key)) return;
      const cell = event.target.closest(".board-cell");
      const card = cell?.querySelector(".module-card");
      const instanceId = card?.dataset.moduleId;
      if (!cell || cell.classList.contains("core-cell")) return;
      if (!instanceId) return;
      event.preventDefault();
      event.stopPropagation();
      if (action === "merge") {
        if (picked.includes(instanceId)) picked = [];
        else if (card.classList.contains("gate-defense-merge-target")) picked = [...picked.slice(0, 1), instanceId];
        renderActions();
        if (!mergePanel.hidden) (mergeConfirm.disabled ? mergeCancel : mergeConfirm).focus({preventScroll:true});
        return;
      }
      actionPending = true;
      renderActions();
      if (await remove(instanceId)) action = null;
      actionPending = false;
      renderActions();
    }
    playerBoard.addEventListener("click", selectCell, true);
    playerBoard.addEventListener("keydown", selectCell, true);

    options.addEventListener("click", async event => {
      const button = event.target.closest("button[data-boost]");
      if (!button || busy || !current) return;
      const offerSignature = signature;
      busy = true;
      notice.hidden = true;
      for (const choice of options.children) choice.disabled = true;
      if (await choose(button.dataset.boost, current.boost_level) || offerSignature !== signature) return;
      busy = false;
      for (const choice of options.children) choice.disabled = false;
      notice.textContent = document.documentElement.lang.startsWith("en")
        ? "Could not save your choice. Try again." : "Seçim kaydedilemedi. Tekrar dene.";
      notice.hidden = false;
      button.focus({preventScroll:true});
    });

    return {
      render(state, player, battleFinished = false) {
        const nextLanguage = document.documentElement.lang;
        if (state === current && player === owner && battleFinished === finished && language === nextLanguage) return;
        language = nextLanguage;
        current = state;
        owner = player;
        finished = battleFinished;
        if (!canAct()) {
          action = null;
          picked = [];
        }
        renderActions();
        const nextKey = state?.replacement_cell?.join(",") || null;
        if (nextKey !== replacementKey || (replacementCell && !replacementCell.isConnected)) {
          replacementCell?.classList.remove("gate-defense-replacement");
          replacementKey = nextKey;
          const [x, y] = state?.replacement_cell || [];
          replacementCell = nextKey ? playerBoard.querySelector(`.board-cell[data-x="${x}"][data-y="${y}"]`) : null;
          replacementCell?.classList.add("gate-defense-replacement");
        }
        const english = document.documentElement.lang.startsWith("en");
        hud.hidden = !state;
        arena.classList.toggle("gate-defense-arena", Boolean(state));
        if (state) {
          const values = [
            `${english ? "Level" : "Seviye"} ${state.level}`,
            `${english ? "Kills" : "İmha"} ${state.kills}/${state.next_threshold}`,
            `${english ? "Breaches" : "İhlal"} ${state.breaches}/${state.breach_limit}`,
          ];
          fields.forEach((node, index) => {
            if (node.textContent !== values[index]) node.textContent = values[index];
          });
        }
        const offers = state?.offers || [];
        const key = offers.length ? `${state.boost_level}|${english}|${offers.join(",")}` : "";
        if (key === signature) return;
        const opening = !signature && Boolean(key);
        signature = key;
        busy = false;
        options.replaceChildren();
        notice.hidden = true;
        panel.hidden = !offers.length;
        title.textContent = english ? "Choose a boost" : "Güçlendirme seç";
        for (const boost of offers) {
          const [name, effect] = boosts[boost][Number(english)];
          const button = document.createElement("button");
          button.type = "button";
          button.dataset.boost = boost;
          const heading = document.createElement("strong");
          heading.textContent = name;
          const detail = document.createElement("small");
          detail.textContent = effect;
          button.append(heading, detail);
          options.append(button);
        }
        if (opening) options.firstElementChild?.focus({preventScroll:true});
      },
    };
  };
})();
