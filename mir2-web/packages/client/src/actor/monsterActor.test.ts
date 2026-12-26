import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import { makeMonsterFeature } from '@mir2/shared/game/monsters';
import { RCC_MERCHANT } from '@mir2/shared/protocol/idents';
import { MA14, MA28, MA35, MA36, MA37, MA41, MA46, NPC_LIB } from './frames';
import { MonsterActor } from './monsterActor';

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

const SKELETON = makeMonsterFeature(23, 0, 37);
const SHINSU = makeMonsterFeature(54, 0, 170);

describe('MonsterActor summons (Skeleton RaceImg 23 & Shinsu RaceImg 54)', () => {
  it('resolves every Skeleton action across all 8 directions to non-empty mon4 frames', () => {
    const mon4 = loadNonEmptyFrames('mon4');
    for (let dir = 0; dir < 8; dir++) {
      const m = new MonsterActor(1, 10, 10, dir, SKELETON, 0);
      expect([m.library, m.offset, m.table]).toEqual(['mon4', 2520, MA14]);
      expect(mon4.has(m.bodyIndex(m.frame(0)))).toBe(true);

      // digup
      m.enqueue({ action: 'digup', x: 10, y: 10, dir });
      m.moveTick(100);
      for (let f = 0; f < 10; f++) {
        m.update(100 + f * 100);
        expect(mon4.has(m.bodyIndex(m.frame(100 + f * 100)))).toBe(true);
      }
      m.update(1100);

      // walk
      m.enqueue({ action: 'walk', x: 11, y: 10, dir });
      for (let step = 0; step < 6; step++) {
        m.moveTick(1200 + step * 100);
        expect(mon4.has(m.bodyIndex(m.frame(1200 + step * 100)))).toBe(true);
      }
      m.moveTick(1800);

      // attack + struck + die
      m.enqueue({ action: 'hit', x: 11, y: 10, dir });
      m.moveTick(1900);
      for (let f = 0; f < 6; f++) {
        m.update(1900 + f * 100);
        expect(mon4.has(m.bodyIndex(m.frame(1900 + f * 100)))).toBe(true);
      }
      m.update(2500);

      m.enqueue({ action: 'struck', x: 11, y: 10, dir });
      m.moveTick(2600);
      expect(mon4.has(m.bodyIndex(m.frame(2600)))).toBe(true);
      m.update(3000);

      m.enqueue({ action: 'die', x: 11, y: 10, dir });
      m.moveTick(3100);
      for (let f = 0; f < 10; f++) {
        m.update(3100 + f * 120);
        expect(mon4.has(m.bodyIndex(m.frame(3100 + f * 120)))).toBe(true);
      }
      m.update(4300);
      expect(mon4.has(m.bodyIndex(m.frame(5000)))).toBe(true);
    }
  });

  it('resolves every Shinsu action across all 8 directions to non-empty mon18 frames', () => {
    const mon18 = loadNonEmptyFrames('mon18');
    for (let dir = 0; dir < 8; dir++) {
      const m = new MonsterActor(2, 10, 10, dir, SHINSU, 0);
      expect([m.library, m.offset, m.table]).toEqual(['mon18', 0, MA28]);
      expect(mon18.has(m.bodyIndex(m.frame(0)))).toBe(true);

      // digup
      m.enqueue({ action: 'digup', x: 10, y: 10, dir });
      m.moveTick(100);
      for (let f = 0; f < 10; f++) {
        m.update(100 + f * 100);
        expect(mon18.has(m.bodyIndex(m.frame(100 + f * 100)))).toBe(true);
      }
      m.update(1100);

      // walk & backstep
      m.enqueue({ action: 'walk', x: 11, y: 10, dir });
      for (let step = 0; step < 6; step++) {
        m.moveTick(1200 + step * 100);
        expect(mon18.has(m.bodyIndex(m.frame(1200 + step * 100)))).toBe(true);
      }
      m.moveTick(1800);

      m.enqueue({ action: 'backstep', x: 10, y: 10, dir });
      for (let step = 0; step < 3; step++) {
        m.moveTick(1900 + step * 100);
        expect(mon18.has(m.bodyIndex(m.frame(1900 + step * 100)))).toBe(true);
      }
      m.moveTick(2200);

      // attack, struck, die, corpse
      m.enqueue({ action: 'hit', x: 10, y: 10, dir });
      m.moveTick(2300);
      for (let f = 0; f < 6; f++) {
        m.update(2300 + f * 100);
        expect(mon18.has(m.bodyIndex(m.frame(2300 + f * 100)))).toBe(true);
      }
      m.update(2900);

      m.enqueue({ action: 'struck', x: 10, y: 10, dir });
      m.moveTick(3000);
      expect(mon18.has(m.bodyIndex(m.frame(3000)))).toBe(true);
      m.update(3400);

      m.enqueue({ action: 'die', x: 10, y: 10, dir });
      m.moveTick(3500);
      for (let f = 0; f < 10; f++) {
        m.update(3500 + f * 120);
        expect(mon18.has(m.bodyIndex(m.frame(3500 + f * 120))), `dir ${dir} die frame ${f}`).toBe(true);
      }
      m.update(4700);
      expect(mon18.has(m.bodyIndex(m.frame(5000))), `dir ${dir} corpse`).toBe(true);
    }
  });
});

describe('MonsterActor NPCs (RCC_MERCHANT = 50, Actor.pas:336-380, 2893-2895)', () => {
  it('routes RCC_MERCHANT to npc library, npcOffset, and npcFrames', () => {
    const smith = new MonsterActor(10, 297, 612, 0, makeMonsterFeature(RCC_MERCHANT, 0, 0), 0);
    expect([smith.library, smith.offset, smith.table]).toEqual([NPC_LIB, 0, MA35]);

    const potion = new MonsterActor(11, 291, 610, 1, makeMonsterFeature(RCC_MERCHANT, 0, 1), 0);
    expect([potion.library, potion.offset, potion.table]).toEqual([NPC_LIB, 60, MA35]);

    const npc23 = new MonsterActor(12, 10, 10, 2, makeMonsterFeature(RCC_MERCHANT, 0, 23), 0);
    expect([npc23.library, npc23.offset, npc23.table]).toEqual([NPC_LIB, 1380, MA36]);

    const npc27 = new MonsterActor(13, 10, 10, 2, makeMonsterFeature(RCC_MERCHANT, 0, 27), 0);
    expect([npc27.library, npc27.offset, npc27.table]).toEqual([NPC_LIB, 1650, MA37]);

    const board = new MonsterActor(14, 10, 10, 2, makeMonsterFeature(RCC_MERCHANT, 0, 49), 0);
    expect([board.library, board.offset, board.table]).toEqual([NPC_LIB, 2760, MA41]);

    const npc42 = new MonsterActor(15, 10, 10, 2, makeMonsterFeature(RCC_MERCHANT, 0, 42), 0);
    expect([npc42.library, npc42.offset, npc42.table]).toEqual([NPC_LIB, 2580, MA46]);
  });

  it('uses dir % 3 for stand/turn across all 8 dirs and slot 0 for hit (MA35 frames 30..39)', () => {
    for (let dir = 0; dir < 8; dir++) {
      const npc = new MonsterActor(20 + dir, 291, 610, dir, makeMonsterFeature(RCC_MERCHANT, 0, 1), 0);
      const slot = dir % 3;
      // Stand cycles 4 frames every 500 ms with stride 10 (frame 4 + skip 6)
      expect(npc.frame(0)).toBe(slot * 10 + 0);
      expect(npc.frame(500)).toBe(slot * 10 + 1);
      expect(npc.frame(1000)).toBe(slot * 10 + 2);
      expect(npc.frame(1500)).toBe(slot * 10 + 3);
      expect(npc.bodyIndex(npc.frame(0))).toBe(60 + slot * 10);

      // Turn also wraps dir % 3
      const nextDir = (dir + 5) % 8;
      npc.enqueue({ action: 'turn', x: 291, y: 610, dir: nextDir });
      npc.moveTick(2000);
      expect(npc.action).toBe('turn');
      expect(npc.frame(2000)).toBe((nextDir % 3) * 10 + 0);
      npc.update(2000 + 200 * 4);
      expect(npc.isIdle()).toBe(true);

      // Attack (hit) plays MA35 attack frames 30..39 using dir slot 0 regardless of actor dir
      npc.enqueue({ action: 'hit', x: 291, y: 610, dir: nextDir });
      npc.moveTick(3000);
      expect(npc.action).toBe('hit');
      for (let f = 0; f < 10; f++) {
        npc.update(3000 + f * 150);
        expect(npc.frame(3000 + f * 150)).toBe(30 + f);
        expect(npc.bodyIndex(npc.frame(3000 + f * 150))).toBe(60 + 30 + f);
      }
      npc.update(3000 + 10 * 150);
      expect(npc.isIdle()).toBe(true);
    }
  });
});
