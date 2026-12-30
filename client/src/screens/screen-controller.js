(() => {
  "use strict";

  const DEFAULT_LABELS = Object.freeze({
    menu: "Ev",
    shop: "Mağaza",
    modules: "Modüller",
    team: "Takım",
    events: "Etkinlik",
    "weekly-event": "Haftalık Etkinlik",
    "team-event": "Takım Etkinliği",
    "activity-mirror-circuit": "Ayna Devre",
    "activity-breakpoint": "Kırılma Noktası",
    "activity-eight-deployments": "Sekiz Hamle",
    "activity-lock-trial": "Kilit Denemesi",
    "activity-brace-trial": "Payanda Denemesi",
    "activity-countershot-trial": "Karşı Atış Denemesi",
    "activity-deck-relay": "Deste Bayrağı",
    "activity-signal-line": "Sinyal Hattı",
    "activity-current-storm": "Akım Fırtınası",
    "activity-random-deck": "Rastgele Deste",
    "activity-expedition": "Devre Seferi",
    "activity-gate-defense": "Kapı Savunması",
    "activity-team-supply": "Takım İkmali",
    play: "Oyna",
    profile: "Profil",
    avatar: "Avatar",
    daily: "Ödüller",
    "daily-rewards": "Günlük Ödüller",
    "daily-missions": "Günlük Devre Emirleri",
    rewards: "Ödül Yolu",
    statistics: "İstatistikler",
    settings: "Ayarlar"
  });

  class GridshardScreenController {
    constructor({ router, screenEnum, documentRef = globalThis.document, labels = DEFAULT_LABELS }) {
      this.router = router;
      this.screenEnum = screenEnum;
      this.document = documentRef;
      this.labels = labels;
    }

    render() {
      const current = this.router.currentScreen;
      const shellCurrent = ["avatar", "daily", "daily-rewards", "daily-missions", "rewards", "statistics"].includes(current)
        ? "profile"
        : (["weekly-event", "team-event"].includes(current) || current.startsWith("activity-"))
          ? "events"
          : current;
      this.document.body.dataset.appScreen = current;

      for (const panel of this.document.querySelectorAll("[data-screen-panel]")) {
        const hidden=panel.dataset.screenPanel !== current;
        if(hidden && !panel.hidden){
          // Native modal dialogs live in the top layer, outside normal hidden
          // layout. Explicitly close the outgoing panel's dialogs as well.
          for(const dialog of panel.querySelectorAll?.("dialog[open]") || [])dialog.close?.();
        }
        if(panel.hidden !== hidden)panel.hidden=hidden;
        if(panel.inert !== hidden)panel.inert=hidden;
      }

      const menu = this.document.getElementById("main-menu-panel");
      if (menu) menu.hidden = current !== this.screenEnum.MENU;

      const backButton = this.document.getElementById("return-main-menu");
      if (backButton) backButton.hidden = true;

      for (const button of this.document.querySelectorAll("[data-shell-screen]")) {
        const active = button.dataset.shellScreen === shellCurrent;
        button.classList.toggle("is-active", active);
        if (active) button.setAttribute("aria-current", "page");
        else button.removeAttribute("aria-current");
      }

      const profileButton = this.document.getElementById("lobby-profile-button");
      if (profileButton) {
        const profileActive = ["profile", "avatar", "daily", "daily-rewards", "daily-missions", "rewards", "statistics"].includes(current);
        profileButton.classList.toggle("is-active", profileActive);
        if (profileActive) profileButton.setAttribute("aria-current", "page");
        else profileButton.removeAttribute("aria-current");
      }

      const label = this.document.getElementById("current-screen-label");
      if (label) label.textContent = this.labels[current] || current;

      return current;
    }
  }

  globalThis.GridshardScreenController = GridshardScreenController;
})();
