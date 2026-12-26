// Which mongen lines the M2 server spawns, and why the others are skipped (decision: map 0 only, melee races only).
import { unsupportedReason } from '@mir2/shared/game/monsters';
import type { MonGenEntry } from '@mir2/shared/game/spawns';
import type { GameData, MonsterDef } from './gameData';

export interface ActiveGen {
  entry: MonGenEntry;
  def: MonsterDef;
}

export interface SpawnPlan {
  active: ActiveGen[];
  skipped: { entry: MonGenEntry; reason: string }[];
}

/** Lines for other maps are ignored (not listed); unknown names never spawn (UsrEngn.pas:333-336, nRace = -1). */
export function spawnPlan(data: GameData, maps: ReadonlySet<string>): SpawnPlan {
  const plan: SpawnPlan = { active: [], skipped: [] };
  for (const entry of data.monGen) {
    if (!maps.has(entry.map)) continue;
    const def = data.monsters.get(entry.monName);
    const reason = def ? unsupportedReason(def.race, def.raceImg, def.appr) : 'not in the Monster table';
    if (reason || !def) plan.skipped.push({ entry, reason: reason ?? 'unknown' });
    else plan.active.push({ entry, def });
  }
  return plan;
}
