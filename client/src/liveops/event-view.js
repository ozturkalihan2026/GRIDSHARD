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
})(globalThis);
