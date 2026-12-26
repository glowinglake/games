// Loads the real GeeM2 data and prints what the M2 server will spawn on the client maps.
// Usage: npm run data:check   (exit code 1 if the data cannot be loaded or nothing spawns)
import { CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { DEFAULT_DATA_DIR, userPath } from './config';
import { loadGameData } from './data/gameData';
import { spawnPlan } from './data/spawnPlan';

const dir = userPath(process.env.MIR2_DATA_DIR ?? DEFAULT_DATA_DIR);
const data = loadGameData(dir);
console.log(`data ${dir}: ${data.monsters.size} monsters, ${data.stdItems.size} items, ${data.monGen.length} mongen lines, ` +
  `${data.monItems.size} MonItems files, exp table to level ${data.exp.needExps.length - 1}`);
const plan = spawnPlan(data, new Set<string>(CLIENT_MAPS));
const byName = new Map<string, number>();
for (const a of plan.active) byName.set(a.def.name, (byName.get(a.def.name) ?? 0) + a.entry.count);
for (const [name, n] of byName) {
  const d = data.monsters.get(name)!;
  console.log(`SPAWN ${name} race ${d.race} RaceImg ${d.raceImg} Appr ${d.appr}: ${n} monsters, drops ${data.monItems.get(name)?.length ?? 0} lines`);
}
for (const s of plan.skipped) {
  const e = s.entry;
  console.log(`SKIP  mongen.txt:${e.line} ${e.map} ${e.x},${e.y} ${e.monName} r${e.range} n${e.count} t${e.zenMs / 60000}: ${s.reason}`);
}
console.log(`spawn lines ${plan.active.length}, skipped ${plan.skipped.length}`);
process.exit(plan.active.length > 0 ? 0 : 1);
