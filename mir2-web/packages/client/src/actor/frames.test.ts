import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import { CLIENT_RACE_IMGS } from '@mir2/shared/game/monsters';
import {
  animationFrame,
  frameIndex,
  HA,
  HUMANFRAME,
  MA10,
  MA11,
  MA14,
  MA19,
  MA20,
  MA25,
  MA26,
  MA27,
  MA28,
  MA29,
  MA33,
  MA34,
  MA35,
  MA36,
  MA37,
  MA40,
  MA41,
  MA46,
  monsterFrames,
  monsterLibrary,
  monsterOffset,
  NPC_LIB,
  npcFrames,
  npcOffset,
} from './frames';

function loadNonEmptyFrames(lib: string): Set<number> {
  const dir = resolve(process.cwd(), 'packages/client/public/assets/libs', lib);
  const manifest = JSON.parse(readFileSync(resolve(dir, 'manifest.json'), 'utf8')) as LibraryManifest;
  const valid = new Set<number>();
  manifest.chunks.forEach((chunk, c) => {
    const idx = decodeAtlasIndex(new Uint8Array(readFileSync(resolve(dir, chunk.idx))));
    idx.entries.forEach((e, local) => {
      if (e.page !== EMPTY_PAGE) valid.add(c * manifest.chunkSize + local);
    });
  });
  return valid;
}

describe('frameIndex', () => {
  it('is offset + start + dir * (frame + skip) + n', () => {
    expect(frameIndex(HUMANFRAME * 1, HA.walk, 3, 2)).toBe(600 + 64 + 3 * 8 + 2);
    expect(frameIndex(0, HA.stand, 7, 3)).toBe(0 + 7 * 8 + 3);
    expect(frameIndex(0, MA10.walk, 1, 5)).toBe(64 + 8 + 5);
  });
});

describe('tables', () => {
  it('match Actor.pas HA and MA10 values, including rushLeft, rushRight, and spell', () => {
    expect(HUMANFRAME).toBe(600);
    expect(HA.stand).toEqual({ start: 0, frame: 4, skip: 4, ftime: 200 });
    expect(HA.rushLeft).toEqual({ start: 128, frame: 3, skip: 5, ftime: 120 });
    expect(HA.rushRight).toEqual({ start: 131, frame: 3, skip: 5, ftime: 120 });
    expect(HA.spell).toEqual({ start: 392, frame: 6, skip: 2, ftime: 60 });
    expect(HA.die).toEqual({ start: 536, frame: 4, skip: 4, ftime: 120 });
    expect(MA10.death).toEqual({ start: 272, frame: 1, skip: 0, ftime: 0 });
    expect(MA14.walk).toEqual({ start: 80, frame: 6, skip: 4, ftime: 160 });
    expect(MA14.digup).toEqual({ start: 340, frame: 10, skip: 0, ftime: 100 });
    expect(frameIndex(0, MA14.walk, 7, 5)).toBe(80 + 7 * 10 + 5);
  });
});

describe('animationFrame', () => {
  it('steps every ftime ms and wraps at frame count', () => {
    expect([0, 199, 200, 799, 800].map((t) => animationFrame(HA.stand, t))).toEqual([0, 0, 1, 3, 0]);
    expect(animationFrame(MA10.death, 5000)).toBe(0);
  });
});

describe('monsterLibrary', () => {
  it('maps appr div 10 to Mon{unit+1}, with Dragon and Effect exceptions', () => {
    expect(monsterLibrary(20)).toBe('mon3');
    expect(monsterLibrary(9)).toBe('mon1');
    expect(monsterLibrary(37)).toBe('mon4');
    expect(monsterLibrary(170)).toBe('mon18');
    expect(monsterLibrary(805)).toBe('dragon');
    expect(monsterLibrary(901)).toBe('effect');
  });
});

describe('monster tables and offsets (Actor.pas:825-940, 1015-1120)', () => {
  it('picks the table by RaceImg, including 23 -> MA14 (Skeleton) and 54 -> MA28 (Shinsu)', () => {
    expect(monsterFrames(11)).toBe(MA11);
    expect(monsterFrames(17)).toBe(MA14);
    expect(monsterFrames(18)).toBe(MA14);
    expect(monsterFrames(23)).toBe(MA14);
    expect(monsterFrames(19)).toBe(MA19);
    expect(monsterFrames(54)).toBe(MA28);
    expect(monsterFrames(10)).toBe(MA10);
    expect(monsterFrames(41)).toBe(MA20);
    expect(monsterFrames(33)).toBe(MA25);
    expect(monsterFrames(55)).toBe(MA29);
    expect(monsterFrames(60)).toBe(MA33);
    expect(monsterFrames(63)).toBe(MA34);
    expect(monsterFrames(78)).toBe(MA40);
    expect(monsterFrames(98)).toBe(MA27);
    expect(monsterFrames(99)).toBe(MA26);
    expect(monsterFrames(100)).not.toBeNull();
    expect(monsterFrames(101)).not.toBeNull();
    expect(monsterFrames(250)).toBeNull();
    for (const raceImg of CLIENT_RACE_IMGS) {
      expect(monsterFrames(raceImg), `CLIENT_RACE_IMGS ${raceImg}`).not.toBeNull();
    }
  });

  it('gives the research offsets and libraries of map-0, summon, M6 bosses, and castle structures', () => {
    const rows: [number, string, number][] = [
      [160, 'mon17', 0],
      [161, 'mon17', 360],
      [162, 'mon17', 720],
      [27, 'mon3', 2520],
      [26, 'mon3', 2160],
      [25, 'mon3', 1800],
      [37, 'mon4', 2520],
      [100, 'mon11', 0],
      [1, 'mon1', 280],
      [41, 'mon5', 600],
      [170, 'mon18', 0],
      [172, 'mon18', 920],
      [260, 'mon27', 0],
      [271, 'mon28', 350],
      [801, 'dragon', 80],
      [900, 'effect', 80],
      [901, 'effect', 168],
      [902, 'effect', 184],
      [903, 'effect', 200],
    ];
    for (const [appr, lib, off] of rows) expect([monsterLibrary(appr), monsterOffset(appr)]).toEqual([lib, off]);

    const effect = loadNonEmptyFrames('effect');
    for (const idx of [80, 141, 168, 169, 170, 171, 172, 184, 185, 186, 187, 188, 200, 201, 202, 203, 204]) {
      expect(effect.has(idx), `effect[${idx}]`).toBe(true);
    }
  });

  it('Skeleton (Appr 37, mon4 offset 2520) and Shinsu (Appr 170, mon18 offset 0) tables map to decoded atlas frames', () => {
    const mon4 = loadNonEmptyFrames('mon4');
    const skelOff = monsterOffset(37);
    for (let dir = 0; dir < 8; dir++) {
      for (const act of [MA14.stand, MA14.walk, MA14.attack, MA14.struck, MA14.die]) {
        for (let n = 0; n < act.frame; n++) {
          expect(mon4.has(frameIndex(skelOff, act, dir, n))).toBe(true);
        }
      }
    }
    for (let n = 0; n < MA14.digup!.frame; n++) {
      expect(mon4.has(skelOff + MA14.digup!.start + n)).toBe(true);
    }

    const mon18 = loadNonEmptyFrames('mon18');
    const shinsuOff = monsterOffset(170);
    for (let dir = 0; dir < 8; dir++) {
      for (const act of [MA28.stand, MA28.walk, MA28.attack, MA28.struck]) {
        for (let n = 0; n < act.frame; n++) {
          expect(mon18.has(frameIndex(shinsuOff, act, dir, n)), `MA28 dir ${dir} n ${n}`).toBe(true);
        }
      }
    }
    for (let n = 0; n < MA28.die.frame; n++) {
      expect(mon18.has(shinsuOff + MA28.die.start + n)).toBe(true);
      expect(mon18.has(shinsuOff + MA28.die.start + 40 + n)).toBe(true);
    }
    for (let n = 0; n < MA28.digup!.frame; n++) {
      expect(mon18.has(shinsuOff + MA28.digup!.start + n)).toBe(true);
    }
  });
});

describe('NPC tables and offsets (Actor.pas:336-380, 886-917, 1168-1216)', () => {
  it('exports NPC_LIB and selects MA35..MA46 by Appr', () => {
    expect(NPC_LIB).toBe('npc');
    expect(MA35.stand).toEqual({ start: 0, frame: 4, skip: 6, ftime: 200 });
    expect(MA35.attack).toEqual({ start: 30, frame: 10, skip: 0, ftime: 150 });
    expect(MA35.walk).toEqual(MA35.stand);
    expect(MA35.struck).toEqual(MA35.stand);
    expect(MA35.die).toEqual(MA35.stand);
    expect(MA35.death).toEqual({ start: 0, frame: 1, skip: 0, ftime: 0 });
    expect(MA36.attack).toEqual({ start: 30, frame: 20, skip: 0, ftime: 150 });
    expect(MA37.stand).toEqual({ start: 30, frame: 4, skip: 6, ftime: 200 });
    expect(MA37.attack).toEqual({ start: 30, frame: 4, skip: 6, ftime: 200 });
    expect(MA41.stand).toEqual({ start: 0, frame: 4, skip: 6, ftime: 200 });
    expect(MA41.attack).toEqual({ start: 0, frame: 4, skip: 6, ftime: 200 });
    expect(MA46.stand).toEqual({ start: 0, frame: 4, skip: 6, ftime: 200 });
    expect(MA46.attack).toEqual({ start: 0, frame: 4, skip: 6, ftime: 200 });

    for (const appr of [0, 1, 5, 15, 22, 26, 30, 51, 83, 999]) {
      expect(npcFrames(appr), `appr ${appr}`).toBe(MA35);
    }
    expect(npcFrames(23)).toBe(MA36);
    for (const appr of [24, 25, 27, 32]) expect(npcFrames(appr), `appr ${appr}`).toBe(MA37);
    for (const appr of [35, 38, 41, 48, 49, 50, 52, 53]) expect(npcFrames(appr), `appr ${appr}`).toBe(MA41);
    for (const appr of [42, 44, 47]) expect(npcFrames(appr), `appr ${appr}`).toBe(MA46);
  });

  it('matches GetNpcOffset across all cases 0..83 and defaults out-of-range to 0', () => {
    const cases: [number, number][] = [
      [-1, 0],
      [0, 0],
      [1, 60],
      [9, 540],
      [22, 1320],
      [23, 1380],
      [24, 1470],
      [25, 1530],
      [26, 1620],
      [27, 1650],
      [28, 1740],
      [31, 1920],
      [32, 1950],
      [33, 2040],
      [41, 2520],
      [42, 2580],
      [43, 2580],
      [44, 2640],
      [47, 2640],
      [48, 2700],
      [50, 2820],
      [51, 2880],
      [52, 2960],
      [53, 3020],
      [54, 3070],
      [57, 3250],
      [58, 3270],
      [59, 3290],
      [60, 3330],
      [61, 3350],
      [64, 3350],
      [65, 3430],
      [66, 3450],
      [67, 3500],
      [68, 3570],
      [69, 3610],
      [74, 3710],
      [75, 3730],
      [76, 3810],
      [77, 3850],
      [80, 3910],
      [81, 4070],
      [82, 4110],
      [83, 4150],
      [84, 0],
    ];
    for (const [appr, expected] of cases) {
      expect(npcOffset(appr), `appr ${appr}`).toBe(expected);
    }
  });
});
