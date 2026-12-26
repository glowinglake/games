// Test helper for the skill tests: one player on a 40 x 40 map with the GeeM2 skill rows and the M4 test items, a fake
// context with a chosen RNG, monsters on demand and a cast() shortcut through ClientSpellXY.
import { walkGridFromMap } from '@mir2/shared/game/movement';
import type { UserMagic } from '@mir2/shared/game/magic';
import type { UserItem } from '@mir2/shared/game/spawns';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import type { MapCell } from '@mir2/shared/map/mapFile';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { CM_SPELL } from '@mir2/shared/protocol/idents';
import type { Rng } from '@mir2/shared/util/rng';
import { makeGameData, type MonsterDef } from '../data/gameData';
import type { ActionResult } from '../game/actions';
import type { Creature } from '../game/creature';
import { Envir } from '../game/envir';
import { Monster } from '../game/monster';
import { Player } from '../game/player';
import { clientSpellXY } from '../game/spell';
import { fakeContext, TEST_EXP, type FakeContext } from './fakeContext';
import { ALL_MAGICS } from './magicDefs';
import { ALL_TEST_ITEMS, HALF_ORC, HEN, SCARECROW, SHINSU, SKELETON } from './monsterDefs';

export const CAST_DATA = makeGameData({
  monsters: [HEN, SCARECROW, HALF_ORC, SKELETON, SHINSU], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP, magics: [...ALL_MAGICS],
});

export interface CastSetup {
  envir: Envir<Creature>;
  ctx: FakeContext;
  p: Player;
  /** Messages sent to the player itself. */
  sent: GameMessage[];
  monster(def: MonsterDef, x: number, y: number): Monster;
  /** CM_SPELL from the player: skill id, aimed cell, target id (0 = none). */
  cast(magicId: number, x: number, y: number, targetId?: number, now?: number, late?: boolean): ActionResult;
  /** Idents of the sendRef messages so far. */
  refIdents(): number[];
}

export function castSetup(o: {
  rng: Rng; job?: number; level?: number; magics?: UserMagic[]; useItems?: (UserItem | null)[]; cells?: Record<string, Partial<MapCell>>;
}): CastSetup {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40, o.cells ?? {}))));
  const ctx = fakeContext(o.rng, CAST_DATA);
  const sent: GameMessage[] = [];
  const p = new Player(
    1, { name: 'Caster', account: 'a', job: o.job ?? 1, sex: 0, hair: 3, level: o.level ?? 7, magics: o.magics ?? [], useItems: o.useItems },
    envir, 10, 10, 0, (m) => sent.push(m), 0, (i) => CAST_DATA.stdByIndex.get(i), (id) => CAST_DATA.magics.get(id),
  );
  envir.add(p);
  let nextId = 100;
  return {
    envir, ctx, p, sent,
    monster(def, x, y) {
      const m = new Monster(nextId++, def, envir, x, y, 0, 0);
      envir.add(m);
      return m;
    },
    cast(magicId, x, y, targetId = 0, now = 10_000, late = false) {
      return clientSpellXY(ctx, p, { ident: CM_SPELL, x, y, dir: 0, deliverAt: now, late, magicId, targetId }, now);
    },
    refIdents: () => ctx.refs.map((r) => r.m.ident),
  };
}

/** A worn item for useItems (index = StdItems.Idx, durability). */
export function wornItem(makeIndex: number, std: { index: number }, dura: number): UserItem {
  return { makeIndex, index: std.index, dura, duraMax: dura };
}
