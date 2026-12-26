// A GameContext for logic tests: records every sendRef, runs `later` callbacks on demand.
import { parseExpsIni } from '@mir2/shared/game/levels';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import type { Rng } from '@mir2/shared/util/rng';
import { makeGameData, type GameData } from '../data/gameData';
import type { GameContext, SpaceMoveEffect } from '../game/context';
import type { Creature } from '../game/creature';
import type { MagicEventGroup, MapEvent } from '../game/events';
import { Monster } from '../game/monster';
import type { Player } from '../game/player';
import { itemHideMessage, itemShowMessage } from '../game/drops';

export interface SentRef {
  from: Creature;
  m: GameMessage;
  includeSelf: boolean;
}

export interface FakeContext extends GameContext {
  refs: SentRef[];
  /** spaceMove calls (the fake always succeeds and puts the player on the cell, or (0, 0) for a random move). */
  moves: { p: Player; map: string; x: number | null; y: number | null; effect: SpaceMoveEffect }[];
  pending: { at: number; fn: (now: number) => void }[];
  events: MapEvent[];
  magicEvents: MagicEventGroup[];
  /** Monsters made by regenMonster. */
  spawned: Monster[];
  /** Runs every pending callback due at or before `now`, in time order. */
  runDue(now: number): void;
}

export const TEST_EXP = parseExpsIni('Level1=100\nLevel2=200\nLevel3=300\nLevel4=400\nHighLevelKillMonFixExp=1\n');

export function fakeContext(rng: Rng, data: GameData = makeGameData({ monsters: [], stdItems: [], exp: TEST_EXP })): FakeContext {
  let itemId = 1;
  let makeIndex = 1000;
  let nextMonsterId = 500;
  const ctx: FakeContext = {
    rng,
    data,
    refs: [],
    moves: [],
    pending: [],
    events: [],
    magicEvents: [],
    spawned: [],
    home: { map: '0', x: 20, y: 20 },
    spaceMove(p, map, x, y, _now, effect = false) {
      ctx.moves.push({ p, map, x, y, effect });
      p.envir.relocate(p, x ?? 0, y ?? 0);
      return true;
    },
    sendRef(from, m, includeSelf = false) {
      ctx.refs.push({ from, m, includeSelf });
    },
    sendItemRef(from, item, show) {
      ctx.refs.push({ from, m: show ? itemShowMessage(item) : itemHideMessage(item), includeSelf: true });
    },
    later(at, fn) {
      ctx.pending.push({ at, fn });
    },
    runDue(now) {
      ctx.pending.sort((a, b) => a.at - b.at);
      while (ctx.pending.length > 0 && ctx.pending[0].at <= now) {
        const p = ctx.pending.shift()!;
        p.fn(now);
      }
    },
    nextItemId: () => itemId++,
    nextEventId: () => itemId++,
    addEvent(e) {
      ctx.events.push(e);
    },
    eventAt(envir, x, y) {
      return ctx.events.find((e) => !e.closed && e.envir === envir && e.x === x && e.y === y) ?? null;
    },
    addMagicEvent(g) {
      ctx.magicEvents.push(g);
    },
    regenMonster(name, envir, x, y, now) {
      const def = data.monsters.get(name);
      if (!def) return null;
      // Like AddBaseObject's placement, but without the random roll: the cell, else the first free neighbour.
      const cells = [[0, 0], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]].map(([dx, dy]) => [x + dx!, y + dy!]);
      const at = cells.find(([cx, cy]) => envir.canWalk(cx!, cy!));
      if (!at) return null;
      const m = new Monster(nextMonsterId++, def, envir, at[0]!, at[1]!, 0, now);
      envir.add(m);
      ctx.spawned.push(m);
      return m;
    },
    nextMakeIndex: () => makeIndex++,
  };
  return ctx;
}
