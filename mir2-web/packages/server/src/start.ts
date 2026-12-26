// One-command start: checks the assets, builds the client when dist is missing or older than its sources,
// then starts the game server, which serves the client and the WebSocket on one port (default 7000).
import { spawnSync } from 'node:child_process';
import { existsSync, readdirSync, statSync } from 'node:fs';
import path from 'node:path';
import { CLIENT_LIBRARIES, CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { DEFAULT_DATA_DIR, DEFAULT_MAP_DIR, DEFAULT_PORT, REPO_ROOT, userPath } from './config';
import { preflight } from './preflight';

const client = path.join(REPO_ROOT, 'packages', 'client');
const assets = path.join(client, 'public', 'assets');
const problems = preflight({
  libsDir: path.join(assets, 'libs'),
  mapsDir: path.join(assets, 'maps'),
  serverMapDir: userPath(process.env.MIR2_MAP_DIR ?? DEFAULT_MAP_DIR),
  dataDir: userPath(process.env.MIR2_DATA_DIR ?? DEFAULT_DATA_DIR),
  requiredLibs: CLIENT_LIBRARIES,
  requiredMaps: CLIENT_MAPS,
});
if (problems.length > 0) {
  console.error('mir2-web cannot start. Missing:');
  for (const p of problems) console.error(`  - ${p.what}`);
  const fixes = [...new Set(problems.map((p) => p.fix))];
  console.error(`Run this once (it downloads about 6.6 GB and takes a while):\n  ${fixes.join('\n  ')}`);
  process.exit(1);
}

function newestMtime(target: string): number {
  const s = statSync(target);
  if (!s.isDirectory()) return s.mtimeMs;
  let t = 0;
  for (const e of readdirSync(target)) t = Math.max(t, newestMtime(path.join(target, e)));
  return t;
}
const index = path.join(client, 'dist', 'index.html');
const newestSource = Math.max(
  newestMtime(path.join(client, 'src')),
  newestMtime(path.join(REPO_ROOT, 'packages', 'shared', 'src')),
  newestMtime(path.join(client, 'index.html')),
);
if (!existsSync(index) || statSync(index).mtimeMs < newestSource) {
  console.log('Building the client...');
  const r = spawnSync('npm', ['run', 'build'], { cwd: REPO_ROOT, stdio: 'inherit', shell: process.platform === 'win32' });
  if (r.status !== 0) process.exit(r.status ?? 1);
} else {
  console.log('Client build is up to date.');
}
const port = process.env.MIR2_PORT ?? String(DEFAULT_PORT);
console.log(`\nOpen http://localhost:${port} in your browser.`);
console.log(`Other computers on your network: http://<this computer's IP>:${port}\n`);
await import('./main');
