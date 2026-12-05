(() => {
  "use strict";

  const boosts = {
    charge_core: [["Çekirdek gücünü doldur", "%100 güç"], ["Charge core power", "100% charge"]],
    extra_current: [["Ek Akım al", "+2 Akım"], ["Gain Current", "+2 Current"]],
    weaken_line: [["Hattı zayıflat", "Sahadaki savunmalara %20 CAN hasarı"], ["Weaken the line", "20% HP damage to active defenders"]],
  };

  globalThis.createGateDefenseBattleView = (hud, panel, {choose, remove, merge, mergeFromShelf}) => {
    const fields = ["level", "kills", "breaches"].map(field => hud.querySelector(`[data-gate="${field}"]`));
    const title = panel.querySelector("h3");
    const options = panel.querySelector('[data-gate="offers"]');
    const notice = panel.querySelector('[data-gate="notice"]');
    const arena = hud.closest(".duel-arena");
    const playerBoard = arena.querySelector("#board");
    const defenseBoard = arena.querySelector("#enemy-board");
    const shelf = document.getElementById("module-shelf");
    const removalZone = arena.querySelector("#gate-defense-removal-zone");
    const dragStatus = arena.querySelector("#gate-defense-drag-status");
    let current = null;
    let owner = null;
    let defense = null;
    let finished = false;
    let language = "";
    let signature = "";
    let busy = false;
    let drag = null;
    let actionPending = false;
    let actionRevision = 0;
    let suppressClick = false;
    let hoverCell = null;
    let statusTimer = null;
    let units = new Map();
    let replacementKey = null;
    let replacementCell = null;

    const text = (tr, en) => language.startsWith("en") ? en : tr;
    const setText = (node, value) => { if (node.textContent !== value) node.textContent = value; };
    const canAct = () => current && !finished && !current.offers.length;

    function showStatus(message) {
      clearTimeout(statusTimer);
      dragStatus.hidden = !message;
      setText(dragStatus, message);
      if (message) statusTimer = setTimeout(() => showStatus(""), 1800);
    }

    function clearHover() {
      hoverCell?.classList.remove("gate-defense-drop-ready", "gate-defense-drop-blocked");
      hoverCell = null;
      removalZone.classList.remove("is-targeted");
    }

    function endDrag() {
      if (!drag) return;
      drag.ghost?.remove();
      drag = null;
      removalZone.hidden = true;
      clearHover();
    }

    function matching(source, target) {
      return target && source.id !== target.instance_id && target.definition_id === source.definition
        && target.level === source.level && target.level < current.max_merge_level;
    }

    function dropTarget(event) {
      const hit = document.elementFromPoint(event.clientX, event.clientY);
      const cell = hit?.closest(".board-cell");
      const target = cell && playerBoard.contains(cell) ? units.get(cell.querySelector(".module-card")?.dataset.moduleId) : null;
      return {cell, target, removing: drag.id && removalZone.contains(hit)};
    }

    document.addEventListener("pointerdown", event => {
      if (!event.isPrimary || event.button !== 0) return;
      suppressClick = false;
      if (!canAct() || actionPending || drag) return;
      const card = event.target.closest(".module-card");
      if (!card) return;
      const unit = playerBoard.contains(card) && units.get(card.dataset.moduleId);
      const shelfDefinition = shelf.contains(card) ? card.dataset.gateDefinition : null;
      if (!unit && !shelfDefinition) return;
      drag = {
        pointer: event.pointerId, x: event.clientX, y: event.clientY,
        id: unit?.instance_id, definition: unit?.definition_id || shelfDefinition,
        level: unit?.level ?? 1,
        capture: unit ? playerBoard : shelf,
        art: card.querySelector(".module-icon img, img")?.cloneNode(false),
      };
    });

    document.addEventListener("pointermove", event => {
      if (drag?.pointer !== event.pointerId) return;
      if (!drag.ghost) {
        if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 8) return;
        suppressClick = true;
        drag.capture.setPointerCapture(event.pointerId);
        drag.ghost = document.createElement("div");
        drag.ghost.className = "gate-defense-drag-ghost";
        drag.ghost.setAttribute("aria-hidden", "true");
        if (drag.art) drag.ghost.append(drag.art);
        const level = document.createElement("span");
        setText(level, text("Sv.", "Lv.") + drag.level);
        drag.ghost.append(level);
        document.body.append(drag.ghost);
        removalZone.hidden = !drag.id;
        showStatus("");
      }
      drag.ghost.style.left = event.clientX + "px";
      drag.ghost.style.top = event.clientY + "px";
      const {cell, target, removing} = dropTarget(event);
      clearHover();
      removalZone.classList.toggle("is-targeted", Boolean(removing));
      if (matching(drag, target)) {
        hoverCell = cell;
        const affordable = owner.current >= target.current_cost;
        cell.classList.add(affordable ? "gate-defense-drop-ready" : "gate-defense-drop-blocked");
      }
    });

    document.addEventListener("pointerup", async event => {
      if (drag?.pointer !== event.pointerId) return;
      const source = drag;
      const {target, removing} = source.ghost ? dropTarget(event) : {};
      endDrag();
      if (!source.ghost || !canAct()) return;
      let send;
      if (removing) {
        send = () => remove(source.id);
      } else if (target && target.instance_id !== source.id) {
        if (!matching(source, target)) {
          showStatus(text("Modüllerin türü ve seviyesi aynı olmalı.", "Match two modules of the same type and level."));
          return;
        }
        const cost = target.current_cost;
        if (owner.current < cost) {
          showStatus(text("Birleştirmek için " + cost + " Akım gerekli.", "Merging requires " + cost + " Current."));
          return;
        }
        send = source.id ? () => merge(target.instance_id, source.id, source.level)
          : () => mergeFromShelf(target.instance_id, source.definition, source.level);
      }
      if (!send) return;
      const revision = actionRevision;
      actionPending = true;
      const accepted = await send();
      if (revision !== actionRevision) return;
      actionPending = false;
      if (!accepted && canAct()) showStatus(text("İşlem tamamlanamadı. Tekrar dene.", "Could not complete the action. Try again."));
    });

    document.addEventListener("pointercancel", event => {
      if (drag?.pointer === event.pointerId) endDrag();
    });
    document.addEventListener("click", event => {
      if (!suppressClick || !event.detail) return;
      suppressClick = false;
      event.preventDefault();
      event.stopImmediatePropagation();
    }, true);

    function showUpgrade(cell) {
      if (!cell || document.hidden) return;
      cell.querySelector(".gate-defense-upgrade-arrow")?.remove();
      const arrow = document.createElement("span");
      arrow.className = "gate-defense-upgrade-arrow";
      arrow.setAttribute("aria-hidden", "true");
      arrow.textContent = "↑";
      arrow.addEventListener("animationend", () => arrow.remove(), {once:true});
      cell.append(arrow);
    }

    function defenseUnits(side) {
      return new Map((side?.modules || []).filter(unit => unit.definition_id !== "core"
        && unit.status === "active" && unit.hp > 0).map(unit => [`enemy-${unit.instance_id}`, unit]));
    }

    function renderModules(board, boardUnits, previousUnits) {
      for (const card of board.querySelectorAll(".module-card[data-module-id]")) {
        const id = card.dataset.moduleId;
        const unit = boardUnits.get(id);
        card.classList.toggle("gate-defense-board-card", Boolean(unit));
        let badge = card.querySelector(".gate-defense-module-level");
        if (unit?.level >= 1) {
          if (!badge) {
            badge = document.createElement("span");
            badge.className = "gate-defense-module-level";
            card.appendChild(badge);
          }
          badge.dataset.level = unit.level;
          setText(badge, text("Sv.", "Lv.") + unit.level);
          badge.setAttribute("aria-label", text("Seviye ", "Level ") + unit.level);
        } else badge?.remove();
        if (previousUnits?.has(id) && unit?.level > previousUnits.get(id).level && !finished) {
          showUpgrade(card.closest(".board-cell"));
        }
      }
    }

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
      isDragging: () => Boolean(drag),
      render(state, player, battleFinished = false, opponent = null) {
        if (!state && !current) return;
        const nextLanguage = document.documentElement.lang;
        if (state && state === current && player === owner && opponent === defense
          && battleFinished === finished && language === nextLanguage) {
          renderModules(playerBoard, units);
          renderModules(defenseBoard, defenseUnits(defense));
          return;
        }
        const previousUnits = units;
        language = nextLanguage;
        current = state;
        owner = player;
        defense = opponent;
        finished = battleFinished;
        units = new Map((owner?.modules || []).filter(unit => unit.category === "saldırı"
          && unit.status === "active" && unit.hp > 0).map(unit => [unit.instance_id, unit]));
        if (!canAct()) {
          endDrag();
          showStatus("");
        }
        if (!state) {
          actionRevision += 1;
          actionPending = false;
          for (const arrow of playerBoard.querySelectorAll(".gate-defense-upgrade-arrow")) arrow.remove();
        }
        setText(removalZone, text("Sökmek için buraya bırak", "Drop here to remove"));
        renderModules(playerBoard, units, previousUnits);
        renderModules(defenseBoard, defenseUnits(defense));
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
            `${english ? "Stage" : "Aşama"} ${state.level}`,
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
