import { defineConfig } from 'vite';

const apiPort = Number(process.env.MIR2_PORT || 7000);
const webPort = Number(process.env.MIR2_WEB_PORT || 5273);

// Dev server on 5273 (5173 is taken on this machine). /ws and /api go to the game server (npm run server, port 7000).
export default defineConfig({
  server: {
    port: webPort,
    strictPort: true,
    proxy: { '/ws': { target: `ws://localhost:${apiPort}`, ws: true }, '/api': `http://localhost:${apiPort}` },
  },
});
