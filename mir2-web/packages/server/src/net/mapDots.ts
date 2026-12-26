// Not Delphi: the live state of one map for the minimap (GET /api/bots/dots): `monsters` (red dots) and `bosses`
// (boss areas with their timers).
import { bossAreas, type BossArea } from '@mir2/shared/game/bosses';
import { STATIC_RACES } from '../bots/brain';
import { Monster } from '../game/monster';
import { Spawner } from '../game/spawner';
import type { World } from '../game/world';

/**
 * The cells of the living wild monsters of one map. Guards, the castle door and walls (STATIC_RACES) and summons or
 * pets are not monsters here. Only a loaded map has monsters, so this never loads one.
 */
export function monsterDots(world: World, map: string): [number, number][] {
  const env = [...world.loadedEnvirs()].find((e) => e.name === map);
  const dots: [number, number][] = [];
  for (const o of env?.all ?? []) {
    if (o instanceof Monster && !o.death && !o.ghost && !o.master && !STATIC_RACES.has(o.def.race)) dots.push([o.x, o.y]);
  }
  return dots;
}

/**
 * The boss areas of a map with how many are alive and, when some are missing, the time until they come back. A mongen
 * line is filled again once its zen time has passed since it was last filled (not since the death), so that is the
 * timer; the spawner looks at one line per tick, so the boss can be up to a minute late.
 */
export function bossStatus(world: World, map: string, now: number): BossArea[] {
  const gens = world.spawner?.gens.filter((g) => g.entry.map === map) ?? [];
  return bossAreas(world.data.monGen, map).map((area) => {
    const lines = gens.filter((g) => g.entry.monName === area.name && g.entry.x === area.x && g.entry.y === area.y);
    if (lines.length === 0) return area;
    let alive = 0;
    let respawnMs: number | undefined;
    for (const g of lines) {
      const n = Math.min(Spawner.alive(g), Spawner.wanted(g));
      alive += n;
      if (n >= Spawner.wanted(g)) continue;
      const left = g.startTick === null ? 0 : Math.max(0, g.startTick + g.entry.zenMs - now);
      respawnMs = respawnMs === undefined ? left : Math.min(respawnMs, left);
    }
    return { ...area, alive, ...(respawnMs === undefined ? {} : { respawnMs }) };
  });
}
