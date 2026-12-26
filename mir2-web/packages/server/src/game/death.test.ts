import { describe, expect, it } from 'vitest';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { defaultMapFlags } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { GROUP_EXP_RANGE } from '@mir2/shared/game/shop';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeAbility } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_ABILITY, SM_GROUPCANCEL, SM_HEALTHSPELLCHANGED, SM_LEVELUP, SM_NOWDEATH, SM_SUBABILITY, SM_WINEXP,
} from '@mir2/shared/protocol/idents';
import { decodeCharDesc } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext } from '../testing/fakeContext';
import { HEN, SCARECROW } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { die, gainExp } from './death';
import { Envir } from './envir';
import { clientAddGroupMember, clientCreateGroup, groupOf, resetGroupState, setAllowGroup } from './group';
import { Monster } from './monster';
import { Player } from './player';

function setup() {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1 }, envir, 10, 10, 0, (m) => sent.push(m));
  p.maxExp = 100;
  envir.add(p);
  const ctx = fakeContext(createRng(1));
  return { envir, sent, p, ctx };
}

describe('gainExp (ObjBase.pas:1828-1872)', () => {
  it('adds exp and sends SM_WINEXP without a level-up', () => {
    const { sent, p, ctx } = setup();
    gainExp(ctx, p, 15);
    expect(p.exp).toBe(15);
    expect(sent.map((m) => [m.ident, m.recog, m.param, m.tag])).toEqual([[SM_WINEXP, 15, 15, 0]]);
  });

  it('raises one level, keeps the overflow, fills HP/MP and sends LEVELUP, ABILITY, SUBABILITY, HEALTHSPELLCHANGED', () => {
    const { sent, p, ctx } = setup();
    p.exp = 95;
    p.hp = 3;
    gainExp(ctx, p, 330);
    expect([p.level, p.exp, p.maxExp, p.hp, p.maxHp, p.mp]).toEqual([2, 325, 200, 24, 24, 18]);
    expect(sent.map((m) => m.ident)).toEqual([SM_WINEXP, SM_LEVELUP, SM_ABILITY, SM_SUBABILITY, SM_HEALTHSPELLCHANGED]);
    expect([sent[0].recog, sent[0].param]).toEqual([325, 330]);
    expect([sent[1].recog, sent[1].param]).toEqual([325, 2]);
    const a = decodeAbility(sent[2].body);
    expect([a.level, a.hp, a.maxHp, a.exp, a.maxExp, sent[2].param]).toEqual([2, 24, 24, 325, 200, 99 * 256]);
    expect(sent[3].param).toBe(15 * 256 + 5);
  });
});

describe('die (ObjBase.pas:20765-21071)', () => {
  it('gives the monster exp to the exp hitter, drops loot owned by it and sends SM_NOWDEATH', () => {
    const { envir, sent, p, ctx } = setup();
    const m = new Monster(7, SCARECROW, envir, 11, 10, 3, 0);
    envir.add(m);
    m.setLastHiter(p, 0);
    const looted: [Monster, Player | null][] = [];
    die(ctx, m, 500, (mm, owner) => looted.push([mm, owner]));
    expect([m.death, m.deathTick, p.exp]).toEqual([true, 500, 15]);
    expect(sent.map((x) => x.ident)).toEqual([SM_WINEXP]);
    expect(looted).toEqual([[m, p]]);
    const d = ctx.refs[0];
    expect([d.from, d.includeSelf, d.m.ident, d.m.recog, d.m.param, d.m.tag, d.m.series]).toEqual([m, true, SM_NOWDEATH, 7, 11, 10, 3]);
    expect(decodeCharDesc(d.m.body).feature).toBe(m.feature());
  });

  it('not Delphi: records the gained kill exp on the map where the monster dies (all players and bots)', () => {
    const { envir, p, ctx } = setup();
    const rec: [string, number, number][] = [];
    const c = { ...ctx, recordKillExp: (map: string, exp: number, botExp: number) => rec.push([map, exp, botExp]) };
    const m = new Monster(7, SCARECROW, envir, 11, 10, 3, 0);
    envir.add(m);
    m.setLastHiter(p, 0);
    die(c, m, 500, () => {});
    p.bot = true;
    const m2 = new Monster(8, SCARECROW, envir, 12, 10, 3, 0);
    envir.add(m2);
    m2.setLastHiter(p, 0);
    die(c, m2, 600, () => {});
    expect(rec).toEqual([['0', 15, 0], ['0', 15, 15]]);
  });

  it('not Delphi: MapDef.expRate (幻境 2) multiplies the kill exp on that map', () => {
    const { envir, p, ctx } = setup();
    ctx.data.mapInfo.maps.set('0', { id: '0', fileId: '0', title: '幻境一层', flags: defaultMapFlags(), expRate: 2 });
    const m = new Monster(7, SCARECROW, envir, 11, 10, 3, 0);
    envir.add(m);
    m.setLastHiter(p, 0);
    die(ctx, m, 500, () => {});
    expect(p.exp).toBe(30);
  });

  it('animals (hen, deer) give exp but drop nothing; no last hitter means no exp', () => {
    const { envir, p, ctx } = setup();
    const hen = new Monster(8, HEN, envir, 12, 10, 0, 0);
    hen.setLastHiter(p, 0);
    const looted: Monster[] = [];
    die(ctx, hen, 10, (mm) => looted.push(mm));
    expect([p.exp, looted]).toEqual([9, []]);
    const other = new Monster(9, SCARECROW, envir, 13, 10, 0, 0);
    die(ctx, other, 10, (mm) => looted.push(mm));
    expect([p.exp, looted]).toEqual([9, [other]]);
  });

  it('a dying player gets SM_NOWDEATH too, loses queued actions and the potion/Healing pools, and scatters the bag first', () => {
    const { envir, p, ctx } = setup();
    p.enqueue(3011, 11, 10, 2, 0);
    p.incHealth = 20;
    p.incSpell = 5;
    p.incHealing = 35;
    const scattered: Player[] = [];
    die(ctx, p, 1000, () => {}, (q) => {
      scattered.push(q);
      expect(ctx.refs).toEqual([]);
    });
    expect([p.death, p.queue.length, p.incHealth, p.incSpell, p.incHealing, scattered]).toEqual([true, 0, 0, 0, 0, [p]]);
    expect(ctx.refs.map((r) => [r.m.ident, r.includeSelf])).toEqual([[SM_NOWDEATH, true]]);

    const m = new Monster(9, SCARECROW, envir, 12, 10, 0, 0);
    m.incHealth = 10;
    m.incSpell = 8;
    m.incHealing = 40;
    die(ctx, m, 1200, () => {});
    expect([m.incHealth, m.incSpell, m.incHealing]).toEqual([0, 0, 0]);
  });

  it('splits monster kill exp among qualified group members within 12 cells and excludes dead/far/other-map members', () => {
    const { envir } = setup();
    const otherEnvir = new Envir<Creature>('1', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
    const expCfg = parseExpsIni('Level1=100\nLevel2=200\nLevel3=300\nHighLevelKillMonFixExp=0\n');
    const data = makeGameData({ monsters: [SCARECROW], stdItems: [], exp: expCfg });
    const ctx = fakeContext(createRng(1), data);

    const ann = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 0, hair: 1, level: 1 }, envir, 10, 10, 0, () => {});
    const bob = new Player(2, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 1, level: 2 }, envir, 10 + GROUP_EXP_RANGE, 10 + GROUP_EXP_RANGE, 0, () => {});
    const far = new Player(3, { name: 'Far', account: 'c', job: 0, sex: 0, hair: 1, level: 5 }, envir, 10 + GROUP_EXP_RANGE + 1, 10, 0, () => {});
    const dead = new Player(4, { name: 'Dead', account: 'd', job: 0, sex: 0, hair: 1, level: 5 }, envir, 11, 10, 0, () => {});
    dead.death = true;
    const away = new Player(5, { name: 'Away', account: 'e', job: 0, sex: 0, hair: 1, level: 5 }, otherEnvir, 10, 10, 0, () => {});
    for (const p of [ann, bob, far, dead]) envir.add(p);
    otherEnvir.add(away);

    for (const p of [bob, far, away]) setAllowGroup(p, true);
    const find = (n: string) => [ann, bob, far, away].find((p) => p.name === n) ?? null;
    clientCreateGroup(find, ann, 'Bob');
    clientAddGroupMember(find, ann, 'Far');
    clientAddGroupMember(find, ann, 'Away');
    // Force-add a dead member scenario by adding while alive and then dying: covered separately; here test alive/far/otherMap.

    const m = new Monster(20, { ...SCARECROW, exp: 100 }, envir, 11, 10, 0, 0);
    envir.add(m);
    m.setLastHiter(ann, 0);
    die(ctx, m, 100, () => {});
    // Bonus for 2 qualified members = 1.3 -> 130 total, split by levels [1, 2] => round(130/3*1)=43, round(130/3*2)=87.
    expect([ann.exp, bob.exp, far.exp, away.exp]).toEqual([43, 87, 0, 0]);

    // Solo fallback when only receiver qualifies (move Bob out of range)
    envir.relocate(bob, 35, 35);
    const m2 = new Monster(21, { ...SCARECROW, exp: 100 }, envir, 11, 10, 0, 0);
    envir.add(m2);
    m2.setLastHiter(ann, 0);
    die(ctx, m2, 200, () => {});
    expect(ann.exp).toBe(43 + 100);

    resetGroupState(ann);
  });

  it('removes a dying player from its group immediately (ObjBase.pas:21042)', () => {
    const { envir, ctx } = setup();
    const bobSent: GameMessage[] = [];
    const annSent: GameMessage[] = [];
    const ann = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 0, hair: 1, level: 1 }, envir, 10, 10, 0, (m) => annSent.push(m));
    const bob = new Player(2, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 1, level: 1 }, envir, 11, 10, 0, (m) => bobSent.push(m));
    envir.add(ann);
    envir.add(bob);
    setAllowGroup(bob, true);
    clientCreateGroup((n) => (n === 'Bob' ? bob : n === 'Ann' ? ann : null), ann, 'Bob');
    bobSent.length = 0;

    die(ctx, bob, 500, () => {});
    expect([groupOf(ann), groupOf(bob)]).toEqual([null, null]);
    expect(bobSent.some((m) => m.ident === SM_GROUPCANCEL)).toBe(true);
    resetGroupState(ann);
    resetGroupState(bob);
  });
});
