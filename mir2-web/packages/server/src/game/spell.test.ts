import { describe, expect, it } from 'vitest';
import { decodeMagicFire, decodeSpell, decodeStruck } from '@mir2/shared/protocol/bodies';
import {
  SM_HEALTHSPELLCHANGED, SM_MAGIC_LVEXP, SM_MAGICFIRE, SM_MAGICFIRE_FAIL, SM_SPELL, SM_STRUCK,
} from '@mir2/shared/protocol/idents';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { castSetup } from '../testing/castSetup';
import { HALF_ORC, SCARECROW } from '../testing/monsterDefs';
import { magCanHitTarget } from './spellCore';

const FIREBALL = { id: 1, level: 0, train: 0, key: 0 };

describe('ClientSpellXY and DoSpell (ObjBase.pas:8964-9240, 21857-21876; Magic.pas:216-300, 696-729)', () => {
  it('Fireball: MP first, SM_SPELL to the others, SM_MAGICFIRE to all, training, and the hit 600 ms later', () => {
    // Rolls: anti-magic Random(10) = 5; power 4 + Random(3) = 6 (MC 0-1); train Random(3) + 1 = 2;
    // after 600 ms: the MAC check roll, the walk delay roll and the MAC roll of RM_MAGSTRUCK.
    const s = castSetup({ rng: scriptedRng([5, 2, 1, 0, 0, 0]), magics: [{ ...FIREBALL }] });
    const orc = s.monster(HALF_ORC, 12, 10);
    expect(s.p.mp).toBe(65);
    expect(s.cast(1, 12, 10, orc.id)).toEqual({ ok: true, delay: 0 });
    expect([s.p.mp, s.p.dir, s.p.magicAttackInterval]).toEqual([63, 2, 60 + 450]);
    expect(s.sent.map((m) => [m.ident, m.tag])).toEqual([[SM_HEALTHSPELLCHANGED, 63]]);
    const [spell, fire] = s.ctx.refs;
    expect([spell.m.ident, spell.m.recog, spell.m.param, spell.m.tag, spell.m.series, decodeSpell(spell.m.body), spell.includeSelf])
      .toEqual([SM_SPELL, 1, 12, 10, 1, 1, false]);
    expect([fire.m.ident, fire.m.param, fire.m.tag, fire.m.series, decodeMagicFire(fire.m.body), fire.includeSelf])
      .toEqual([SM_MAGICFIRE, 12, 10, 0x0101, orc.id, true]);
    expect(s.p.magics[0].train).toBe(2);
    s.ctx.runDue(10_599);
    expect(orc.hp).toBe(30);
    s.ctx.runDue(10_600);
    // Round(6 / 1.2) = 5 against a monster.
    expect(orc.hp).toBe(25);
    const struck = s.ctx.refs.find((r) => r.m.ident === SM_STRUCK)!;
    expect([struck.m.series, decodeStruck(struck.m.body).magic]).toEqual([5, true]);
    expect(s.p.target).toBe(orc);
    s.ctx.runDue(11_000);
    expect(s.sent.at(-1)!.ident).toBe(SM_MAGIC_LVEXP);
  });

  it('waits Delay + 450 ms between casts (a too early cast is re-queued)', () => {
    const s = castSetup({ rng: scriptedRng([9, 0, 0]), magics: [{ ...FIREBALL }] });
    s.cast(1, 15, 10);
    expect(s.cast(1, 15, 10, 0, 10_100)).toEqual({ ok: false, delay: 410 });
    expect(s.cast(1, 15, 10, 0, 10_100, true).ok).toBe(true);
  });

  it('without enough MP, or aimed more than 9 cells away, the cast fails with SM_MAGICFIRE_FAIL (the MP stays spent)', () => {
    const low = castSetup({ rng: scriptedRng([]), magics: [{ ...FIREBALL }] });
    low.p.mp = 1;
    expect(low.cast(1, 12, 10).ok).toBe(true);
    expect(low.refIdents()).toEqual([SM_MAGICFIRE_FAIL]);
    expect(low.p.mp).toBe(1);
    const far = castSetup({ rng: scriptedRng([]), magics: [{ ...FIREBALL }] });
    far.cast(1, 20, 10);
    expect([far.refIdents(), far.p.mp]).toEqual([[SM_MAGICFIRE_FAIL], 63]);
    const unknown = castSetup({ rng: scriptedRng([]), magics: [] });
    expect(unknown.cast(1, 12, 10)).toEqual({ ok: false, delay: 0 });
  });

  it('a blocked cell between caster and target stops the fireball: the fire message has no target', () => {
    const s = castSetup({ rng: scriptedRng([]), magics: [{ ...FIREBALL }], cells: { '11,10': { frImg: 0x8000 } } });
    const orc = s.monster(HALF_ORC, 12, 10);
    expect(magCanHitTarget(s.envir, 10, 10, orc)).toBe(false);
    s.cast(1, 12, 10, orc.id);
    expect(decodeMagicFire(s.ctx.refs[1].m.body)).toBe(0);
    s.ctx.runDue(20_000);
    expect(orc.hp).toBe(30);
  });

  it('preserves p.dir when casting on own tile (self-Healing / Magic Shield) instead of snapping to DR_DOWN', () => {
    const s = castSetup({
      rng: scriptedRng([0, 0, 0, 0, 0, 0]),
      level: 19,
      magics: [{ id: 2, level: 0, train: 0, key: 0 }, { id: 31, level: 0, train: 0, key: 1 }],
    });
    s.p.dir = 0; // North
    s.p.hp = 10;
    expect(s.cast(2, s.p.x, s.p.y, s.p.id, 10_000)).toEqual({ ok: true, delay: 0 });
    expect(s.p.dir).toBe(0);

    s.p.dir = 6; // West
    expect(s.cast(31, s.p.x, s.p.y, 0, 12_000)).toEqual({ ok: true, delay: 0 });
    expect([s.p.dir, s.p.bubble]).toEqual([6, true]);
  });
});

describe('Hellfire, Lightning Beam and Thunderbolt (Magic.pas:382-419, MagPassThroughMagic ObjBase.pas:2536-2574)', () => {
  it('Hellfire hits every creature on the 5 cells ahead after 600 ms; the fire message points 5 cells ahead', () => {
    // Power 4 + 6 + MC.lo 1 + Random(3) = 11; anti-magic rolls 3, 0, 9; train; then walk and MAC rolls per hit.
    const s = castSetup({ rng: scriptedRng([0, 3, 0, 9, 1, 0, 0, 0, 0, 0, 0]), level: 16, magics: [{ id: 9, level: 0, train: 0, key: 0 }] });
    const a = s.monster(HALF_ORC, 11, 10);
    const b = s.monster(HALF_ORC, 12, 10);
    const c = s.monster(HALF_ORC, 15, 10);
    const far = s.monster(HALF_ORC, 16, 10);
    s.cast(9, 13, 10);
    const fire = s.ctx.refs.find((r) => r.m.ident === SM_MAGICFIRE)!;
    expect([fire.m.param, fire.m.tag]).toEqual([15, 10]);
    s.ctx.runDue(10_600);
    expect([a.hp, b.hp, c.hp, far.hp]).toEqual([19, 19, 19, 30]);
  });

  it('Lightning Beam multiplies the power by 1.5 for every creature it hits (the Delphi code reassigns it)', () => {
    // Power 3 + 12 + 2 + Random(3) = 17; first hit Round(17 * 1.5) = 26, second Round(26 * 1.5) = 39.
    const s = castSetup({ rng: scriptedRng([0, 0, 0, 0, 0, 0, 0, 0]), level: 26, magics: [{ id: 10, level: 0, train: 0, key: 0 }] });
    const a = s.monster(HALF_ORC, 11, 10);
    const b = s.monster({ ...HALF_ORC, hp: 50 }, 12, 10);
    s.cast(10, 11, 10);
    s.ctx.runDue(10_600);
    expect([a.hp, b.hp]).toEqual([4, 11]);
  });

  it('Thunderbolt: undead take 1.5 times the power, then the monster divisor 1.2', () => {
    // MPow 8 + 4 = 12; GetPower Round(3) + 9 = 12; + MC.lo 1 + Random(3) = 14; undead 21; Round(21 / 1.2) = 18.
    const s = castSetup({ rng: scriptedRng([0, 4, 1, 0, 0, 0, 0]), level: 17, magics: [{ id: 11, level: 0, train: 0, key: 0 }] });
    const crow = s.monster(SCARECROW, 14, 14);
    s.cast(11, 14, 14, crow.id);
    s.ctx.runDue(10_600);
    expect(crow.hp).toBe(2);
  });
});
