import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeBatch, encodeBatch, makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import * as I from '@mir2/shared/protocol/idents';
import {
  actionMessage, decodeCharList, decodeString, encodeCredentials, encodeNewChar, encodeString,
} from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { Database } from '../db/database';
import { World } from '../game/world';
import { Session } from './session';

interface Client {
  s: Session;
  sent: GameMessage[];
  closed: boolean;
}

function setup() {
  const db = new Database(':memory:');
  const world = new World({ loadMap: () => parseMap(buildMapBytes(40, 40)), home: { map: '0', x: 20, y: 20 }, rng: createRng(1) });
  const registry = new Map<string, Session>();
  let clock = 1000;
  const client = (): Client => {
    const c = { sent: [], closed: false } as unknown as Client;
    c.s = new Session({
      db, world, registry, now: () => clock, wallClock: () => 1_000_000, log: () => {}, serverName: 'test',
      transport: { send: (bytes) => c.sent.push(...decodeBatch(bytes)), close: () => { c.closed = true; } },
    });
    return c;
  };
  const tick = (ms: number): void => {
    clock += ms;
    world.tick(clock);
  };
  return { db, world, client, tick };
}

/** Sends messages, waits for the handlers, flushes, and returns what the session sent. */
async function exchange(c: Client, ...msgs: GameMessage[]): Promise<GameMessage[]> {
  c.sent.length = 0;
  c.s.receive(encodeBatch(msgs));
  await c.s.idle();
  c.s.flush();
  return [...c.sent];
}

const cred = (account: string, password = 'pw'): Uint8Array => encodeCredentials({ account, password });
const idents = (ms: GameMessage[]): number[] => ms.map((m) => m.ident);

async function loggedIn(env: ReturnType<typeof setup>, account: string): Promise<Client> {
  const c = env.client();
  await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred(account)));
  await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred(account)));
  return c;
}

describe('Session login stage', () => {
  it('creates an account and logs in', async () => {
    const env = setup();
    const c = env.client();
    expect(idents(await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('ann01'))))).toEqual([I.SM_NEWID_SUCCESS]);
    const dup = await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('ANN01')));
    expect([dup[0].ident, dup[0].recog]).toEqual([I.SM_NEWID_FAIL, 0]);
    const bad = await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('a b')));
    expect([bad[0].ident, bad[0].recog]).toEqual([I.SM_NEWID_FAIL, -1]);
    const ok = await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('ann01')));
    expect([ok[0].ident, ok[0].series, decodeString(ok[0].body)]).toEqual([I.SM_PASSOK_SELECTSERVER, 1, 'test']);
    expect(c.s.stage).toBe('select');
  }, 20_000);

  it('reports unknown accounts, wrong passwords and the 5-error lock', async () => {
    const env = setup();
    const c = env.client();
    expect((await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('nobody'))))[0].recog).toBe(0);
    await exchange(c, makeMessage(I.CM_ADDNEWUSER, {}, cred('lockme')));
    for (let i = 0; i < 5; i++) {
      const r = await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('lockme', 'wrong')));
      expect([r[0].ident, r[0].recog]).toEqual([I.SM_PASSWD_FAIL, -1]);
    }
    expect((await exchange(c, makeMessage(I.CM_IDPASSWORD, {}, cred('lockme'))))[0].recog).toBe(-2);
    expect(c.s.stage).toBe('login');
  }, 20_000);

  it('ignores messages of another stage', async () => {
    const env = setup();
    const c = env.client();
    expect(await exchange(c, makeMessage(I.CM_QUERYCHR))).toEqual([]);
    expect([c.s.stage, c.closed]).toEqual(['login', false]);
  });

  it('disconnects on a malformed batch or body', async () => {
    const env = setup();
    const c1 = env.client();
    c1.s.receive(new Uint8Array([1, 2, 3]));
    expect([c1.s.stage, c1.closed]).toEqual(['closed', true]);
    const c2 = env.client();
    await exchange(c2, makeMessage(I.CM_IDPASSWORD, {}, new Uint8Array([1])));
    expect([c2.s.stage, c2.closed]).toEqual(['closed', true]);
  });

  it('fails a second login of the same account with -3 and kicks the first session', async () => {
    const env = setup();
    const first = await loggedIn(env, 'dup');
    const second = env.client();
    const r = await exchange(second, makeMessage(I.CM_IDPASSWORD, {}, cred('dup')));
    expect([r[0].ident, r[0].recog]).toEqual([I.SM_PASSWD_FAIL, -3]);
    expect([first.s.stage, first.closed]).toEqual(['closed', true]);
    expect(second.s.stage).toBe('login');
  }, 20_000);
});

describe('Session select and game stages', () => {
  it('applies the new-character rules and deletes characters', async () => {
    const env = setup();
    const c = await loggedIn(env, 'acc');
    const newChr = async (name: string, hair = 3): Promise<number[]> => {
      const r = await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name, hair, job: 0, sex: 0 })));
      return [r[0].ident, r[0].recog];
    };
    expect(await newChr('ab')).toEqual([I.SM_NEWCHR_FAIL, 0]);
    expect(await newChr('Ann', 2)).toEqual([I.SM_NEWCHR_FAIL, 0]);
    expect(await newChr('Ann')).toEqual([I.SM_NEWCHR_SUCCESS, 0]);
    expect(await newChr('ann')).toEqual([I.SM_NEWCHR_FAIL, 2]);
    expect(await newChr('Bob')).toEqual([I.SM_NEWCHR_SUCCESS, 0]);
    // Not Delphi: 4 characters per account (Delphi 2).
    expect(await newChr('Cat')).toEqual([I.SM_NEWCHR_SUCCESS, 0]);
    expect(await newChr('Dan')).toEqual([I.SM_NEWCHR_SUCCESS, 0]);
    expect(await newChr('Eve')).toEqual([I.SM_NEWCHR_FAIL, 3]);
    const q = await exchange(c, makeMessage(I.CM_QUERYCHR));
    expect([q[0].ident, q[0].recog]).toEqual([I.SM_QUERYCHR, 4]);
    expect(decodeCharList(q[0].body).map((x) => [x.name, x.hair])).toEqual([['Ann', 3], ['Bob', 3], ['Cat', 3], ['Dan', 3]]);
    expect(idents(await exchange(c, makeMessage(I.CM_DELCHR, {}, encodeString('Bob'))))).toEqual([I.SM_DELCHR_SUCCESS]);
    expect(idents(await exchange(c, makeMessage(I.CM_DELCHR, {}, encodeString('Bob'))))).toEqual([I.SM_DELCHR_FAIL]);
  }, 20_000);

  it('enters the world, walks, and saves the position on close', async () => {
    const env = setup();
    const c = await loggedIn(env, 'walker');
    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
    const start = await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
    expect(idents(start)).toEqual([I.SM_STARTPLAY, I.SM_NEWMAP, I.SM_LOGON, I.SM_USERNAME, I.SM_ABILITY, I.SM_SUBABILITY, I.SM_CHARSTATUSCHANGED, I.SM_SENDUSEITEMS, I.SM_BAGITEMS, I.SM_SENDMYMAGIC, I.SM_SERVERCONFIG, I.SM_MAPDESCRIPTION]);
    expect(c.s.stage).toBe('game');
    const logon = start[2];
    expect(await exchange(c, actionMessage(I.CM_WALK, logon.param, logon.tag + 1, 4))).toEqual([]);
    env.tick(10);
    c.s.flush();
    expect(idents(c.sent)).toContain(I.SM_ACTION_GOOD);
    c.s.close('test');
    expect(c.closed).toBe(true);
    expect(env.db.getCharacter('walker', 'Ann')).toMatchObject({ map: '0', x: logon.param, y: logon.tag + 1, dir: 4 });
  }, 20_000);

  it('answers an unknown character with SM_STARTFAIL and closes on a bad direction', async () => {
    const env = setup();
    const c = await loggedIn(env, 'acc2');
    expect(idents(await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Nobody'))))).toEqual([I.SM_STARTFAIL]);
    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
    await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
    await exchange(c, actionMessage(I.CM_TURN, 0, 0, 9));
    expect([c.s.stage, c.closed]).toEqual(['closed', true]);
  }, 20_000);
});

describe('Session M3: item messages and Restart', () => {
  it('CM_SOFTCLOSE saves the character and goes back to character select; the dead come back at home with HP 14', async () => {
    const env = setup();
    const c = await loggedIn(env, 'restart');
    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
    const start = await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
    const id = start[2].recog;
    env.world.findPlayer('Ann')!.hp = 0;
    env.tick(300);
    c.s.flush();
    expect(env.world.findPlayer('Ann')!.death).toBe(true);
    expect(await exchange(c, makeMessage(I.CM_SOFTCLOSE))).toEqual([]);
    expect([c.s.stage, c.closed, env.world.findPlayer('Ann')]).toEqual(['select', false, null]);
    expect(env.db.getCharacter('restart', 'Ann')!.hp).toBe(0);
    const q = await exchange(c, makeMessage(I.CM_QUERYCHR));
    expect(q[0].ident).toBe(I.SM_QUERYCHR);
    const again = await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
    expect(again[2].ident).toBe(I.SM_LOGON);
    expect(again[2].recog).not.toBe(id);
    const p = env.world.findPlayer('Ann')!;
    expect([p.hp, Math.abs(p.x - 20) <= 2, Math.abs(p.y - 20) <= 2]).toEqual([14, true, true]);
  }, 20_000);

  it('routes CM_EAT, CM_DROPITEM, CM_DROPGOLD, CM_TAKEONITEM, CM_TAKEOFFITEM in the game stage', async () => {
    const env = setup();
    const c = await loggedIn(env, 'items');
    await exchange(c, makeMessage(I.CM_NEWCHR, {}, encodeNewChar({ name: 'Ann', hair: 3, job: 0, sex: 1 })));
    await exchange(c, makeMessage(I.CM_SELCHR, {}, encodeString('Ann')));
    const name = encodeString('x');
    expect(idents(await exchange(c, makeMessage(I.CM_EAT, { recog: 5 }, name)))).toEqual([I.SM_EAT_FAIL]);
    expect(idents(await exchange(c, makeMessage(I.CM_DROPITEM, { recog: 5 }, name)))).toEqual([I.SM_DROPITEM_FAIL]);
    expect(idents(await exchange(c, makeMessage(I.CM_TAKEONITEM, { recog: 5, param: 1 }, name)))).toEqual([I.SM_TAKEON_FAIL]);
    expect(idents(await exchange(c, makeMessage(I.CM_TAKEOFFITEM, { recog: 5, param: 1 }, name)))).toEqual([I.SM_TAKEOFF_FAIL]);
    expect(await exchange(c, makeMessage(I.CM_DROPGOLD, { recog: 5 }))).toEqual([]);
    expect(c.s.stage).toBe('game');
  }, 20_000);
});
