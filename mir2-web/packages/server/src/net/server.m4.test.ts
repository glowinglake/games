// M4 simulation: fake WebSocket clients against the real server loop (10 ms ticks, real time). A wizard learns Fireball
// from a book, binds it to F1, kills a hen and keeps the skill after a new login; a taoist summons a skeleton that
// fights a half-orc. The level and the items come from the TEST-ONLY POST /test/player hook.
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, beforeAll, describe, expect, it } from 'vitest';
import { U_ARMRINGL } from '@mir2/shared/game/items';
import { parseExpsIni } from '@mir2/shared/game/levels';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { decodeClientMagic, decodeItemList, decodeMagicFire, decodeMagicList, decodeSpell, decodeStruck } from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import { encodeCredentials, encodeNewChar, encodeString } from '@mir2/shared/protocol/messages';
import { hiWord, loWord, makeLong } from '@mir2/shared/util/delphi';
import { makeGameData } from '../data/gameData';
import { FakeClient } from '../testing/fakeClient';
import { ALL_MAGICS } from '../testing/magicDefs';
import { ALL_TEST_ITEMS, HALF_ORC, HEN, SKELETON } from '../testing/monsterDefs';
import { createGameServer, type GameServer } from './server';

let server: GameServer;
let dir: string;
let url: string;
let base: string;

beforeAll(async () => {
  dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-sim4-'));
  writeFileSync(path.join(dir, '0.map'), buildMapBytes(60, 60));
  const data = makeGameData({
    monsters: [HEN, HALF_ORC, SKELETON], stdItems: [...ALL_TEST_ITEMS], magics: [...ALL_MAGICS],
    exp: parseExpsIni(Array.from({ length: 40 }, (_, i) => `Level${i + 1}=${(i + 1) * 1000}`).join('\n')),
  });
  server = await createGameServer({
    port: 0, host: '127.0.0.1', dbPath: ':memory:', mapDir: dir, home: { map: '0', x: 30, y: 30 }, seed: 44, log: () => {},
    data, spawnMaps: [], testHooks: true,
  });
  url = `ws://127.0.0.1:${server.port}/ws`;
  base = `http://127.0.0.1:${server.port}`;
});

afterAll(async () => {
  await server.close();
  rmSync(dir, { recursive: true, force: true });
});

interface Entered {
  id: number;
  x: number;
  y: number;
}

async function select(c: FakeClient, name: string): Promise<Entered> {
  c.send(makeMessage(I.CM_SELCHR, {}, encodeString(name)));
  const logon = await c.take((m) => m.ident === I.SM_LOGON);
  await c.take((m) => m.ident === I.SM_SENDMYMAGIC);
  return { id: logon.recog, x: logon.param, y: logon.tag };
}

async function enter(c: FakeClient, account: string, name: string, job: number): Promise<Entered> {
  c.send(makeMessage(I.CM_ADDNEWUSER, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_NEWID_SUCCESS);
  c.send(makeMessage(I.CM_IDPASSWORD, {}, encodeCredentials({ account, password: 'pw' })));
  await c.take((m) => m.ident === I.SM_PASSOK_SELECTSERVER);
  c.send(makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair: 3, job, sex: 0 })));
  await c.take((m) => m.ident === I.SM_NEWCHR_SUCCESS);
  return select(c, name);
}

async function hook(pathName: string, body: object): Promise<{ id?: number; x?: number; y?: number }> {
  const r = await fetch(base + pathName, { method: 'POST', body: JSON.stringify(body) });
  expect(r.status).toBe(200);
  return (await r.json()) as { id?: number; x?: number; y?: number };
}

/** The makeIndex of the next SM_ADDITEM (its body is one TClientItem). */
async function added(c: FakeClient, name: string): Promise<number> {
  const add = await c.take((m) => m.ident === I.SM_ADDITEM && decodeItemList(new Uint8Array([1, ...m.body]))[0].name === name);
  return decodeItemList(new Uint8Array([1, ...add.body]))[0].makeIndex;
}

/** CM_SPELL as ClMain.pas SendSpellMsg: Recog = MakeLong(x, y), Param = LoWord(target), Tag = skill, Series = HiWord(target). */
function spell(c: FakeClient, magicId: number, x: number, y: number, target: number): void {
  c.send(makeMessage(I.CM_SPELL, { recog: makeLong(x, y), param: loWord(target), tag: magicId, series: hiWord(target) }));
}

describe('M4 simulation (fake clients)', () => {
  it('a wizard reads Fireball, binds F1, kills a hen (the viewer sees the cast) and keeps the skill after a new login', async () => {
    const a = await FakeClient.connect(url);
    const b = await FakeClient.connect(url);
    const me = await enter(a, 'simwiz1', 'Merlin', 1);
    await enter(b, 'simwiz2', 'Viewer', 0);
    await hook('/test/player', { player: 'Merlin', level: 7, give: ['火球术'] });
    await a.take((m) => m.ident === I.SM_LEVELUP && m.param === 7);
    const book = await added(a, '火球术');

    a.send(makeMessage(I.CM_EAT, { recog: book }, encodeString('火球术')));
    const learned = decodeClientMagic((await a.take((m) => m.ident === I.SM_ADDMAGIC)).body);
    expect([learned.def.id, learned.level, learned.key]).toEqual([1, 0, 0]);
    await a.take((m) => m.ident === I.SM_EAT_OK);
    a.send(makeMessage(I.CM_MAGICKEYCHANGE, { recog: 1, param: '1'.charCodeAt(0) }));

    const hen = await hook('/test/spawn', { player: 'Merlin', monster: '鸡', dx: 3, dy: 0, hp: 1 });
    spell(a, 1, hen.x!, hen.y!, hen.id!);
    const fire = await a.take((m) => m.ident === I.SM_MAGICFIRE && m.recog === me.id);
    expect(decodeMagicFire(fire.body)).toBe(hen.id);
    const seen = await b.take((m) => m.ident === I.SM_SPELL && m.recog === me.id);
    expect([decodeSpell(seen.body), seen.param, seen.tag]).toEqual([1, hen.x, hen.y]);
    await b.take((m) => m.ident === I.SM_MAGICFIRE && m.recog === me.id);
    await b.take((m) => m.ident === I.SM_NOWDEATH && m.recog === hen.id, 3000);
    await a.take((m) => m.ident === I.SM_WINEXP, 3000);

    a.send(makeMessage(I.CM_SOFTCLOSE), makeMessage(I.CM_QUERYCHR));
    await a.take((m) => m.ident === I.SM_QUERYCHR);
    a.received.length = 0;
    a.send(makeMessage(I.CM_SELCHR, {}, encodeString('Merlin')));
    const list = decodeMagicList((await a.take((m) => m.ident === I.SM_SENDMYMAGIC)).body);
    expect(list.map((m) => [m.def.id, m.key])).toEqual([[1, '1'.charCodeAt(0)]]);
    expect(list[0].curTrain).toBeGreaterThan(0);
    await a.close();
    await b.close();
  }, 30_000);

  it('a taoist wears an amulet and summons a skeleton that fights a half-orc', async () => {
    const a = await FakeClient.connect(url);
    const b = await FakeClient.connect(url);
    const me = await enter(a, 'simtao1', 'Tao', 2);
    const w = await enter(b, 'simtao2', 'Watcher', 0);
    await hook('/test/player', { player: 'Tao', level: 19, give: ['召唤骷髅', '护身符'] });
    const book = await added(a, '召唤骷髅');
    const amulet = await added(a, '护身符');
    a.send(makeMessage(I.CM_EAT, { recog: book }, encodeString('召唤骷髅')));
    expect(decodeClientMagic((await a.take((m) => m.ident === I.SM_ADDMAGIC)).body).def.id).toBe(17);
    a.send(makeMessage(I.CM_TAKEONITEM, { recog: amulet, param: U_ARMRINGL }, encodeString('护身符')));
    await a.take((m) => m.ident === I.SM_TAKEON_OK);

    spell(a, 17, me.x, me.y - 1, 0);
    const dura = await a.take((m) => m.ident === I.SM_DURACHANGE);
    expect([dura.param, dura.recog]).toEqual([U_ARMRINGL, 9900]);
    const dig = await b.take((m) => m.ident === I.SM_DIGUP, 3000);
    const skeleton = dig.recog;

    // A half-orc on the far side from the watcher attacks the taoist or the skeleton; the skeleton fights back.
    const away = (a1: number, b1: number): number => (a1 >= b1 ? 2 : -2);
    await hook('/test/spawn', { player: 'Tao', monster: '半兽人', dx: away(me.x, w.x), dy: away(me.y, w.y), hp: 500 });
    const struck = await b.take((m) => m.ident === I.SM_STRUCK && decodeStruck(m.body).attackerId === skeleton, 25_000);
    expect(struck.series).toBeGreaterThan(0);
    await a.close();
    await b.close();
  }, 40_000);
});
