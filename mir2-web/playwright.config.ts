import { defineConfig } from '@playwright/test';
import { E2E_API_PORT as apiPort, E2E_WEB_PORT as webPort } from './e2e/ports';

// Fresh servers for every run (in-memory database, test hooks on). A server already on the port is an error, not
// reused, unless MIR2_E2E_REUSE=1 (for a test server you keep running while you edit tests).
const reuse = process.env.MIR2_E2E_REUSE === '1';

export default defineConfig({
  testDir: 'e2e',
  timeout: 60_000,
  // All files share one game server and the home point of map 0. One worker runs them in order (m0, m1, m2), so the
  // monsters that m2 spawns cannot attack the players of the m1 test.
  workers: 1,
  use: {
    channel: 'chrome',
    baseURL: `http://localhost:${webPort}`,
    viewport: { width: 1700, height: 1300 },
  },
  webServer: [
    {
      // Game server with a fresh in-memory database for each run. No mongen spawns (they would walk into the M1
      // tests); MIR2_TEST_HOOKS=1 enables the TEST-ONLY POST /test/spawn used by e2e/m2.spec.ts.
      command: 'npm run server',
      port: apiPort,
      reuseExistingServer: reuse,
      timeout: 60_000,
      env: {
        MIR2_PORT: String(apiPort),
        MIR2_DB: ':memory:',
        MIR2_MONGEN: 'off',
        MIR2_TEST_HOOKS: '1',
        MIR2_SHOW_HP_BAR: '0',
        MIR2_SHOW_HP_NUMBER: '0',
        MIR2_FREE_TELEPORT: '0',
        MIR2_EXP_DIVISOR: '1',
        MIR2_SKILL_TRAIN_DIVISOR: '1',
        MIR2_PLAYER_SPEED: '1',
        MIR2_AUTO_PICKUP: '0',
        MIR2_AUTO_FIRE_SWORD: process.env.MIR2_AUTO_FIRE_SWORD ?? '0',
        MIR2_MAX_SUMMONS: '1',
        MIR2_SUMMONS_PER_CAST: '1',
        MIR2_TAOIST_SPEED: '1',
        MIR2_SUMMON_ATTACK_SPEED: '1',
        MIR2_SUMMON_DC_MULT: '1',
        MIR2_BOTS: '0',
      },
    },
    {
      command: 'npm run dev',
      url: `http://localhost:${webPort}`,
      reuseExistingServer: reuse,
      timeout: 60_000,
      env: { MIR2_PORT: String(apiPort), MIR2_WEB_PORT: String(webPort) },
    },
  ],
});
