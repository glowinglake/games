import { describe, expect, it } from 'vitest';
import {
  CS_BUBBLE, CS_GREEN_POISON, CS_HIDE, POISON_DAMAGEARMOR, POISON_DECHEALTH, STATE_BUBBLEDEFENCEUP, STATE_DEFENCEUP,
  STATE_TRANSPARENT,
} from '@mir2/shared/game/magic';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeStruck } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_CHARSTATUSCHANGED, SM_HEALTHSPELLCHANGED, SM_STRUCK, SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { scriptedRng } from '@mir2/shared/util/scriptedRng';
import { fakeContext } from '../testing/fakeContext';
import { HALF_ORC } from '../testing/monsterDefs';
import { incHealthSpellRun } from './consume';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Monster } from './monster';
import { Player } from './player';
import {
  bubbleDefenceUp, defenceUp, greenPoisonPoint, magHealing, magStruck, magStruckDamage, makePoison, MSG_DEFENCE_NORMAL,
  openHealth, shieldDamage, statusRun,
} from './status';

function setup(level = 1) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Ann', account: 'a', job: 2, sex: 1, hair: 3, level }, envir, 5, 5, 0, (m) => sent.push(m));
  const m = new Monster(2, HALF_ORC, envir, 6, 5, 0, 0);
  envir.add(p);
  envir.add(m);
  return { p, m, sent, ctx: fakeContext(createRng(1)) };
}

const texts = (sent: GameMessage[]): string[] => sent.filter((x) => x.ident === SM_SYSMESSAGE).map((x) => decodeString(x.body));

describe('MakePosion and the status countdown (ObjBase.pas:22731-22757, 4155-4237)', () => {
  it('green poison sets the bit, tells everyone in view, and a longer time replaces a shorter one only', () => {
    const { m, ctx } = setup();
    makePoison(ctx, m, POISON_DECHEALTH, 10, 2, 0);
    expect([m.statusTimes[0], m.greenPoisonPoint, m.charStatus >>> 0]).toEqual([10, 2, CS_GREEN_POISON]);
    expect(ctx.refs.map((r) => [r.m.ident, r.m.recog, r.m.tag, r.includeSelf])).toEqual([[SM_CHARSTATUSCHANGED, 2, 0x8000, true]]);
    makePoison(ctx, m, POISON_DECHEALTH, 5, 1, 100);
    expect([m.statusTimes[0], m.greenPoisonPoint, ctx.refs.length]).toEqual([10, 1, 1]);
    makePoison(ctx, m, POISON_DECHEALTH, 20, 1, 200);
    expect(m.statusTimes[0]).toBe(20);
  });

  it('a poisoned player reads the time and the point', () => {
    const { p, sent, ctx } = setup();
    makePoison(ctx, p, POISON_DAMAGEARMOR, 15, 0, 0);
    expect(texts(sent)).toEqual(['你中毒了[时间:15秒，点数:0点].']);
  });

  it('red poison with point 0 does not overwrite an active green poison point', () => {
    const { p, ctx } = setup();
    makePoison(ctx, p, POISON_DECHEALTH, 30, 3, 0);
    makePoison(ctx, p, POISON_DAMAGEARMOR, 20, 0, 100);
    expect([p.statusTimes[POISON_DECHEALTH], p.statusTimes[POISON_DAMAGEARMOR], p.greenPoisonPoint, p.charStatus >>> 0])
      .toEqual([30, 20, 3, 0xc0000000]);
    statusRun(ctx, p, 2501);
    expect(p.hp).toBe(13); // 17 - (3 + 1)
  });

  it('counts down one second per 1000 ms; at 0 the bit goes and Hide ends', () => {
    const { p, ctx } = setup();
    p.statusTimes[STATE_TRANSPARENT] = 2;
    p.statusTicks[STATE_TRANSPARENT] = 0;
    p.hideMode = true;
    p.charStatus = CS_HIDE;
    statusRun(ctx, p, 1000);
    expect(p.statusTimes[STATE_TRANSPARENT]).toBe(2);
    statusRun(ctx, p, 1001);
    expect([p.statusTimes[STATE_TRANSPARENT], p.statusTicks[STATE_TRANSPARENT]]).toEqual([1, 1000]);
    statusRun(ctx, p, 2001);
    expect([p.statusTimes[STATE_TRANSPARENT], p.hideMode, p.charStatus]).toEqual([0, false, 0]);
    expect(ctx.refs.map((r) => [r.m.ident, r.m.param, r.m.tag])).toEqual([[SM_CHARSTATUSCHANGED, 0, 0]]);
  });

  it('green poison costs point + 1 HP every 2500 ms and stops regeneration for a while', () => {
    const { p, sent, ctx } = setup();
    makePoison(ctx, p, POISON_DECHEALTH, 60, 3, 0);
    p.healthTick = 200;
    // A level-1 taoist has 17 HP.
    statusRun(ctx, p, 2500);
    expect(p.hp).toBe(17);
    statusRun(ctx, p, 2501);
    expect([p.hp, p.healthTick]).toEqual([13, 0]);
    expect(sent.filter((x) => x.ident === SM_HEALTHSPELLCHANGED).map((x) => x.param)).toEqual([13]);
    statusRun(ctx, p, 5001);
    expect(p.hp).toBe(13);
    statusRun(ctx, p, 5002);
    expect(p.hp).toBe(9);
  });

  it('the Poisoning point is Round(level / 3 * (power / 10))', () => {
    expect([greenPoisonPoint(0, 40), greenPoisonPoint(3, 40), greenPoisonPoint(2, 30)]).toEqual([0, 4, 2]);
  });
});

describe('buffs and the Magic Shield (ObjBase.pas:24255-24348, 23838-23846)', () => {
  it('Bless Armour adds 2 + Level div 7 to AC high, says the seconds, and ends with a green text and a recalculation', () => {
    const { p, sent, ctx } = setup(14);
    const before = p.ac.hi;
    defenceUp(ctx, p, STATE_DEFENCEUP, 2, 0);
    expect(p.ac.hi).toBe(before + 4);
    expect(texts(sent)).toEqual(['防御力增加2秒']);
    let recalc = 0;
    statusRun(ctx, p, 1001, () => recalc++);
    statusRun(ctx, p, 2001, () => recalc++);
    expect([p.statusTimes[STATE_DEFENCEUP], p.ac.hi, recalc]).toEqual([0, before, 1]);
    expect(texts(sent)).toEqual(['防御力增加2秒', MSG_DEFENCE_NORMAL]);
  });

  it('the shield refuses a second cast, keeps 16 / 13 / 10 / 7 % of a hit (levels 0..3) and loses 3 s per hit (not below 1)', () => {
    const { p, ctx } = setup();
    expect(bubbleDefenceUp(ctx, p, 1, 5, 0)).toBe(true);
    expect(bubbleDefenceUp(ctx, p, 3, 50, 0)).toBe(false);
    expect([p.bubble, p.bubbleLevel, p.charStatus >>> 0]).toEqual([true, 1, CS_BUBBLE]);
    expect(shieldDamage(p, 100)).toBe(13);
    expect(p.statusTimes[STATE_BUBBLEDEFENCEUP]).toBe(2);
    shieldDamage(p, 10);
    expect(p.statusTimes[STATE_BUBBLEDEFENCEUP]).toBe(1);
    expect(shieldDamage(p, 0)).toBe(0);

    // Higher skill level takes less damage.
    p.statusTimes[STATE_BUBBLEDEFENCEUP] = 0;
    p.bubble = false;
    expect(bubbleDefenceUp(ctx, p, 3, 10, 0)).toBe(true);
    expect(shieldDamage(p, 100)).toBe(7);
  });

  it('a locked shield (CM_SHIELD_LOCK, not Delphi) neither counts down nor loses time to hits; unlocked it runs on', () => {
    const { p, ctx } = setup();
    expect(bubbleDefenceUp(ctx, p, 3, 5, 0)).toBe(true);
    p.bubbleLock = true;
    for (let t = 1001; t <= 60_001; t += 1000) statusRun(ctx, p, t);
    expect(shieldDamage(p, 100)).toBe(7);
    expect([p.bubble, p.statusTimes[STATE_BUBBLEDEFENCEUP]]).toEqual([true, 5]);
    p.bubbleLock = false;
    for (let t = 61_002; t <= 70_002; t += 1000) statusRun(ctx, p, t);
    expect([p.bubble, p.statusTimes[STATE_BUBBLEDEFENCEUP]]).toEqual([false, 0]);
  });
});

describe('magic damage (GetMagStruckDamage ObjBase.pas:22441-22456, RM_MAGSTRUCK 4500-4527)', () => {
  it('rolls MAC lo + Random(hi - lo + 1) and never goes below 0', () => {
    const { m } = setup();
    m.mac = { lo: 2, hi: 4 };
    expect(magStruckDamage(scriptedRng([1]), m, 10)).toBe(7);
    expect(magStruckDamage(scriptedRng([2]), m, 3)).toBe(0);
  });

  it('hurts the target, sends SM_STRUCK with the magic flag and queues the attacker for the monster AI', () => {
    const { p, m, ctx } = setup();
    expect(magStruck(ctx, m, p, 12, 0)).toBe(12);
    expect(m.hp).toBe(18);
    const s = ctx.refs.find((r) => r.m.ident === SM_STRUCK)!;
    expect([s.m.recog, s.m.param, s.m.tag, s.m.series, decodeStruck(s.m.body).magic, decodeStruck(s.m.body).attackerId]).toEqual([2, 18, 30, 12, true, 1]);
    expect(m.struckQueue).toEqual([p]);
  });

  it('red poison makes every hit 1.2 times stronger (StruckDamage)', () => {
    const { m } = setup();
    m.statusTimes[POISON_DAMAGEARMOR] = 5;
    m.struckDamage(10);
    expect(m.hp).toBe(18);
  });
});

describe('Healing pool (RM_MAGHEALING ObjBase.pas:4528-4541, Run 3780-3855)', () => {
  it('fills up to 300 and heals 5 HP per step on monsters too', () => {
    const { m } = setup();
    m.hp = 10;
    magHealing(m, 12);
    magHealing(m, 400);
    expect(m.incHealing).toBe(300);
    m.incHealing = 12;
    // Level 15: a step every 600 - 150 = 450 ms.
    incHealthSpellRun(m, 449);
    expect(m.hp).toBe(10);
    incHealthSpellRun(m, 450);
    expect([m.hp, m.incHealing]).toEqual([15, 7]);
  });

  it('magHealing and openHealth ignore dead or ghost creatures', () => {
    const { m, ctx } = setup();
    m.death = true;
    magHealing(m, 25);
    openHealth(ctx, m);
    expect([m.incHealing, m.showHp, ctx.refs.length]).toEqual([0, false, 0]);
  });
});
