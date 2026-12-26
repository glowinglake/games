// 自动挂机 (autoHunt.ts, not Delphi): server-side auto-hunt for human heroes.
import { describe, expect, it } from 'vitest';
import { MAX_BAG_ITEMS } from '@mir2/shared/game/items';
import { SKILL_FIRESWORD, SKILL_LIGHTENING, SKILL_SHIELD, type MagicDef } from '@mir2/shared/game/magic';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_WALK, SM_ACTION_FAIL, SM_ACTION_GOOD, SM_AUTO_HUNT, SM_DELITEMS, SM_HIT, SM_RUN, SM_SPELL, SM_WALK,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, SCARECROW, STD_POTION_HP, STD_SWORD, stdRow } from '../testing/monsterDefs';
import { AUTO_HUNT_LOOT_MIN_VALUE, autoHuntItemValue, isAutoHuntLoot, tryAutoHuntEscape } from './autoHunt';
import { AUTO_HUNT_MANUAL_PAUSE_MS, type CharacterState } from './player';
import { World } from './world';

const TULONG = stdRow({ index: 501, name: '屠龙', stdMode: 5, shape: 1, weight: 20, price: 38_000, dc: 5, dc2: 35, needLevel: 34 });
const JINTIAO = stdRow({ index: 502, name: '金条', stdMode: 47, shape: 0, weight: 1, price: 100 });
const CAIJUE = stdRow({ index: 503, name: '裁决之杖', stdMode: 5, shape: 1, weight: 20, price: 25_000, dc: 0, dc2: 30, needLevel: 30 });
const RANDOM_STONE = stdRow({ index: 504, name: '随机传送石', stdMode: 2, shape: 2, weight: 1, price: 10_000 });
const ESCAPE_SCROLL = stdRow({ index: 505, name: '地牢逃脱卷', stdMode: 3, shape: 1, weight: 1, price: 500 });

const TEST_MAGICS: MagicDef[] = [
  {
    id: SKILL_LIGHTENING, name: '雷电术', effectType: 7, effect: 9, spell: 12, power: 28, maxPower: 28,
    defSpell: 6, defPower: 14, defMaxPower: 14, job: 1, needLevel: [17, 20, 23], maxTrain: [80, 200, 350], delay: 100,
  },
  {
    id: SKILL_SHIELD, name: '魔法盾', effectType: 4, effect: 29, spell: 20, power: 0, maxPower: 0,
    defSpell: 30, defPower: 0, defMaxPower: 0, job: 1, needLevel: [31, 34, 38], maxTrain: [300, 700, 1000], delay: 0,
  },
  {
    id: SKILL_FIRESWORD, name: '烈火剑法', effectType: 0, effect: 24, spell: 0, power: 0, maxPower: 0,
    defSpell: 7, defPower: 0, defMaxPower: 0, job: 0, needLevel: [35, 37, 40], maxTrain: [200, 400, 600], delay: 0,
  },
];

function makeWorld(opts: { mapInfoRaw?: string; autoPickup?: boolean; autoFireSword?: boolean } = {}) {
  const mapInfo = parseMapInfo(opts.mapInfoRaw ?? '[0 比奇省 0]\n[1 毒蛇山谷 0]\n');
  const data = Object.assign(
    makeGameData({
      monsters: [SCARECROW],
      stdItems: [...ALL_TEST_ITEMS, TULONG, JINTIAO, CAIJUE, RANDOM_STONE, ESCAPE_SCROLL],
      exp: TEST_EXP,
      magics: TEST_MAGICS,
    }),
    { mapInfo },
  );
  return new World({
    loadMap: () => parseMap(buildMapBytes(60, 60)),
    home: { map: '0', x: 10, y: 10 },
    rng: createRng(11),
    data,
    autoPickup: opts.autoPickup ?? true,
    autoFireSword: opts.autoFireSword ?? true,
  });
}

describe('autoHunt (自动挂机)', () => {
  it('hunts monsters across the entire current map and echoes SM_WALK/SM_RUN/SM_HIT to self without SM_ACTION_GOOD/FAIL', () => {
    const w = makeWorld();
    const sent: GameMessage[] = [];
    const ch: CharacterState = {
      name: 'Hero', account: 'a', job: 0, sex: 0, hair: 1, level: 35,
      useItems: [null, { makeIndex: 1, index: STD_SWORD.index, dura: 4000, duraMax: 4000 }],
    };
    const p = w.enter(ch, { map: '0', x: 5, y: 5, dir: 2 }, (m) => sent.push(m), 0);
    // Far monster (> 12 cells view range) on the same map.
    const m = w.spawnTestMonster('稻草人', '0', 30, 5, 0, { hp: 30 })!;
    sent.length = 0;
    p.autoHunt = { enabled: true, escapeHp: 0 };

    let now = 0;
    for (let i = 0; i < 400 && !m.death; i++) w.tick((now += 100));

    expect(m.death).toBe(true);
    expect(p.envir.name).toBe('0');
    expect(sent.some((msg) => (msg.ident === SM_WALK || msg.ident === SM_RUN) && msg.recog === p.id)).toBe(true);
    expect(sent.some((msg) => msg.ident === SM_HIT && msg.recog === p.id)).toBe(true);
    expect(sent.some((msg) => msg.ident === SM_ACTION_GOOD || msg.ident === SM_ACTION_FAIL)).toBe(false);
  });

  it('never steps onto a map gate even when a gate sits directly between the hero and a monster', () => {
    // Wall of gates across x = 15 (except y = 12..14) blocking the straight line at y = 10.
    const gates = Array.from({ length: 5 }, (_, k) => `0 15,${8 + k} -> 1 10,10`).join('\n');
    const w = makeWorld({ mapInfoRaw: `[0 比奇省 0]\n[1 毒蛇山谷 0]\n${gates}\n` });
    const p = w.enter({ name: 'NoGate', account: 'a', job: 0, sex: 0, hair: 1, level: 35 }, { map: '0', x: 10, y: 10, dir: 2 }, () => {}, 0);
    const m = w.spawnTestMonster('稻草人', '0', 20, 10, 0, { hp: 20 })!;
    p.autoHunt = { enabled: true, escapeHp: 0 };

    let now = 0;
    for (let i = 0; i < 300 && !m.death; i++) w.tick((now += 100));

    expect(m.death).toBe(true);
    expect(p.envir.name).toBe('0');
  });

  it('only picks up gold and items worth >= 1M (both loot-walking and underfoot autoPickup) and respects full bag', () => {
    expect(autoHuntItemValue(TULONG)).toBe(5_000_000);
    expect(autoHuntItemValue(JINTIAO)).toBe(1_000_000);
    expect(autoHuntItemValue(CAIJUE)).toBe(700_000);
    expect(autoHuntItemValue(STD_POTION_HP)).toBeLessThan(AUTO_HUNT_LOOT_MIN_VALUE);

    const w = makeWorld({ autoPickup: true });
    const p = w.enter({ name: 'Looter', account: 'a', job: 0, sex: 0, hair: 1, level: 40, gold: 0 }, { map: '0', x: 10, y: 10, dir: 2 }, () => {}, 0);
    p.autoHunt = { enabled: true, escapeHp: 0 };

    // Drop cheap item on own cell, gold at (12, 10), 屠龙 at (14, 10), 裁决之杖 (700k < 1M) at (11, 10).
    p.envir.addItem({ id: 1, x: 10, y: 10, name: STD_POTION_HP.name, count: 1, looks: 0, owner: null, dropper: null, dropTick: 0, addTime: 0, item: { makeIndex: 10, index: STD_POTION_HP.index, dura: 1, duraMax: 1 } }, 10, 10, 0);
    p.envir.addItem({ id: 2, x: 11, y: 10, name: CAIJUE.name, count: 1, looks: 0, owner: null, dropper: null, dropTick: 0, addTime: 0, item: { makeIndex: 11, index: CAIJUE.index, dura: 100, duraMax: 100 } }, 11, 10, 0);
    p.envir.addItem({ id: 3, x: 12, y: 10, name: '金币', count: 500, looks: 0, owner: null, dropper: null, dropTick: 0, addTime: 0, item: null }, 12, 10, 0);
    p.envir.addItem({ id: 4, x: 14, y: 10, name: TULONG.name, count: 1, looks: 0, owner: null, dropper: null, dropTick: 0, addTime: 0, item: { makeIndex: 12, index: TULONG.index, dura: 30000, duraMax: 30000 } }, 14, 10, 0);

    let now = 0;
    for (let i = 0; i < 120; i++) w.tick((now += 100));

    expect(p.gold).toBe(500);
    expect(p.bag.map((u) => p.stdItem(u.index)?.name)).toEqual(['屠龙']);
    // Cheap drops stay on the ground untouched.
    expect(p.envir.itemAt(10, 10)?.name).toBe(STD_POTION_HP.name);
    expect(p.envir.itemAt(11, 10)?.name).toBe(CAIJUE.name);

    // Full bag still allows gold, skips non-gold even if >= 1M.
    while (p.bag.length < MAX_BAG_ITEMS) p.bag.push({ makeIndex: 100 + p.bag.length, index: STD_POTION_HP.index, dura: 1, duraMax: 1 });
    const dropGold = { id: 5, x: 10, y: 10, name: '金币', count: 100, looks: 0, owner: null, dropper: null, dropTick: 0, addTime: 0, item: null };
    const dropTulong = { id: 6, x: 10, y: 10, name: TULONG.name, count: 1, looks: 0, owner: null, dropper: null, dropTick: 0, addTime: 0, item: { makeIndex: 999, index: TULONG.index, dura: 30000, duraMax: 30000 } };
    expect(isAutoHuntLoot(w as never, p, dropGold, now)).toBe(true);
    expect(isAutoHuntLoot(w as never, p, dropTulong, now)).toBe(false);
  });

  it('escapes at low HP with 随机传送石 (kept) or 地牢逃脱卷 (consumed on NORANDOMMOVE map) and stops auto-hunt', () => {
    const w = makeWorld({ mapInfoRaw: '[0 比奇省 0]\n[1 禁飞区 0] NORANDOMMOVE\n' });
    const sent: GameMessage[] = [];
    const p = w.enter(
      {
        name: 'Escaper', account: 'a', job: 1, sex: 0, hair: 1, level: 36,
        bag: [
          { makeIndex: 10, index: RANDOM_STONE.index, dura: 50000, duraMax: 50000 },
          { makeIndex: 11, index: ESCAPE_SCROLL.index, dura: 1, duraMax: 1 },
        ],
      },
      { map: '0', x: 20, y: 20, dir: 2 },
      (m) => sent.push(m),
      0,
    );
    p.autoHunt = { enabled: true, escapeHp: 30 };
    p.hp = Math.floor(p.maxHp * 0.2);
    sent.length = 0;

    expect(tryAutoHuntEscape(w as never, p, 1000)).toBe(true);
    expect(p.autoHunt.enabled).toBe(false);
    // Stone stayed in bag!
    expect(p.bag.map((u) => u.makeIndex)).toEqual([10, 11]);
    const stopMsg = sent.find((m) => m.ident === SM_AUTO_HUNT);
    expect(stopMsg?.param).toBe(0);
    expect(decodeString(stopMsg!.body)).toContain('随机传送石');

    // On a NORANDOMMOVE map, skips 随机传送石 and consumes 地牢逃脱卷 to escape home.
    w.spaceMove(p, '1', 20, 20, 2000);
    p.autoHunt = { enabled: true, escapeHp: 30 };
    p.hp = Math.floor(p.maxHp * 0.2);
    sent.length = 0;
    expect(tryAutoHuntEscape(w as never, p, 3000)).toBe(true);
    expect(p.envir.name).toBe('0');
    expect(p.autoHunt.enabled).toBe(false);
    expect(p.bag.map((u) => u.makeIndex)).toEqual([10]);
    expect(sent.some((m) => m.ident === SM_DELITEMS)).toBe(true);
  });

  it('stops auto-hunt on death and on logout, while manual input pauses briefly and resumes automatically', () => {
    const w = makeWorld();
    const sent: GameMessage[] = [];
    const p = w.enter({ name: 'Manual', account: 'a', job: 0, sex: 0, hair: 1, level: 35 }, { map: '0', x: 10, y: 10, dir: 2 }, (m) => sent.push(m), 0);
    const m = w.spawnTestMonster('稻草人', '0', 18, 10, 0, { hp: 5000 })!;
    p.autoHunt = { enabled: true, escapeHp: 0 };

    // Manual CM_WALK pauses auto-hunt for AUTO_HUNT_MANUAL_PAUSE_MS without turning it off.
    p.enqueue(CM_WALK, 9, 10, 6, 1000);
    expect(p.autoHunt.enabled).toBe(true);
    expect(p.autoHuntPauseUntil).toBe(1000 + AUTO_HUNT_MANUAL_PAUSE_MS);
    w.tick(1000);
    expect(p.x).toBe(9);
    // During pause window, auto-hunt does not move toward the monster.
    w.tick(1500);
    w.tick(2000);
    expect(p.x).toBe(9);
    // After pause expires, auto-hunt resumes and approaches/hits the monster.
    let now = 2500;
    for (let i = 0; i < 60 && m.hp === 5000; i++) w.tick((now += 100));
    expect(m.hp).toBeLessThan(5000);

    // Death stops auto-hunt and notifies client.
    sent.length = 0;
    p.hp = 0;
    w.tick((now += 300));
    w.tick((now += 100));
    expect(p.autoHunt.enabled).toBe(false);
    expect(sent.some((msg) => msg.ident === SM_AUTO_HUNT && msg.param === 0)).toBe(true);

    // Logout disables auto-hunt.
    p.autoHunt.enabled = true;
    w.leave(p);
    expect(p.autoHunt.enabled).toBe(false);
  });

  it('casts wizard spells (SM_SPELL echoed) and never toggles off human warrior autoFireSword', () => {
    const w = makeWorld({ autoFireSword: true });
    const wizSent: GameMessage[] = [];
    const wiz = w.enter(
      {
        name: 'WizAuto', account: 'a', job: 1, sex: 0, hair: 1, level: 36,
        magics: [
          { id: SKILL_LIGHTENING, level: 3, train: 0, key: 0 },
          { id: SKILL_SHIELD, level: 3, train: 0, key: 0 },
        ],
      },
      { map: '0', x: 10, y: 10, dir: 2 },
      (m) => wizSent.push(m),
      0,
    );
    const m = w.spawnTestMonster('稻草人', '0', 14, 10, 0, { hp: 500 })!;
    wiz.autoHunt = { enabled: true, escapeHp: 0 };
    wizSent.length = 0;
    let now = 0;
    for (let i = 0; i < 60 && m.hp === 500; i++) w.tick((now += 100));
    expect(m.hp).toBeLessThan(500);
    expect(wizSent.some((msg) => msg.ident === SM_SPELL && msg.recog === wiz.id)).toBe(true);

    // Warrior with autoFireSword ON keeps autoFireSword ON while auto-hunting.
    const war = w.enter(
      {
        name: 'WarAuto', account: 'b', job: 0, sex: 0, hair: 1, level: 40,
        magics: [{ id: SKILL_FIRESWORD, level: 3, train: 0, key: 0 }],
      },
      { map: '0', x: 20, y: 20, dir: 2 },
      () => {},
      now,
    );
    war.autoFireSword = true;
    war.fireHitSkill = false;
    war.latestFireHitTick = -999_999;
    w.spawnTestMonster('稻草人', '0', 21, 20, 0, { hp: 5000 });
    war.autoHunt = { enabled: true, escapeHp: 0 };
    for (let i = 0; i < 40; i++) w.tick((now += 100));
    expect(war.autoFireSword).toBe(true);
  });
});
