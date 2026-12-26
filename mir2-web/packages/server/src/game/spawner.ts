// Spawns from mongen.txt: the regen part of TUserEngine.ProcessMonsters (UsrEngn.pas:1137-1180) and RegenMonsters
// (2006-2051). One entry is looked at per call, round-robin; an entry respawns its missing monsters when it was never
// processed or its zen time has passed since it was last processed (not since a death).
import { spawnCells, type MonGenEntry } from '@mir2/shared/game/spawns';
import { bankersRound } from '@mir2/shared/util/delphi';
import type { Rng } from '@mir2/shared/util/rng';
import type { MonsterDef } from '../data/gameData';
import type { ActiveGen } from '../data/spawnPlan';
import type { Monster } from './monster';

/** GeeM2 !setup.txt:52-53: ProcessMonstersTime 250 ms, RegenMonstersTime 10 ms (Delphi 10 / 200). */
export const PROCESS_MONSTERS_MS = 250;
export const REGEN_MONSTERS_MS = 10;
/** GeeM2 !setup.txt:273 GenMonRate (10 = 100 %). */
export const GEN_MON_RATE = 10;
/** UsrEngn.pas:1236-1243: a ghost is freed 5 minutes after MakeGhost. */
export const GHOST_FREE_MS = 300_000;

export interface Gen {
  entry: MonGenEntry;
  def: MonsterDef;
  /** CertList: the monsters of this line (alive, corpses and recent ghosts). */
  certs: Monster[];
  /** dwStartTick; null = never processed. */
  startTick: number | null;
}

export type CreateMonster = (gen: Gen, x: number, y: number, now: number) => Monster | null;

export class Spawner {
  readonly gens: Gen[];
  private cur = 0;
  private regenTick = Number.NEGATIVE_INFINITY;

  constructor(active: readonly ActiveGen[], private readonly rng: Rng, private readonly create: CreateMonster) {
    this.gens = active.map((a) => ({ entry: a.entry, def: a.def, certs: [], startTick: null }));
  }

  /** GetGenMonCount: neither dead nor ghost. */
  static alive(g: Gen): number {
    return g.certs.filter((m) => !m.death && !m.ghost).length;
  }

  /** The regen step of one ProcessMonsters call. */
  regen(now: number): void {
    if (this.gens.length === 0 || !(now - this.regenTick > REGEN_MONSTERS_MS)) return;
    this.regenTick = now;
    const g = this.gens[this.cur];
    this.cur = this.cur < this.gens.length - 1 ? this.cur + 1 : 0;
    if (g.startTick !== null && !(now - g.startTick > g.entry.zenMs)) return;
    this.fill(g, now);
    g.startTick = now;
  }

  /** How many monsters a line wants alive (RegenMonsters: count / (GenMonRate / 10), at least 1). */
  static wanted(g: Gen): number {
    return Math.max(1, bankersRound(Math.max(1, g.entry.count) / (GEN_MON_RATE / 10)));
  }

  /** Creates the missing monsters of one line; returns how many. */
  private fill(g: Gen, now: number): number {
    const missing = Spawner.wanted(g) - Spawner.alive(g);
    let made = 0;
    if (missing > 0) {
      for (const c of spawnCells(this.rng, g.entry, missing)) {
        const m = this.create(g, c.x, c.y, now);
        if (m) {
          g.certs.push(m);
          made++;
        }
      }
    }
    return made;
  }

  private static onMap(g: Gen, map: string): boolean {
    return g.entry.map.toLowerCase() === map.toLowerCase();
  }

  /** The monsters alive on a map and the number its mongen lines want (the lines of the map count). */
  floorCounts(map: string): { alive: number; wanted: number; gens: number } {
    const t = { alive: 0, wanted: 0, gens: 0 };
    for (const g of this.gens) {
      if (!Spawner.onMap(g, map)) continue;
      t.gens++;
      t.alive += Math.min(Spawner.alive(g), Spawner.wanted(g));
      t.wanted += Spawner.wanted(g);
    }
    return t;
  }

  /**
   * Not Delphi (bot window 刷怪): fills every mongen line of a map up to its wanted count at once, without waiting for
   * the zen time, and restarts that time. Monsters that are alive stay. Returns how many monsters it made.
   */
  refillMap(map: string, now: number): number {
    let made = 0;
    for (const g of this.gens) {
      if (!Spawner.onMap(g, map)) continue;
      made += this.fill(g, now);
      g.startTick = now;
    }
    return made;
  }

  /** Frees ghosts after 5 minutes. */
  prune(now: number): void {
    for (const g of this.gens) g.certs = g.certs.filter((m) => !(m.ghost && now - m.ghostTick > GHOST_FREE_MS));
  }

  *monsters(): Generator<Monster> {
    for (const g of this.gens) yield* g.certs;
  }
}
