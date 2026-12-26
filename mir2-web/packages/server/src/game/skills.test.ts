import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeClientMagic, decodeMagicList } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_ADDMAGIC, SM_EAT_FAIL, SM_EAT_OK, SM_MAGIC_LVEXP, SM_SENDMYMAGIC, SM_WEIGHTCHANGED } from '@mir2/shared/protocol/idents';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { fakeContext, TEST_EXP } from '../testing/fakeContext';
import { ALL_MAGICS, magicDef } from '../testing/magicDefs';
import { ALL_TEST_ITEMS, STD_BOOK, STD_BOOK_FIREBALL, STD_BOOK_HEALING } from '../testing/monsterDefs';
import { clientUseItems } from './consume';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Player, type CharacterState } from './player';
import { clientChangeMagicKey, readBook, sendMyMagicMessage, trainMagic } from './skills';
import { World } from './world';

const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS], exp: TEST_EXP, magics: [...ALL_MAGICS] });
const item = (makeIndex: number, std: { index: number; duraMax: number }) => ({ makeIndex, index: std.index, dura: std.duraMax, duraMax: std.duraMax });

function setup(ch: Partial<CharacterState> = {}) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Zed', account: 'a', job: 1, sex: 0, hair: 3, level: 7, ...ch }, envir, 5, 5, 0, (m) => sent.push(m), 0,
    (i) => data.stdByIndex.get(i), (id) => data.magics.get(id));
  envir.add(p);
  return { p, sent, ctx: fakeContext(createRng(1), data) };
}

const idents = (sent: GameMessage[]): number[] => sent.map((m) => m.ident);

describe('ReadBook through CM_EAT (ObjBase.pas:17360-17392, 23443-23477)', () => {
  it('a level-7 wizard learns Fireball from the book: SM_ADDMAGIC (level 0, no key), SM_EAT_OK, the book is gone', () => {
    const { p, sent, ctx } = setup({ bag: [item(5, STD_BOOK_FIREBALL)] });
    clientUseItems(ctx, p, 5, 0);
    expect(p.magics).toEqual([{ id: 1, level: 0, train: 0, key: 0 }]);
    expect(p.bag).toEqual([]);
    expect(idents(sent)).toEqual([SM_ADDMAGIC, SM_EAT_OK, SM_WEIGHTCHANGED]);
    expect(sent[0].series).toBe(1);
    expect(decodeClientMagic(sent[0].body)).toEqual({ key: 0, level: 0, curTrain: 0, def: magicDef(1) });
  });

  it('refuses another job, a level below NeedL1, a known skill and a book without a skill row; the book stays', () => {
    const warrior = setup({ job: 0, bag: [item(5, STD_BOOK_FIREBALL)] });
    clientUseItems(warrior.ctx, warrior.p, 5, 0);
    const young = setup({ level: 6, bag: [item(5, STD_BOOK_FIREBALL)] });
    clientUseItems(young.ctx, young.p, 5, 0);
    const known = setup({ magics: [{ id: 1, level: 2, train: 5, key: 0 }], bag: [item(5, STD_BOOK_FIREBALL)] });
    expect(readBook(known.ctx, known.p, STD_BOOK_FIREBALL)).toBe(false);
    const taoist = setup({ job: 2, bag: [item(6, STD_BOOK_HEALING), item(7, STD_BOOK)] });
    clientUseItems(taoist.ctx, taoist.p, 7, 0); // 基本剑术 is a warrior skill
    for (const s of [warrior, young, taoist]) expect(idents(s.sent)).toEqual([SM_EAT_FAIL]);
    expect([warrior.p.bag.length, young.p.bag.length, taoist.p.bag.length]).toEqual([1, 1, 2]);
    clientUseItems(taoist.ctx, taoist.p, 6, 0);
    expect(taoist.p.magics.map((m) => m.id)).toEqual([2]);
  });
});

describe('skill list and keys', () => {
  it('SM_SENDMYMAGIC lists every learned skill with its row; Series = count', () => {
    const { p } = setup({ magics: [{ id: 11, level: 2, train: 40, key: 0x31 }, { id: 1, level: 0, train: 3, key: 0 }] });
    const m = sendMyMagicMessage(p);
    expect([m.ident, m.series]).toEqual([SM_SENDMYMAGIC, 2]);
    expect(decodeMagicList(m.body).map((c) => [c.def.id, c.level, c.curTrain, c.key])).toEqual([[11, 2, 40, 0x31], [1, 0, 3, 0]]);
  });

  it('CM_MAGICKEYCHANGE sets the key of a learned skill and ignores unknown ids', () => {
    const { p } = setup({ magics: [{ id: 1, level: 0, train: 0, key: 0 }] });
    clientChangeMagicKey(p, 1, 0x32);
    clientChangeMagicKey(p, 9, 0x31);
    expect(p.magics).toEqual([{ id: 1, level: 0, train: 0, key: 0x32 }]);
  });

  it('Fencing level 2 adds 6 accuracy at the next RecalcAbilitys (ObjBase.pas:18588-18593)', () => {
    const { p } = setup({ job: 0, magics: [{ id: 3, level: 2, train: 0, key: 0 }] });
    expect(p.hitPoint).toBe(5 + 6);
  });
});

describe('training (Magic.pas:723-729, CheckMagicLevelup ObjBase.pas:21822-21848)', () => {
  it('levels up when the points reach L1Train and sends SM_MAGIC_LVEXP 800 ms later', () => {
    const { p, sent, ctx } = setup({ magics: [{ id: 1, level: 0, train: 19, key: 0 }] });
    expect(trainMagic(ctx, p, p.magics[0], 3, 1000, 100)).toBe(true);
    expect(p.magics[0]).toEqual({ id: 1, level: 1, train: 2, key: 0 });
    ctx.runDue(899);
    expect(sent).toEqual([]);
    ctx.runDue(900);
    expect([sent[0].ident, sent[0].recog, sent[0].param, sent[0].tag, sent[0].series]).toEqual([SM_MAGIC_LVEXP, 1, 1, 2, 0]);
  });

  it('a plain gain sends the points after the given delay; no training below the next NeedL', () => {
    const { p, sent, ctx } = setup({ magics: [{ id: 1, level: 1, train: 0, key: 0 }], level: 8 });
    expect(trainMagic(ctx, p, p.magics[0], 2, 1000, 0)).toBe(false);
    expect(p.magics[0].train).toBe(0); // level 1 needs character level 9
    p.level = 9;
    trainMagic(ctx, p, p.magics[0], 2, 1000, 0);
    ctx.runDue(1000);
    expect(sent.map((m) => [m.ident, m.param, m.tag])).toEqual([[SM_MAGIC_LVEXP, 1, 2]]);
  });
});

describe('World logon and save', () => {
  it('sends the skill list at logon and saves the skills with the character', () => {
    const w = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(3), data });
    const sent: GameMessage[] = [];
    const p = w.enter({ name: 'Zed', account: 'a', job: 1, sex: 0, hair: 3, level: 9, magics: [{ id: 1, level: 1, train: 4, key: 0x31 }] },
      { map: '0', x: 20, y: 20, dir: 0 }, (m) => sent.push(m), 0);
    const list = sent.find((m) => m.ident === SM_SENDMYMAGIC)!;
    expect(decodeMagicList(list.body).map((c) => [c.def.name, c.level, c.curTrain, c.key])).toEqual([['火球术', 1, 4, 0x31]]);
    p.magics[0].train = 9;
    expect(w.leave(p).magics).toEqual([{ id: 1, level: 1, train: 9, key: 0x31 }]);
  });
});
