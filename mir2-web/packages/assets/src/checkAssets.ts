// Checks every converted library. Exit code 1 if any library has a problem.
// Usage: npm run assets:check [-- --libs a,b --out <dir>]
import { readdirSync } from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { checkLibraryDir } from './assetCheck';
import { PUBLIC_ASSETS } from './paths';

const { values } = parseArgs({ options: { libs: { type: 'string' }, out: { type: 'string' } } });
const libsDir = path.join(values.out ? path.resolve(values.out) : PUBLIC_ASSETS, 'libs');
const names = values.libs
  ? values.libs.split(',')
  : readdirSync(libsDir, { withFileTypes: true })
      .filter((d) => d.isDirectory())
      .map((d) => d.name)
      .sort();

let failed = false;
for (const name of names) {
  let r;
  try {
    r = checkLibraryDir(path.join(libsDir, name));
  } catch (e) {
    console.log(`FAIL ${name.padEnd(10)} ${e instanceof Error ? e.message : String(e)}`);
    failed = true;
    continue;
  }
  const ok = r.problems.length === 0;
  failed ||= !ok;
  const warn = r.warnings.length > 0 ? `  warn: ${r.warnings.join('; ')}` : '';
  console.log(`${ok ? 'OK  ' : 'FAIL'} ${r.name.padEnd(10)} ${String(r.frameCount).padStart(6)} frames${warn}`);
  for (const p of r.problems) console.log(`     - ${p}`);
}
process.exit(failed ? 1 : 0);
