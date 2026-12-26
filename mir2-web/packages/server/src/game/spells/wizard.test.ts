import { describe, expect, it } from 'vitest';
import { CS_BUBBLE, STATE_BUBBLEDEFENCEUP } from '@mir2/shared/game/magic';
import { decodeMagicFireEx } from '@mir2/shared/protocol/bodies';
import { SM_BACKSTEP, SM_MAGICFIRE } from '@mir2/shared/protocol/idents';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { castSetup } from '../../testing/castSetup';
import { HALF_ORC, SCARECROW } from '../../testing/monsterDefs';

const skill = (id: number) => [{ id, level: 0, train: 0, key: 0 }];

describe('Repulsion and Teleport (Magic.pas:146-170, 951-970)', () => {
  it('pushes a lower-level creature 1 + Random(2) cells away; it ends facing the caster', () => {
    // Random(20) = 3 < 6 + 0 + 5; push 1 + 0 + 1 = 2 cells; train.
    const s = castSetup({ rng: scriptedRng([3, 1, 0]), level: 20, magics: skill(8) });
    const orc = s.monster(HALF_ORC, 11, 10);
    s.cast(8, 10, 10);
    expect([orc.x, orc.y, orc.dir]).toEqual([13, 10, 6]);
    expect(s.refIdents().filter((i) => i === SM_BACKSTEP)).toHaveLength(2);
    expect(s.p.magics[0].train).toBe(1);
  });

  it('Teleport sends SM_MAGICFIRE first, then moves to a random cell of the current map when Random(11) < level * 2 + 4', () => {
    const ok = castSetup({ rng: scriptedRng([2, 0]), level: 19, magics: skill(21) });
    ok.cast(21, 12, 12);
    expect(ok.ctx.moves.map((m) => [m.map, m.x, m.y, m.effect])).toEqual([['0', null, null, true]]);
    expect(ok.refIdents().filter((i) => i === SM_MAGICFIRE)).toHaveLength(1);
    const miss = castSetup({ rng: scriptedRng([4]), level: 19, magics: skill(21) });
    miss.cast(21, 12, 12);
    expect([miss.ctx.moves.length, miss.p.magics[0].train]).toEqual([0, 0]);
    expect(miss.refIdents().filter((i) => i === SM_MAGICFIRE)).toHaveLength(1);
  });
});

describe('Fire Explosion, Thunder Storm and Ice Storm (Magic.pas:1170-1216)', () => {
  it('Fire Explosion hits every proper target within 1 cell of the aimed cell at once', () => {
    // Power Round(8/4) + 6 + MC.lo 2 + Random(3) = 10; walk and MAC rolls per target; train.
    const s = castSetup({ rng: scriptedRng([0, 0, 0, 0, 0, 0]), level: 22, magics: skill(23) });
    const a = s.monster(HALF_ORC, 14, 10);
    const b = s.monster(HALF_ORC, 15, 11);
    const out = s.monster(HALF_ORC, 16, 10);
    s.cast(23, 14, 10);
    expect([a.hp, b.hp, out.hp]).toEqual([20, 20, 30]);
  });

  it('Thunder Storm (around the caster): non-undead take power div 10, undead the full power (a bot)', () => {
    // MPow 10 + 0; GetPower Round(2.5) + 10 + 0 = 12; + MC.lo 3 + Random(3) = 15.
    const s = castSetup({ rng: scriptedRng([0, 0, 0, 0, 0, 0, 0, 0]), level: 30, magics: skill(24) });
    s.p.bot = true;
    const orc = s.monster(HALF_ORC, 11, 11);
    const crow = s.monster(SCARECROW, 12, 12);
    s.cast(24, 10, 10);
    expect([orc.hp, crow.hp]).toEqual([29, 5]);
  });
});

describe('stronger wizard spells for player wizards (user decisions 2026-12-11; bots keep the Delphi values)', () => {
  const zeros = (n: number): number[] => Array.from({ length: n }, () => 0);

  it('Thunder Storm: radius 5 and a non-undead monster takes the full power (15), not power div 10', () => {
    const s = castSetup({ rng: scriptedRng(zeros(40)), level: 30, magics: skill(24) });
    const near = s.monster(HALF_ORC, 15, 10);
    const far = s.monster(HALF_ORC, 16, 10);
    s.cast(24, 10, 10);
    expect([near.hp, far.hp]).toEqual([15, 30]);
    const bot = castSetup({ rng: scriptedRng(zeros(40)), level: 30, magics: skill(24) });
    bot.p.bot = true;
    const out = bot.monster(HALF_ORC, 13, 10);
    const inside = bot.monster(HALF_ORC, 12, 10);
    bot.cast(24, 10, 10);
    expect([out.hp, inside.hp]).toEqual([30, 29]); // a bot: radius 2, power div 10
  });

  it('SM_MAGICFIRE carries the radius of the bigger spells (so the client draws them larger); a bot sends none', () => {
    const radiusOf = (s: ReturnType<typeof castSetup>): number | undefined =>
      s.ctx.refs.filter((r) => r.m.ident === SM_MAGICFIRE).map((r) => decodeMagicFireEx(r.m.body).radius).at(-1);
    const thunder = castSetup({ rng: scriptedRng(zeros(40)), level: 30, magics: skill(24) });
    thunder.cast(24, 10, 10);
    const ice = castSetup({ rng: scriptedRng(zeros(40)), level: 36, magics: skill(33) });
    ice.cast(33, 14, 10);
    const boom = castSetup({ rng: scriptedRng(zeros(40)), level: 22, magics: skill(23) });
    boom.cast(23, 14, 10);
    const botIce = castSetup({ rng: scriptedRng(zeros(40)), level: 36, magics: skill(33) });
    botIce.p.bot = true;
    botIce.cast(33, 14, 10);
    expect([radiusOf(thunder), radiusOf(ice), radiusOf(boom), radiusOf(botIce)]).toEqual([5, 3, 0, 0]);
  });

  it('Ice Storm: radius 3 around the aimed cell for a player, 1 for a bot', () => {
    const s = castSetup({ rng: scriptedRng(zeros(40)), level: 36, magics: skill(33) });
    const hit = s.monster(HALF_ORC, 17, 10);
    const miss = s.monster(HALF_ORC, 18, 10);
    s.cast(33, 14, 10);
    expect(hit.hp).toBeLessThan(30);
    expect(miss.hp).toBe(30);
    const bot = castSetup({ rng: scriptedRng(zeros(40)), level: 36, magics: skill(33) });
    bot.p.bot = true;
    const one = bot.monster(HALF_ORC, 15, 10);
    const two = bot.monster(HALF_ORC, 16, 10);
    bot.cast(33, 14, 10);
    expect(one.hp).toBeLessThan(30);
    expect(two.hp).toBe(30);
  });
});

describe('Magic Shield and Turn Undead (Magic.pas:568-577, 901-925)', () => {
  it('Magic Shield lasts GetPower(GetRPow(MC) + 15) seconds and cannot be cast twice', () => {
    // GetRPow(MC 3-4) = 4; GetPower(19) = Round(4.75) = 5 s.
    const s = castSetup({ rng: scriptedRng([1, 0, 1]), level: 31, magics: skill(31) });
    s.cast(31, 10, 10);
    expect([s.p.bubble, s.p.statusTimes[STATE_BUBBLEDEFENCEUP], s.p.charStatus >>> 0, s.p.magics[0].train]).toEqual([true, 5, CS_BUBBLE, 1]);
    s.p.magicAttackTick = -Infinity;
    s.cast(31, 10, 10, 0, 20_000);
    expect(s.p.magics[0].train).toBe(1);
  });

  it('Turn Undead kills an undead target on the level and chance rolls; a living target is untouched', () => {
    const s = castSetup({ rng: scriptedRng([0, 10, 0]), level: 32, magics: skill(32) });
    const crow = s.monster(SCARECROW, 13, 10);
    const orc = s.monster(HALF_ORC, 10, 13);
    s.cast(32, 13, 10, crow.id);
    expect([crow.hp, crow.lastHiter, s.p.target]).toEqual([0, s.p, crow]);
    s.p.magicAttackTick = -Infinity;
    s.cast(32, 10, 13, orc.id, 30_000);
    expect(orc.hp).toBe(30);
  });
});
