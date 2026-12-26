import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { ET_FIRE, ET_HOLYCURTAIN, SM_HIDEEVENT, SM_SHOWEVENT, SM_STRUCK } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { castSetup, CAST_DATA } from '../testing/castSetup';
import { HALF_ORC } from '../testing/monsterDefs';
import { breakHolySeize, makeEvent, magicEventDone, openHolySeize, runEvent } from './events';
import { World } from './world';

describe('Fire Wall (Magic.pas:522-529, MagMakeFireCross 1135-1169; TFireBurnEvent Event.pas:226-266)', () => {
  it('makes 5 fire events around the aimed cell with GetPower(10) + GetRPow(MC) shr 1 seconds and the MC power (a bot)', () => {
    // Level 24 wizard: MC 2-3. Damage Round(3/4) + 3 + 2 + Random(3) = 6; time Round(2.5) + 3 = 5 + (Random(2) + 2) shr 1 = 6 s.
    const s = castSetup({ rng: scriptedRng([0, 1, 0]), level: 24, magics: [{ id: 22, level: 0, train: 0, key: 0 }] });
    s.p.bot = true; // a bot keeps the Delphi plus of 5 and the Delphi time
    s.cast(22, 14, 10);
    expect(s.ctx.events.map((e) => [e.x, e.y, e.type, e.durationMs, e.damage, e.owner === s.p])).toEqual([
      [14, 9, ET_FIRE, 6000, 6, true], [13, 10, ET_FIRE, 6000, 6, true], [14, 10, ET_FIRE, 6000, 6, true],
      [15, 10, ET_FIRE, 6000, 6, true], [14, 11, ET_FIRE, 6000, 6, true],
    ]);
    expect(s.p.magics[0].train).toBe(1);
  });

  it('a player wizard gets a 7x7 wall of fire on walkable cells that lasts 7 times as long (not on a blocked cell)', () => {
    const s = castSetup({
      rng: scriptedRng([0, 1, 0]), level: 24, magics: [{ id: 22, level: 0, train: 0, key: 0 }], cells: { '13,8': { bkImg: 0x8000 } },
    });
    s.cast(22, 14, 10);
    const cells = new Set(s.ctx.events.map((e) => `${e.x},${e.y}`));
    expect(s.ctx.events).toHaveLength(48); // 49 cells, the blocked (13,8) skipped
    expect(cells.has('13,8')).toBe(false);
    expect(['11,7', '17,13', '14,9', '14,10'].every((c) => cells.has(c))).toBe(true);
    expect(cells.has('18,10')).toBe(false); // 4 cells away: outside
    expect(new Set(s.ctx.events.map((e) => [e.durationMs, e.damage].join()))).toEqual(new Set(['42000,6'])); // 6 s x 7
  });

  it('burns every proper target on its cell at once, then every 3 s, and closes after its time', () => {
    const s = castSetup({ rng: scriptedRng([0, 0, 0, 0]) });
    const orc = s.monster(HALF_ORC, 14, 10);
    const e = makeEvent(1, s.envir, 14, 10, ET_FIRE, 6000, 10_000);
    e.damage = 6;
    e.owner = s.p;
    runEvent(s.ctx, e, 10_501);
    expect(orc.hp).toBe(24);
    runEvent(s.ctx, e, 11_001);
    expect(orc.hp).toBe(24);
    runEvent(s.ctx, e, 13_502);
    expect(orc.hp).toBe(18);
    expect(e.closed).toBe(false);
    runEvent(s.ctx, e, 16_001);
    expect(e.closed).toBe(true);
    expect(s.refIdents().filter((i) => i === SM_STRUCK)).toHaveLength(2);
  });
});

describe('Trap Hexagon groups and the hold (UsrEngn.pas:2706-2745, ObjBase.pas:21604-21616)', () => {
  it('a group ends when its time passes or no held monster is left', () => {
    const s = castSetup({ rng: createRng(1) });
    const orc = s.monster(HALF_ORC, 14, 10);
    openHolySeize(orc, 5000, 0);
    const g = { creatures: [orc], startTick: 0, durationMs: 5000, events: [] };
    expect(magicEventDone(g, 4000)).toBe(false);
    breakHolySeize(orc);
    expect(magicEventDone(g, 4000)).toBe(true);
  });
});

describe('World events', () => {
  it('shows an event to players in view, hides it when it closes, and shows it to a player that comes into view', () => {
    const w = new World({ loadMap: () => parseMap(buildMapBytes(60, 60)), home: { map: '0', x: 10, y: 10 }, rng: createRng(2), data: CAST_DATA });
    const near: GameMessage[] = [];
    const later: GameMessage[] = [];
    const a = w.enter({ name: 'Near', account: 'a', job: 1, sex: 0, hair: 3, level: 1 }, { map: '0', x: 10, y: 10, dir: 0 }, (m) => near.push(m), 0);
    w.addEvent(makeEvent(w.nextEventId(), a.envir, 12, 12, ET_HOLYCURTAIN, 2000, 0));
    expect(near.filter((m) => m.ident === SM_SHOWEVENT).map((m) => [m.param, m.tag, m.series])).toEqual([[12, 12, ET_HOLYCURTAIN]]);
    w.enter({ name: 'Later', account: 'b', job: 1, sex: 0, hair: 3, level: 1 }, { map: '0', x: 20, y: 20, dir: 0 }, (m) => later.push(m), 100);
    for (let t = 100; t <= 1200; t += 10) w.tick(t);
    expect(later.filter((m) => m.ident === SM_SHOWEVENT)).toHaveLength(1);
    for (let t = 1210; t <= 2600; t += 10) w.tick(t);
    expect(near.filter((m) => m.ident === SM_HIDEEVENT)).toHaveLength(1);
    expect(later.filter((m) => m.ident === SM_HIDEEVENT)).toHaveLength(1);
    expect(w.events).toEqual([]);
  });
});
