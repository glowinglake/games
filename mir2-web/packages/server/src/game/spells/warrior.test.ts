import { describe, expect, it } from 'vitest';
import { U_WEAPON } from '@mir2/shared/game/items';
import {
  CM_FIREHIT, CM_HIT, CM_LONGHIT, CM_POWERHIT, CM_WIDEHIT, SKILL_FLAG_FIR, SKILL_FLAG_LNG, SKILL_FLAG_PWR, SKILL_FLAG_ULNG,
  SKILL_FLAG_UWID, SKILL_FLAG_WID, SM_FIREHIT, SM_HIT, SM_LONGHIT, SM_MAGIC_LVEXP, SM_POWERHIT, SM_RUSH, SM_RUSHKUNG,
  SM_SKILL_FLAG, SM_SYSMESSAGE, SM_WIDEHIT,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import type { Rng } from '@mir2/shared/util/rng';
import type { UserMagic } from '@mir2/shared/game/magic';
import { castSetup, type CastSetup } from '../../testing/castSetup';
import { HALF_ORC, HEN } from '../../testing/monsterDefs';
import { clientHitXY } from '../actions';
import {
  AUTO_FIRE_SWORD_COOLDOWN_MS, autoFireSwordTick, MSG_AUTO_FIRE_SWORD_OFF, MSG_AUTO_FIRE_SWORD_ON,
  MSG_DASH_TOO_WEAK, MSG_FIRE_SPIRITS_FAIL, MSG_FIRE_SPIRITS_SUMMONED, MSG_HALFMOON_ON, MSG_THRUSTING_OFF, MSG_THRUSTING_ON,
  slayingCounter, warriorAfterBook, warriorLogon,
} from './warrior';

const skills = (...ids: number[]): UserMagic[] => ids.map((id) => ({ id, level: 0, train: 0, key: 0 }));

/** A level-30 warrior with DC 10-10, a weapon and the given skills (createRng: Random(1) = 0, so the power is exactly 10). */
function warrior(ids: number[], rng: Rng = createRng(1), level = 30): CastSetup {
  const s = castSetup({ rng, job: 0, level, magics: skills(...ids) });
  s.p.useItems[U_WEAPON] = { makeIndex: 1, index: 0, dura: 5000, duraMax: 5000 };
  s.p.dc = { lo: 10, hi: 10 };
  s.p.hitPoint = 100;
  return s;
}

const hitWith = (s: CastSetup, ident: number, now = 20_000) =>
  clientHitXY(s.ctx, s.p, { ident, x: s.p.x, y: s.p.y, dir: 0, deliverAt: now, late: false }, now);
const flags = (s: CastSetup) => s.sent.filter((m) => m.ident === SM_SKILL_FLAG).map((m) => m.param);
const hints = (s: CastSetup) => s.sent.filter((m) => m.ident === SM_SYSMESSAGE).map((m) => decodeString(m.body));
/** A monster that never dodges and has no AC. */
function target(s: CastSetup, x: number, y: number) {
  const m = s.monster(HALF_ORC, x, y);
  m.speedPoint = 0;
  m.ac = { lo: 0, hi: 0 };
  return m;
}

describe('Thrusting and Half Moon toggles (ClientSpellXY ObjBase.pas:9037-9071)', () => {
  it('each cast turns the skill on or off with a hint and +LNG / +ULNG, +WID / +UWID; no MP, no SM_SPELL', () => {
    const s = warrior([12, 25]);
    s.cast(12, 0, 0);
    s.cast(12, 0, 0, 0, 11_000);
    s.cast(25, 0, 0, 0, 12_000);
    expect([s.p.useThrusting, s.p.useHalfMoon, s.p.mp === s.p.maxMp, s.ctx.refs.length]).toEqual([false, true, true, 0]);
    expect(flags(s)).toEqual([SKILL_FLAG_LNG, SKILL_FLAG_ULNG, SKILL_FLAG_WID]);
    expect(hints(s)).toEqual([MSG_THRUSTING_ON, MSG_THRUSTING_OFF, MSG_HALFMOON_ON]);
  });

  it('Thrusting goes on at logon (no hint) and after a book; Half Moon after a book', () => {
    const s = warrior([12, 25]);
    warriorLogon(s.p);
    expect([flags(s), hints(s)]).toEqual([[SKILL_FLAG_LNG], []]);
    const t = warrior([12, 25]);
    warriorAfterBook(t.p);
    expect([t.p.useThrusting, t.p.useHalfMoon, flags(t)]).toEqual([true, true, [SKILL_FLAG_LNG, SKILL_FLAG_WID]]);
  });
});

describe('Slaying (ClientHitXY ObjBase.pas:8869-8881, _Attack 22105-22112)', () => {
  it('the counter starts at 7 - level with a random point; reaching the point sends +PWR', () => {
    const s = warrior([7], scriptedRng([3]));
    slayingCounter(s.ctx, s.p); // 0 -> -1: restart at 7, point Random(7) = 3
    expect([s.p.attackSkillCount, s.p.attackSkillPointCount, s.p.powerHit]).toEqual([7, 3, false]);
    for (let i = 0; i < 4; i++) slayingCounter(s.ctx, s.p);
    expect([s.p.attackSkillCount, s.p.powerHit, flags(s)]).toEqual([3, true, [SKILL_FLAG_PWR]]);
  });

  it('no weapon durability, no counter', () => {
    const s = warrior([7]);
    s.p.useItems[U_WEAPON] = null;
    slayingCounter(s.ctx, s.p);
    expect(s.p.attackSkillCount).toBe(0);
  });

  it('a power hit adds 5 + level, sends SM_POWERHIT and trains Slaying; without the flag CM_POWERHIT is a plain SM_HIT', () => {
    const s = warrior([7]);
    const orc = target(s, 10, 9);
    s.p.powerHit = true;
    expect(hitWith(s, CM_POWERHIT).ok).toBe(true);
    expect([orc.hp, s.p.powerHit, s.ctx.refs.at(-1)!.m.ident]).toEqual([orc.maxHp - 15, false, SM_POWERHIT]);
    expect(s.p.magics[0].train).toBeGreaterThan(0);
    s.ctx.runDue(30_000);
    expect(s.sent.some((m) => m.ident === SM_MAGIC_LVEXP)).toBe(true);
    hitWith(s, CM_POWERHIT, 21_000);
    expect(s.ctx.refs.at(-1)!.m.ident).toBe(SM_HIT);
  });
});

describe('Thrusting and Half Moon hits (_Attack ObjBase.pas:22168-22196, SwordLongAttack, SwordWideAttack)', () => {
  it('CM_LONGHIT also hits the creature 2 cells ahead for Round(power / 5 * (level + 2)) without AC; SM_LONGHIT', () => {
    const s = warrior([12]);
    const far = target(s, 10, 8);
    hitWith(s, CM_LONGHIT);
    expect([far.hp, s.ctx.refs.at(-1)!.m.ident, s.p.target]).toEqual([far.maxHp - 4, SM_LONGHIT, far]);
  });

  it('CM_WIDEHIT costs 3 MP and hits the cells at dir + 7, + 1 and + 2 for Round(power / 13 * (level + 2))', () => {
    const s = warrior([25]);
    const left = target(s, 9, 9);
    const right = target(s, 11, 9);
    const side = target(s, 11, 10);
    const mp = s.p.mp;
    hitWith(s, CM_WIDEHIT);
    expect([left.hp, right.hp, side.hp].map((h) => HALF_ORC.hp - h)).toEqual([2, 2, 2]);
    expect([mp - s.p.mp, s.ctx.refs.at(-1)!.m.ident]).toEqual([3, SM_WIDEHIT]);
  });

  it('at 0 MP a CM_WIDEHIT is a plain hit', () => {
    const s = warrior([25]);
    const left = target(s, 9, 9);
    s.p.mp = 0;
    hitWith(s, CM_WIDEHIT);
    expect([left.hp, s.ctx.refs.at(-1)!.m.ident]).toEqual([HALF_ORC.hp, SM_HIT]);
  });
});

describe('Flaming Sword (AllowFireHitSkill ObjBase.pas:9782-9795, _Attack 22113-22119)', () => {
  it('a cast charges the sword (+FIR, 7 MP); a second cast within 10 s fails; the fire hit adds Round(power / 100 * 40)', () => {
    const s = warrior([26]);
    const orc = target(s, 10, 9);
    const mp = s.p.mp;
    s.cast(26, 0, 0, 0, 10_000);
    s.cast(26, 0, 0, 0, 15_000);
    expect([s.p.fireHitSkill, mp - s.p.mp, flags(s)]).toEqual([true, 7, [SKILL_FLAG_FIR]]);
    expect(hints(s)).toEqual([MSG_FIRE_SPIRITS_SUMMONED, MSG_FIRE_SPIRITS_FAIL]);
    hitWith(s, CM_FIREHIT);
    expect([orc.hp, s.p.fireHitSkill, s.ctx.refs.at(-1)!.m.ident]).toEqual([orc.maxHp - 14, false, SM_FIREHIT]);
  });

  it('a fire hit that does damage trains Flaming Sword by 1 (ObjBase.pas:22352-22362); below NeedL1 it does not', () => {
    const s = warrior([26], createRng(1), 40);
    target(s, 10, 9);
    s.cast(26, 0, 0, 0, 10_000);
    hitWith(s, CM_FIREHIT);
    expect(s.p.magics[0].train).toBe(1);
    s.ctx.runDue(30_000);
    expect(s.sent.some((m) => m.ident === SM_MAGIC_LVEXP)).toBe(true);
    const low = warrior([26], createRng(1), 30);
    target(low, 10, 9);
    low.cast(26, 0, 0, 0, 10_000);
    hitWith(low, CM_FIREHIT);
    expect(low.p.magics[0].train).toBe(0);
  });

  it('a plain CM_HIT keeps the charge', () => {
    const s = warrior([26]);
    s.cast(26, 0, 0);
    hitWith(s, CM_HIT);
    expect(s.p.fireHitSkill).toBe(true);
  });
});

describe('auto Flaming Sword (not Delphi, MIR2_AUTO_FIRE_SWORD)', () => {
  const auto = (ids = [26]) => {
    const s = warrior(ids);
    (s.ctx as { autoFireSword?: boolean }).autoFireSword = true;
    return s;
  };

  it('the key turns it on (charge at once, 1 MP, +FIR) and off; no 10 s lock', () => {
    const s = auto();
    const mp = s.p.mp;
    s.cast(26, 0, 0, 0, 10_000);
    expect([s.p.autoFireSword, s.p.fireHitSkill, mp - s.p.mp, flags(s)]).toEqual([true, true, 1, [SKILL_FLAG_FIR]]);
    s.cast(26, 0, 0, 0, 10_500);
    expect([s.p.autoFireSword, hints(s)]).toEqual([false, [MSG_AUTO_FIRE_SWORD_ON, MSG_AUTO_FIRE_SWORD_OFF]]);
  });

  it('charges again 0.5 s after each fire hit, for 1 MP, and every charged hit is a fire hit', () => {
    const s = auto();
    const orc = target(s, 10, 9);
    orc.hp = orc.maxHp = 10_000;
    const mp = s.p.mp;
    s.cast(26, 0, 0, 0, 10_000);
    let now = 20_000;
    for (let i = 0; i < 3; i++) {
      hitWith(s, CM_FIREHIT, now);
      expect([s.p.fireHitSkill, s.ctx.refs.at(-1)!.m.ident]).toEqual([false, SM_FIREHIT]);
      autoFireSwordTick(s.p, now + AUTO_FIRE_SWORD_COOLDOWN_MS - 1);
      expect(s.p.fireHitSkill).toBe(false);
      autoFireSwordTick(s.p, now + AUTO_FIRE_SWORD_COOLDOWN_MS);
      expect(s.p.fireHitSkill).toBe(true);
      now += 2_000;
    }
    expect([mp - s.p.mp, flags(s).length, orc.maxHp - orc.hp]).toEqual([4, 4, 3 * 14]);
  });

  it('waits while MP is below 8 (the client needs 7 left), and stops without the skill', () => {
    const s = auto();
    s.p.mp = 7;
    s.cast(26, 0, 0, 0, 10_000);
    expect([s.p.autoFireSword, s.p.fireHitSkill, s.p.mp]).toEqual([true, false, 7]);
    s.p.mp = 8;
    autoFireSwordTick(s.p, 11_000);
    expect([s.p.fireHitSkill, s.p.mp]).toEqual([true, 7]);
    const t = auto();
    t.cast(26, 0, 0, 0, 10_000);
    t.p.fireHitSkill = false;
    t.p.magics.length = 0;
    autoFireSwordTick(t.p, 20_000);
    expect(t.p.autoFireSword).toBe(false);
  });

  it('a plain hit while charged means the client lost its flag (map change): +FIR again, and the next swing burns', () => {
    const s = auto();
    const orc = target(s, 10, 9);
    orc.hp = orc.maxHp = 10_000;
    s.cast(26, 0, 0, 0, 10_000);
    const mp = s.p.mp;
    // The client clears its flags on SM_NEWMAP (ClMain), so it swings CM_HIT although the server is still charged.
    hitWith(s, CM_HIT, 20_000);
    expect([flags(s), s.p.fireHitSkill, mp - s.p.mp]).toEqual([[SKILL_FLAG_FIR, SKILL_FLAG_FIR], true, 0]);
    hitWith(s, CM_FIREHIT, 22_000);
    expect(s.ctx.refs.at(-1)!.m.ident).toBe(SM_FIREHIT);
  });

  it('turning it off and on while still charged sends +FIR again (no MP)', () => {
    const s = auto();
    s.cast(26, 0, 0, 0, 10_000);
    s.cast(26, 0, 0, 0, 11_000);
    const mp = s.p.mp;
    s.cast(26, 0, 0, 0, 12_000);
    expect([flags(s), mp - s.p.mp]).toEqual([[SKILL_FLAG_FIR, SKILL_FLAG_FIR], 0]);
  });

  it('without the option the key is the Delphi one-shot charge', () => {
    const s = warrior([26]);
    s.cast(26, 0, 0, 0, 10_000);
    expect([s.p.autoFireSword, hints(s)]).toEqual([false, [MSG_FIRE_SPIRITS_SUMMONED]]);
  });
});

describe('Shoulder Dash (DoMotaebo ObjBase.pas:21703-21815)', () => {
  it('pushes a lower-level creature 3 cells, follows it with SM_RUSH, hurts it and trains (NeedL1 30 < level 31)', () => {
    const s = warrior([27], createRng(1), 31);
    const hen = s.monster(HEN, 10, 9);
    const mp = s.p.mp;
    s.cast(27, 0, 0); // x = direction 0 (up)
    expect([hen.x, hen.y, s.p.x, s.p.y, mp - s.p.mp]).toEqual([10, 6, 10, 7, 4]);
    expect(s.refIdents().filter((i) => i === SM_RUSH)).toHaveLength(3);
    expect(hen.hp).toBeLessThan(HEN.hp);
    expect(s.p.magics[0].train).toBeGreaterThan(0);
    const t = warrior([27], createRng(1), 30); // TrainLevel < Level is strict here
    t.monster(HEN, 10, 9);
    t.cast(27, 0, 0);
    expect(t.p.magics[0].train).toBe(0);
  });

  it('a wall stops the dash: SM_RUSHKUNG, the hint and damage to the dasher; a second dash within 3 s does nothing', () => {
    const s = castSetup({ rng: createRng(1), job: 0, level: 30, magics: skills(27), cells: { '10,9': { bkImg: 0x8000 } } });
    s.cast(27, 0, 0);
    expect([s.refIdents().includes(SM_RUSHKUNG), hints(s), s.p.hp < s.p.maxHp]).toEqual([true, [MSG_DASH_TOO_WEAK], true]);
    const mp = s.p.mp;
    s.cast(27, 0, 0, 0, 11_000);
    expect(s.p.mp).toBe(mp);
  });

  it('a stick monster (m_boStickMode: nests, stick monsters, castle doors) is not pushed', () => {
    const s = warrior([27], createRng(1), 31);
    const hen = s.monster(HEN, 10, 9);
    (hen as typeof hen & { stickMode: boolean }).stickMode = true;
    s.cast(27, 0, 0);
    expect([hen.x, hen.y, s.p.x, s.p.y]).toEqual([10, 9, 10, 10]);
    expect(hints(s)).toContain(MSG_DASH_TOO_WEAK);
  });

  it('a creature of the same level or higher is not pushed', () => {
    const s = warrior([27], createRng(1), 2);
    const hen = s.monster(HEN, 10, 9);
    s.cast(27, 0, 0);
    expect([hen.y, s.p.y, s.refIdents().includes(SM_RUSHKUNG)]).toEqual([9, 10, true]);
  });
});
