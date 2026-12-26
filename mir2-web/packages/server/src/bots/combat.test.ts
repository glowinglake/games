// Bot fighting per job: a wizard casts at range, a taoist summons with an amulet, a warrior hits next to it.
import { describe, expect, it } from 'vitest';
import { U_ARMRINGL, U_BUJUK } from '@mir2/shared/game/items';
import { CM_FIREHIT, CM_HIT, CM_SPELL } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { castSetup, wornItem } from '../testing/castSetup';
import { HEN, STD_AMULET, STD_POISON_GREY } from '../testing/monsterDefs';
import { fightStep, selfCare, wantRange, wizardOutOfMana, type FightTactics } from './combat';
import { personalityOf } from './personality';

const skill = (id: number) => [{ id, level: 1, train: 0, key: 0 }];
const skills = (...ids: number[]) => ids.map((id) => ({ id, level: 3, train: 0, key: 0 }));

describe('bot combat', () => {
  it('a wizard with 火球术 casts at a hen 4 cells away and wants range 4', () => {
    const s = castSetup({ rng: createRng(1), job: 1, level: 10, magics: skill(1) });
    const hen = s.monster(HEN, 14, 10);
    expect(wantRange(s.p)).toBe(4);
    expect(fightStep(s.p, hen, [hen], 0)).toBe('acted');
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_SPELL, magicId: 1, targetId: hen.id });
  });

  it('a taoist with an amulet and 召唤骷髅 summons when it has no pet', () => {
    const u = new Array(13).fill(null);
    u[U_ARMRINGL] = wornItem(9, STD_AMULET, 10000);
    const s = castSetup({ rng: createRng(1), job: 2, level: 19, magics: skill(17), useItems: u });
    expect(selfCare(s.p, 1, 0)).toBe(true);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_SPELL, magicId: 17 });
  });

  it('a warrior hits a hen next to it and must walk to one farther away', () => {
    const s = castSetup({ rng: createRng(1), job: 0, level: 5 });
    const near = s.monster(HEN, 11, 10);
    const far = s.monster(HEN, 15, 10);
    expect(fightStep(s.p, far, [far], 0)).toBe('approach');
    expect(fightStep(s.p, near, [near], 0)).toBe('acted');
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_HIT });
  });

  it('a warrior with 烈火剑法 casts it (Delphi charge), then hits with it; no cast again within the 10 s lock', () => {
    const s = castSetup({ rng: createRng(1), job: 0, level: 30, magics: skill(26) });
    s.p.bot = true;
    s.p.mp = 50;
    const hen = s.monster(HEN, 11, 10);
    fightStep(s.p, hen, [hen], 20_000);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_SPELL, magicId: 26 });
    expect(s.p.autoFireSword).toBe(false);
    s.p.fireHitSkill = true;
    s.p.latestFireHitTick = 20_000;
    fightStep(s.p, hen, [hen], 21_000);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_FIREHIT });
    s.p.fireHitSkill = false;
    fightStep(s.p, hen, [hen], 22_000);
    expect(s.p.queue.at(-1)?.ident).not.toBe(CM_SPELL);
  });

  it('a personality comes from the name, the same each time', () => {
    expect(personalityOf('张三')).toEqual(personalityOf('张三'));
    const focus = new Set(Array.from({ length: 200 }, (_, i) => personalityOf(`bot${i}`).focus));
    expect(focus).toEqual(new Set(['level', 'money', 'gear']));
  });

  it('a wizard farms with 雷电术, uses 冰咆哮 when 3 monsters stand together, and never hits with its weapon', () => {
    const s = castSetup({ rng: createRng(1), job: 1, level: 40, magics: skills(1, 5, 11, 33) });
    s.p.mp = 500;
    const hen = s.monster(HEN, 13, 10);
    fightStep(s.p, hen, [hen], 0);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_SPELL, magicId: 11 });
    const b = s.monster(HEN, 14, 10);
    const c = s.monster(HEN, 13, 11);
    fightStep(s.p, hen, [hen, b, c], 100);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_SPELL, magicId: 33 });
    // No MP: no weapon hit next to the monster (it steps away), and the brain sees it is out of mana.
    s.p.mp = 0;
    const near = s.monster(HEN, 11, 10);
    s.p.queue.length = 0;
    expect(fightStep(s.p, near, [near], 200)).toBe('acted');
    expect(s.p.queue.some((q) => q.ident === CM_HIT || q.ident === CM_SPELL)).toBe(false);
    expect(wizardOutOfMana(s.p)).toBe(true);
  });

  it('a taoist mixes: poison with the powder swapped in, the amulet back after, melee next to the target', () => {
    const u = new Array(13).fill(null);
    u[U_BUJUK] = wornItem(9, STD_AMULET, 10000);
    const s = castSetup({ rng: createRng(1), job: 2, level: 30, magics: skills(6, 13), useItems: u });
    s.p.mp = 200;
    s.p.bag.push(wornItem(20, STD_POISON_GREY, 5000));
    const worn: number[] = [];
    let roll = 0;
    const t: FightTactics = {
      pick: () => roll,
      wearCharm: (item) => {
        const i = s.p.bag.indexOf(item);
        const old = s.p.useItems[U_BUJUK];
        s.p.bag.splice(i, 1);
        if (old) s.p.bag.push(old);
        s.p.useItems[U_BUJUK] = item;
        worn.push(item.makeIndex);
        return true;
      },
    };
    expect(wantRange(s.p)).toBe(1);
    const hen = s.monster(HEN, 11, 10);
    // Roll 0: poison (powder worn first).
    fightStep(s.p, hen, [hen], 0, t);
    expect(worn).toEqual([20]);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_SPELL, magicId: 6 });
    // Roll 99: no poison, the amulet goes back on.
    roll = 99;
    fightStep(s.p, hen, [hen], 500, t);
    expect(worn).toEqual([20, 9]);
    // Roll 99 again with the amulet on: 灵魂火符; roll 0 on a poisoned target: a weapon hit.
    fightStep(s.p, hen, [hen], 1000, t);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_SPELL, magicId: 13 });
    hen.statusTimes[0] = 10;
    roll = 0;
    fightStep(s.p, hen, [hen], 1500, t);
    expect(s.p.queue.at(-1)).toMatchObject({ ident: CM_HIT });
  });
});
