// 魔法恢复 (not Delphi): wizard passive skill (levels 0..3) that gives back 25/33/50/67 % of spell damage dealt as MP and
// 5/7/9/12 % as HP; every human wizard gets it on login.
import { describe, expect, it } from 'vitest';
import {
  SKILL_EARTHFIRE, SKILL_LIGHTENING, SKILL_MANA_RECOVER, SKILL_SNOWWIND, type MagicDef, type UserMagic,
} from '@mir2/shared/game/magic';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { CM_SPELL, SM_HEALTHSPELLCHANGED, SM_MAGIC_LVEXP } from '@mir2/shared/protocol/idents';
import { makeLong } from '@mir2/shared/util/delphi';
import { createRng } from '@mir2/shared/util/rng';
import { EXTRA_MAGICS, MANA_RECOVER_SKILL } from '../data/customMagics';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { SCARECROW, STD_SWORD } from '../testing/monsterDefs';
import type { CharacterState } from './player';
import { clientSpellXY } from './spell';
import { magStruck, manaRecover } from './status';
import { World } from './world';

const MANA_RECOVER_DEF = EXTRA_MAGICS.find((m) => m.name === MANA_RECOVER_SKILL)!;

const TEST_MAGICS: MagicDef[] = [
  {
    id: SKILL_LIGHTENING, name: '雷电术', effectType: 7, effect: 9, spell: 12, power: 28, maxPower: 28,
    defSpell: 6, defPower: 14, defMaxPower: 14, job: 1, needLevel: [17, 20, 23], maxTrain: [80, 200, 350], delay: 100,
  },
  {
    id: SKILL_EARTHFIRE, name: '火墙', effectType: 4, effect: 20, spell: 20, power: 24, maxPower: 24,
    defSpell: 25, defPower: 12, defMaxPower: 12, job: 1, needLevel: [24, 28, 33], maxTrain: [400, 1000, 2000], delay: 120,
  },
  {
    id: SKILL_SNOWWIND, name: '冰咆哮', effectType: 2, effect: 31, spell: 12, power: 28, maxPower: 28,
    defSpell: 30, defPower: 14, defMaxPower: 14, job: 1, needLevel: [35, 37, 40], maxTrain: [400, 800, 1200], delay: 60,
  },
  { ...MANA_RECOVER_DEF, maxTrain: [4, 4, 4] },
];

function setup(opts: { name?: string; level?: number; magics?: UserMagic[]; bot?: boolean; job?: number } = {}) {
  const data = makeGameData({ monsters: [SCARECROW], stdItems: [STD_SWORD], exp: TEST_EXP, magics: TEST_MAGICS });
  const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(7), data });
  const ch: CharacterState = {
    name: opts.name ?? 'Wiz', account: 'a', job: opts.job ?? 1, sex: 0, hair: 1, level: opts.level ?? 36,
    magics: opts.magics ?? [],
  };
  const sent: GameMessage[] = [];
  const p = w.enter(ch, { map: '0', x: 10, y: 10, dir: 2 }, (m) => sent.push(m), 0, opts.bot ?? false);
  return { w, p, sent, ctx: w as never };
}

describe('魔法恢复 (not Delphi)', () => {
  it('gives back 25/33/50/67 % of spell damage as MP and 5/7/9/12 % as HP, capped, and notifies the client', () => {
    const mp = [105, 138, 210, 281]; // 420 x 25, 33, 50, 67 %
    const hp = [21, 29, 37, 50]; // 420 x 5, 7, 9, 12 %
    for (let lv = 0; lv <= 3; lv++) {
      const { w, p, sent, ctx } = setup({ magics: [{ id: SKILL_MANA_RECOVER, level: lv, train: 0, key: 0 }] });
      const m = w.spawnTestMonster('稻草人', '0', 12, 10, 0, { hp: 10_000 })!;
      p.mp = 100;
      p.hp = 1;
      sent.length = 0;
      expect(manaRecover(ctx, p, m, 420, 1000)).toBe(mp[lv]);
      expect(p.mp).toBe(Math.min(p.maxMp, 100 + mp[lv]));
      expect(p.hp).toBe(1 + hp[lv]);
      expect(sent.some((msg) => msg.ident === SM_HEALTHSPELLCHANGED && msg.tag === p.mp)).toBe(true);
    }

    const { w, p, ctx } = setup({ magics: [{ id: SKILL_MANA_RECOVER, level: 3, train: 0, key: 0 }] });
    const m = w.spawnTestMonster('稻草人', '0', 12, 10, 0, { hp: 10_000 })!;
    p.mp = p.maxMp - 5;
    manaRecover(ctx, p, m, 100, 1000);
    expect(p.mp).toBe(p.maxMp);
  });

  it('does nothing without the skill, for 0 damage, or when dead', () => {
    const { w, p, ctx } = setup({ bot: true });
    const m = w.spawnTestMonster('稻草人', '0', 12, 10, 0, { hp: 10_000 })!;
    p.mp = 50;
    expect(manaRecover(ctx, p, m, 200, 1000)).toBe(0);
    expect(p.mp).toBe(50);

    const learned = setup({ magics: [{ id: SKILL_MANA_RECOVER, level: 3, train: 0, key: 0 }] });
    const m2 = learned.w.spawnTestMonster('稻草人', '0', 12, 10, 0, { hp: 10_000 })!;
    learned.p.mp = 50;
    expect(manaRecover(learned.ctx, learned.p, m2, 0, 1000)).toBe(0);
    learned.p.death = true;
    expect(manaRecover(learned.ctx, learned.p, m2, 200, 1000)).toBe(0);
    expect(learned.p.mp).toBe(50);
  });

  it('trains from level 0 to level 3 on monster spell damage (and does not train on PvP hits)', () => {
    const { w, p, sent, ctx } = setup({ level: 36, magics: [{ id: SKILL_MANA_RECOVER, level: 0, train: 0, key: 0 }] });
    const m = w.spawnTestMonster('稻草人', '0', 12, 10, 0, { hp: 50_000 })!;
    const other = w.enter({ name: 'Other', account: 'b', job: 0, sex: 0, hair: 1, level: 30 }, { map: '0', x: 11, y: 10, dir: 2 }, () => {}, 0);
    other.hp = 5000;
    p.mp = 100;
    manaRecover(ctx, p, other, 70, 1000);
    expect(p.mp).toBe(117);
    expect(p.getMagic(SKILL_MANA_RECOVER)!.train).toBe(0);

    let now = 1000;
    for (let i = 0; i < 30 && p.getMagic(SKILL_MANA_RECOVER)!.level < 3; i++) {
      magStruck(ctx, m, p, 70, now);
      now += 1000;
      w.tick(now);
    }
    expect(p.getMagic(SKILL_MANA_RECOVER)!.level).toBe(3);
    expect(sent.some((msg) => msg.ident === SM_MAGIC_LVEXP && msg.recog === SKILL_MANA_RECOVER && msg.param === 3)).toBe(true);
  });

  it('restores MP when casting real wizard spells (雷电术, 冰咆哮, 火墙)', () => {
    const { w, p } = setup({
      magics: [
        { id: SKILL_LIGHTENING, level: 3, train: 0, key: 0 },
        { id: SKILL_SNOWWIND, level: 3, train: 0, key: 0 },
        { id: SKILL_EARTHFIRE, level: 3, train: 0, key: 0 },
        { id: SKILL_MANA_RECOVER, level: 3, train: 0, key: 0 },
      ],
    });
    const m = w.spawnTestMonster('稻草人', '0', 12, 10, 0, { hp: 10_000 })!;

    // 1) 雷电术 (delayed bolt)
    p.mp = 200;
    p.enqueue(CM_SPELL, m.x, m.y, 0, 10_000, { magicId: SKILL_LIGHTENING, targetId: m.id });
    let now = 10_000;
    w.tick(now);
    const mpAfterCost = p.mp;
    expect(mpAfterCost).toBeLessThan(200);
    for (let i = 0; i < 40; i++) w.tick((now += 20));
    const boltDmg = 10_000 - m.hp;
    expect(boltDmg).toBeGreaterThan(0);
    expect(p.mp).toBe(mpAfterCost + Math.floor((boltDmg * 67) / 100));

    // 2) 冰咆哮 (instant AoE)
    const hpBeforeIce = m.hp;
    p.mp = 200;
    now += 2000;
    p.enqueue(CM_SPELL, m.x, m.y, 0, now, { magicId: SKILL_SNOWWIND, targetId: m.id });
    w.tick(now);
    const iceDmg = hpBeforeIce - m.hp;
    expect(iceDmg).toBeGreaterThan(0);
    expect(p.mp).toBe(200 - (12 + 30) + Math.floor((iceDmg * 67) / 100));

    // 3) 火墙 (ground fire burn tick)
    const hpBeforeFire = m.hp;
    p.mp = 200;
    now += 2000;
    p.enqueue(CM_SPELL, m.x, m.y, 0, now, { magicId: SKILL_EARTHFIRE, targetId: 0 });
    w.tick(now);
    const mpAfterWallCost = p.mp;
    for (let i = 0; i < 60 && m.hp === hpBeforeFire; i++) w.tick((now += 100));
    const burnDmg = hpBeforeFire - m.hp;
    expect(burnDmg).toBeGreaterThan(0);
    expect(p.mp).toBe(mpAfterWallCost + Math.floor((burnDmg * 67) / 100));
  });

  it('auto-grants 魔法恢复 to every human wizard (not bots, not other jobs) and 1.5x speed to 屠夫', () => {
    const tufu = setup({ name: '屠夫', level: 36 });
    expect(tufu.p.getMagic(SKILL_MANA_RECOVER)).toEqual({ id: SKILL_MANA_RECOVER, level: 0, train: 0, key: 0 });
    expect(tufu.p.speed).toBe(1.5);

    const tufuSaved = setup({ name: '屠夫', level: 36, magics: [{ id: SKILL_MANA_RECOVER, level: 2, train: 15, key: 0 }] });
    expect(tufuSaved.p.getMagic(SKILL_MANA_RECOVER)).toEqual({ id: SKILL_MANA_RECOVER, level: 2, train: 15, key: 0 });

    const other = setup({ name: 'WizOther', level: 36 });
    expect(other.p.getMagic(SKILL_MANA_RECOVER)).toEqual({ id: SKILL_MANA_RECOVER, level: 0, train: 0, key: 0 });
    expect(other.p.speed).toBe(1);
    expect(setup({ name: 'War', level: 36, job: 0 }).p.getMagic(SKILL_MANA_RECOVER)).toBeUndefined();

    const bot = setup({ name: '屠夫', level: 36, bot: true });
    expect(bot.p.getMagic(SKILL_MANA_RECOVER)).toBeUndefined();
    expect(bot.p.speed).toBe(1);

    // With default MIR2_PLAYER_SPEED = 1.5, 屠夫 runs at 1.5 * 1.5 = 2.25 (SM_SERVERCONFIG tag = 225).
    const data = makeGameData({ monsters: [SCARECROW], stdItems: [STD_SWORD], exp: TEST_EXP, magics: TEST_MAGICS });
    const fastWorld = new World({
      loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(7), data, playerSpeed: 1.5,
    });
    const fastTufu = fastWorld.enter(
      { name: '屠夫', account: 'a', job: 1, sex: 0, hair: 1, level: 36 },
      { map: '0', x: 10, y: 10, dir: 2 },
      () => {},
      0,
    );
    expect(fastTufu.speed).toBe(2.25);
    // wyy (user request 2026-12-08): 15% faster, 1.5 * 1.15 = 1.725 (tag 173).
    const wyy = fastWorld.enter({ name: 'wyy', account: 'b', job: 0, sex: 0, hair: 1, level: 59 }, { map: '0', x: 12, y: 10, dir: 2 }, () => {}, 0);
    expect(wyy.speed).toBeCloseTo(1.725, 10);
  });

  it('refuses direct casts of passive 魔法恢复 without draining spellTick', () => {
    const { p, ctx } = setup({ name: '屠夫', level: 36 });
    p.spellTick = 500;
    const res = clientSpellXY(ctx, p, {
      ident: CM_SPELL, x: p.x, y: p.y, dir: 0, deliverAt: 1000, late: false,
      magicId: SKILL_MANA_RECOVER, targetId: makeLong(0, 0),
    }, 1000);
    expect(res).toEqual({ ok: false, delay: 0 });
    expect(p.spellTick).toBe(500);
  });
});
