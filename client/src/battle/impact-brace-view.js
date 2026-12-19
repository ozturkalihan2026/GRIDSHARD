(function (root) {
  "use strict";

  const cues = Object.freeze({
    impact_brace_bond_started: "impact_brace_latch",
    impact_brace_damage_redirected: "impact_brace_transfer",
    impact_brace_bond_ended: "impact_brace_release",
  });

  function activeBonds(player, elapsedMs) {
    if (!player?.modules) return [];
    const active = new Map(player.modules.filter(module => module.status === "active" && module.hp > 0
      && module.operational !== false && module.x != null && module.y != null).map(module => [module.instance_id, module]));
    const links = [];
    for (const source of active.values()) {
      const bond = source.impact_brace_bond;
      if (source.definition_id !== "impact_brace" || !bond || bond.ends_at_ms <= elapsedMs
          || bond.duration_ms <= 0 || bond.remaining_hp <= 0) continue;
      const target = active.get(bond.target_module_id);
      if (target) links.push({source, target, remaining:Math.min(1, (bond.ends_at_ms - elapsedMs) / bond.duration_ms)});
    }
    return links;
  }

  function cueFor(event, snapshot) {
    const age = snapshot?.elapsed_ms - event?.at_ms;
    return snapshot?.status === "running" && age >= 0 && age <= 500
      ? cues[event.type] : undefined;
  }

  root.GridshardImpactBraceView = Object.freeze({activeBonds, cueFor, cues});
})(globalThis);
