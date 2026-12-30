const { defineConfig, devices } = require("@playwright/test");
// A failed/late runner must never tear down another run sharing this checkout.
process.env.GRIDSHARD_E2E_RUN_ID ||= require('node:crypto').randomUUID();

const baseURL = process.env.GRIDSHARD_E2E_BASE_URL || "http://127.0.0.1:8879";
const bundledPython = process.env.GRIDSHARD_PYTHON || "python";
const localChrome = process.env.CI ? {} : { channel: process.env.GRIDSHARD_E2E_BROWSER_CHANNEL || "chrome" };

module.exports = defineConfig({
  testDir: "./e2e",
  globalTeardown: require.resolve("./tools/playwright-global-teardown.js"),
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
    // Aynı yerel IP'den çalışan E2E projeleri seri ilerler. HTTP rate-limit'in
    // kendisi sunucu testlerinde doğrulanır; tarayıcı matrisi ortak IP kotasıyla
    // ilgisiz kullanıcı akışlarını 429 ile kirletmemelidir.
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [
    ["line"],
    // Kalite denetiminde kırılan test, iş açıklaması olarak da yazılır; günlüğü
    // indirmeden hangi testin neden kırıldığı görülür.
    ...(process.env.CI ? [["github"]] : []),
    ["html", { outputFolder: "playwright-report", open: "never" }],
    ["json", { outputFile: "qa_reports/playwright-results.json" }]
  ],
  use: {
    baseURL,
    locale: "tr-TR",
    timezoneId: "Europe/Istanbul",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: process.env.CI ? "retain-on-failure" : "off"
  },
  webServer: process.env.GRIDSHARD_E2E_EXTERNAL_SERVER ? undefined : {
    command: `\"${bundledPython}\" ../tools/e2e_server.py`,
    cwd: "./server",
    url: `${baseURL}/health`,
    reuseExistingServer: false,
    timeout: 60_000,
    stdout: process.env.CI ? "pipe" : "ignore",
    stderr: process.env.CI || process.env.GRIDSHARD_E2E_RECOIL_CANNON==='1' ? "pipe" : "ignore",
    env: {
      ...process.env,
      GRIDSHARD_PYTHON: process.env.GRIDSHARD_PYTHON || bundledPython,
      GRIDSHARD_AUTH_REQUIRED: "1",
      GRIDSHARD_RATE_LIMIT_REQUIRED: "0",
      GRIDSHARD_AUTH_SIGNING_KEY:
        process.env.GRIDSHARD_AUTH_SIGNING_KEY || "e2e-only-signing-key-change-in-production",
      RELAY_WEB_TEST_RUN_ID: "gridshard-playwright-e2e",
      RELAY_PLAYER_DATA_PATH:
        process.env.RELAY_PLAYER_DATA_PATH || "data/e2e_playwright_players.json",
      RELAY_TELEMETRY_PATH:
        process.env.RELAY_TELEMETRY_PATH || "data/e2e_playwright_telemetry.json"
    }
  },
  projects: [
    {
      name: "desktop-chromium",
      testMatch: /(collection-accessibility|product-analytics|season-cosmetics|pve-expedition|current-storm|mirror-circuit|gate-defense|breakpoint|eight-deployments|lock-trial|season12|signal-line|recoil-cannon-collection|recoil-cannon-pvp|recoil-cannon-battle|recoil-cannon|shop-pilot|shop-cosmetics|shop-offers|engineer-case|free-economy|tournament-status|s1-acceptance|release-announcement|client-compatibility|navigation-back|liveops-cosmetics|release221-social|balance-rollout|battle-platform|battle-audio|battle-polish|battle-emoji-memory|startup-loading|talent-costs|reward-navigation|core-level-costs|two-client-pvp|menu-navigation|persistent-render|visual-atmosphere|presentation-refinements|battle-render-budget|onboarding-visibility|embedded-typography|painted-shop-chests|casual-chest-opening|casual-dock|battle-density|beta33-season|beta381-battle-events)\.spec\.js/,
      use: { ...devices["Desktop Chrome"], ...localChrome }
    },
    {
      name: "android-chrome-emulated",
      testMatch: /(collection-accessibility|product-analytics|season-cosmetics|pve-expedition|current-storm|mirror-circuit|gate-defense|breakpoint|eight-deployments|lock-trial|season12|signal-line|recoil-cannon-collection|recoil-cannon-pvp|recoil-cannon-battle|recoil-cannon|shop-pilot|shop-cosmetics|shop-offers|engineer-case|free-economy|tournament-status|s1-acceptance|release-announcement|client-compatibility|navigation-back|liveops-cosmetics|release221-social|balance-rollout|battle-platform|battle-audio|battle-polish|battle-emoji-memory|startup-loading|talent-costs|reward-navigation|core-level-costs|two-client-pvp|visual-atmosphere|presentation-refinements|battle-render-budget|onboarding-visibility|embedded-typography|painted-shop-chests|casual-chest-opening|casual-dock|mobile-battle|settings-layout|onboarding)\.spec\.js/,
      use: { ...devices["Pixel 7"], ...localChrome }
    },
    {
      name: "iphone-safari-emulated",
      // Windows'taki WebKit öykünmesi yavaştır: testler işlevsel olarak geçer ama
      // 60 sn sınırına dayanır (ayar ekranı testi tek başına 58 sn sürdü).
      timeout: 150_000,
      testMatch: /(collection-accessibility|product-analytics|season-cosmetics|pve-expedition|current-storm|mirror-circuit|gate-defense|breakpoint|eight-deployments|lock-trial|season12|signal-line|recoil-cannon-collection|recoil-cannon-battle|recoil-cannon|shop-pilot|shop-cosmetics|shop-offers|engineer-case|free-economy|tournament-status|s1-acceptance|release-announcement|client-compatibility|navigation-back|liveops-cosmetics|release221-social|balance-rollout|battle-platform|battle-audio|battle-polish|startup-loading|talent-costs|reward-navigation|core-level-costs|mobile-battle|settings-layout|presentation-refinements|battle-render-budget|onboarding|onboarding-visibility)\.spec\.js/,
      use: { ...devices["iPhone 15"] }
    }
  ]
});
