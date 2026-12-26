// Ports of the e2e game server and Vite dev server. They differ from the play defaults (7000, 5273), so a test run
// never talks to a game server you started yourself (old code, real database, test hooks off: every hook call fails
// and each test waits for its timeout). Override with MIR2_PORT / MIR2_WEB_PORT.
export const E2E_API_PORT = Number(process.env.MIR2_PORT || 7010);
export const E2E_WEB_PORT = Number(process.env.MIR2_WEB_PORT || 5274);
