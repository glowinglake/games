import { describe, expect, it } from 'vitest';
import {
  CS_GREEN_POISON, CS_HIDE, POISON_DECHEALTH, STATE_MAGDEFENCEUP, STATE_OPENHEATH, STATE_TRANSPARENT,
} from '@mir2/shared/game/magic';
import { U_ARMRINGL } from '@mir2/shared/game/items';
import { decodeClientItem, decodeMagicFire } from '@mir2/shared/protocol/bodies';
import {
  ET_HOLYCURTAIN, SM_CLOSEHEALTH, SM_DELITEM, SM_DURACHANGE, SM_MAGICFIRE, SM_MAGICFIRE_FAIL, SM_OPENHEALTH, SM_SPELL,
} from '@mir2/shared/protocol/idents';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { castSetup, wornItem } from '../../testing/castSetup';
import { HALF_ORC, STD_AMULET, STD_POISON_GREY } from '../../testing/monsterDefs';
import { walkTo } from '../actions';
import { statusRun } from '../status';

const skill = (id: number) => [{ id, level: 0, train: 0, key: 0 }];
const worn = (slot: number, item: ReturnType<typeof wornItem>) => {
  const u = new Array(13).fill(null);
  u[slot] = item;
  return u;
};

describe('Healing and Poisoning (Magic.pas:299-355)', () => {
  it('heals the caster without a target: RM_MAGHEALING 800 ms later with GetPower(MPow) + SC.lo * 2 + Random(...)', () => {
    // Level 7 taoist, SC 0-1: Round(3.5) = 4 + 0 + Random(4) = 2 -> 6.
    const s = castSetup({ rng: scriptedRng([2, 0]), job: 2, magics: skill(2) });
    s.p.hp = 5;
    s.cast(2, 15, 15);
    const fire = s.ctx.refs.find((r) => r.m.ident === SM_MAGICFIRE)!;
    expect([fire.m.param, fire.m.tag, decodeMagicFire(fire.m.body)]).toEqual([10, 10, s.p.id]);
    s.ctx.runDue(10_799);
    expect(s.p.incHealing).toBe(0);
    s.ctx.runDue(10_800);
    expect([s.p.incHealing, s.p.magics[0].train]).toEqual([6, 1]);
  });

  it('Poisoning without powder fails and keeps the MP spent', () => {
    const s = castSetup({ rng: scriptedRng([]), job: 2, level: 14, magics: skill(6) });
    const orc = s.monster(HALF_ORC, 11, 10);
    const mp = s.p.mp;
    s.cast(6, 11, 10, orc.id);
    expect([s.refIdents(), s.p.mp]).toEqual([[SM_SPELL, SM_MAGICFIRE_FAIL], mp - 1]);
  });

  it('grey powder: one unit (SM_DURACHANGE), green poison GetPower13(40) + GetRPow(SC) * 2 seconds after 1000 ms', () => {
    // Level 14 taoist, SC 1-2: 20 + (Random(2) + 1) * 2 = 24 s; point Round(0 / 3 * 2.4) = 0.
    const s = castSetup({ rng: scriptedRng([3, 1, 0]), job: 2, level: 14, magics: skill(6), useItems: worn(U_ARMRINGL, wornItem(7, STD_POISON_GREY, 5000)) });
    const orc = s.monster(HALF_ORC, 11, 10);
    s.cast(6, 11, 10, orc.id);
    expect(s.sent.filter((m) => m.ident === SM_DURACHANGE).map((m) => [m.recog, m.param])).toEqual([[4900, U_ARMRINGL]]);
    s.ctx.runDue(10_999);
    expect(orc.statusTimes[POISON_DECHEALTH]).toBe(0);
    s.ctx.runDue(11_000);
    expect([orc.statusTimes[POISON_DECHEALTH], orc.greenPoisonPoint, orc.charStatus >>> 0, orc.target]).toEqual([24, 0, CS_GREEN_POISON, s.p]);
  });
});

describe('the amulet group (Magic.pas:420-484)', () => {
  it('Soul Shield uses the last amulet (SM_DELITEM) and raises the MAC of the friends within 3 cells', () => {
    // Level 22 taoist, SC 2-3: GetPower13(60) = 30, + 2 * 10 = 50, + Random(3) = 1 -> 51 s; MAC high + 2 + 22 div 7.
    const s = castSetup({ rng: scriptedRng([1, 0]), job: 2, level: 22, magics: skill(14), useItems: worn(U_ARMRINGL, wornItem(8, STD_AMULET, 100)) });
    const orc = s.monster(HALF_ORC, 11, 10);
    const mac = s.p.mac.hi;
    s.cast(14, 10, 10);
    expect([s.p.statusTimes[STATE_MAGDEFENCEUP], s.p.mac.hi, orc.statusTimes[STATE_MAGDEFENCEUP]]).toEqual([51, mac + 5, 0]);
    const del = s.sent.find((m) => m.ident === SM_DELITEM)!;
    expect([decodeClientItem(del.body).makeIndex, s.p.useItems[U_ARMRINGL]]).toEqual([8, null]);
  });

  it('without an amulet the group fails', () => {
    const s = castSetup({ rng: scriptedRng([]), job: 2, level: 22, magics: skill(14) });
    s.cast(14, 10, 10);
    expect(s.refIdents()).toEqual([SM_SPELL, SM_MAGICFIRE_FAIL]);
  });

  it('Trap Hexagon holds the monsters around the cell and opens 8 curtains for GetPower13(40) + GetRPow(SC) * 3 seconds', () => {
    // Level 28 taoist, SC 3-4: 20 + 3 * 3 = 29 s.
    const s = castSetup({ rng: scriptedRng([0, 0, 0, 0]), job: 2, level: 28, magics: skill(16), useItems: worn(U_ARMRINGL, wornItem(8, STD_AMULET, 10000)) });
    const a = s.monster(HALF_ORC, 14, 10);
    const b = s.monster(HALF_ORC, 15, 10);
    s.cast(16, 14, 10);
    expect([a.holySeize, b.holySeize, a.holySeizeMs]).toEqual([true, true, 29_000]);
    expect(s.ctx.events.map((e) => [e.x - 14, e.y - 10, e.type])).toEqual([
      [-1, -2, ET_HOLYCURTAIN], [1, -2, ET_HOLYCURTAIN], [-2, -1, ET_HOLYCURTAIN], [2, -1, ET_HOLYCURTAIN],
      [-2, 1, ET_HOLYCURTAIN], [2, 1, ET_HOLYCURTAIN], [-1, 2, ET_HOLYCURTAIN], [1, 2, ET_HOLYCURTAIN],
    ]);
    expect(s.ctx.magicEvents[0].creatures).toEqual([a, b]);
    expect(walkTo(s.ctx, a, 2)).toBe(false);
  });

  it('Hide: monsters far away lose the caster, an adjacent one on Random(2) = 0; a walk ends it one second later', () => {
    // Level 20 taoist, SC 1-2: GetPower13(30) = 15 + 1 * 3 = 18 s.
    const s = castSetup({ rng: scriptedRng([0, 1, 0]), job: 2, level: 20, magics: skill(18), useItems: worn(U_ARMRINGL, wornItem(8, STD_AMULET, 10000)) });
    const near = s.monster(HALF_ORC, 11, 10);
    const far = s.monster(HALF_ORC, 15, 10);
    near.target = s.p;
    far.target = s.p;
    s.cast(18, 10, 10);
    expect([s.p.statusTimes[STATE_TRANSPARENT], s.p.hideMode, s.p.charStatus >>> 0, near.target, far.target]).toEqual([18, true, CS_HIDE, s.p, null]);
    walkTo(s.ctx, s.p, 4);
    expect(s.p.statusTimes[STATE_TRANSPARENT]).toBe(1);
  });
});

describe('Spiritual Revelation (Magic.pas:530-538, ObjBase.pas:3595-3612)', () => {
  it('shows the target HP after 1500 ms for GetPower13(GetRPow(SC) * 2 + 30) seconds', () => {
    // Level 23 taoist, SC 2-3: GetPower13(34) = Round(22.67 / 4 + 11.33) = 17 s.
    const s = castSetup({ rng: scriptedRng([2, 0, 0]), job: 2, level: 23, magics: skill(28) });
    const orc = s.monster(HALF_ORC, 12, 10);
    s.cast(28, 12, 10, orc.id);
    s.ctx.runDue(11_500);
    const open = s.ctx.refs.find((r) => r.m.ident === SM_OPENHEALTH)!;
    expect([open.m.recog, open.m.param, open.m.tag, orc.showHp, (orc.charStatus & STATE_OPENHEATH) !== 0]).toEqual([orc.id, 30, 30, true, true]);
    statusRun(s.ctx, orc, 27_000);
    expect(orc.showHp).toBe(true);
    statusRun(s.ctx, orc, 27_001);
    expect([orc.showHp, s.refIdents().includes(SM_CLOSEHEALTH)]).toEqual([false, true]);
  });
});
