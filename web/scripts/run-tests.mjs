import { spawn } from 'node:child_process';
import { mkdir, readdir, rm } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const testsDir = path.join(root, 'tests');
const outDir = path.join(root, 'node_modules', '.tmp', 'web-tests');

const collectTests = async (dir) => {
  const entries = await readdir(dir, { withFileTypes: true });
  const tests = await Promise.all(entries.map(async (entry) => {
    const entryPath = path.join(dir, entry.name);
    if (entry.isDirectory()) return collectTests(entryPath);
    return entry.name.endsWith('.test.ts') ? [entryPath] : [];
  }));
  return tests.flat();
};

const testFiles = await collectTests(testsDir);
if (testFiles.length === 0) {
  console.error('No test files found.');
  process.exit(1);
}

await rm(outDir, { force: true, recursive: true });
await mkdir(outDir, { recursive: true });

const bundledTests = await Promise.all(testFiles.map(async (testFile) => {
  const outfile = path.join(outDir, `${path.basename(testFile, '.test.ts')}.test.mjs`);
  await build({
    bundle: true,
    entryPoints: [testFile],
    external: ['phaser', 'react', 'react-dom', 'react-dom/server'],
    format: 'esm',
    jsx: 'automatic',
    logLevel: 'silent',
    outfile,
    platform: 'node',
    sourcemap: 'inline',
    target: 'node20',
  });
  return outfile;
}));

const child = spawn(process.execPath, ['--test', ...bundledTests], {
  cwd: root,
  stdio: 'inherit',
});

child.on('exit', (code, signal) => {
  if (signal) {
    console.error(`Test runner exited with signal ${signal}.`);
    process.exit(1);
  }
  process.exit(code ?? 1);
});
