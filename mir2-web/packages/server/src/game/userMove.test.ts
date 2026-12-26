// 传送戒指 @move (userMove.ts): ObjBase.pas:15190-15232 CmdUserMoveXY.
import { describe, expect, it } from 'vitest';
import { U_RINGL, U_RINGR } from '@mir2/shared/game/items';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { makeGameData } from '../data/gameData';
import { TEST_EXP } from '../testing/fakeContext';
import { ALL_TEST_ITEMS, stdRow } from '../testing/monsterDefs';
import { processSayMsg } from './chat';
import type { SpaceMoveEffect } from './context';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Player } from './player';
import { cmdUserMoveXY, hasTeleportRing, USER_MOVE_MS } from './userMove';

const STD_TP_RING = stdRow({ index: 240, name: '传送戒指', stdMode: 22, shape: 112, weight: 1, duraMax: 5000 });
const STD_RING = stdRow({ index: 241, name: '金戒指', stdMode: 22, shape: 0, weight: 1, duraMax: 5000 });
const data = makeGameData({ monsters: [], stdItems: [...ALL_TEST_ITEMS, STD_TP_RING, STD_RING], exp: TEST_EXP });
const flags = parseMapInfo('[0 比奇省 0]\n[D001 禁地 0] NOPOSITIONMOVE\n').maps;

function setup(map = '0') {
  const envir = new Envir<Creature>(map, walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent: GameMessage[] = [];
  const p = new Player(1, { name: 'Ring', account: 'a', job: 0, sex: 0, hair: 1, level: 30 }, envir, 5, 5, 0,
    (m) => sent.push(m), 0, (i) => data.stdByIndex.get(i));
  envir.add(p);
  const moves: [string, number | null, number | null, SpaceMoveEffect | undefined][] = [];
  const host = {
    mapFlags: (m: string) => flags.get(m)?.flags,
    spaceMove: (pl: Player, m: string, x: number | null, y: number | null, _now: number, effect?: SpaceMoveEffect) => {
      moves.push([m, x, y, effect]);
      return true;
    },
  };
  const texts = () => sent.filter((m) => m.ident === SM_SYSMESSAGE).map((m) => decodeString(m.body));
  return { envir, p, host, moves, texts };
}

const wear = (p: Player, slot: number, index: number) => {
  p.useItems[slot] = { makeIndex: 9, index, dura: 5000, duraMax: 5000 };
};

describe('cmdUserMoveXY (ObjBase.pas:15190-15232)', () => {
  it('needs a 传送戒指 on a ring slot', () => {
    const { p, host, moves, texts } = setup();
    wear(p, U_RINGL, STD_RING.index);
    expect(hasTeleportRing(p)).toBe(false);
    cmdUserMoveXY(host, p, '20', '20', 0);
    wear(p, U_RINGR, STD_TP_RING.index);
    expect(hasTeleportRing(p)).toBe(true);
    cmdUserMoveXY(host, p, '20', '21', 0);
    expect(texts()).toEqual(['您现在还无法使用此功能！！！']);
    expect(moves).toEqual([['0', 20, 21, 'ring']]);
  });

  it('waits 10 seconds between moves, and says how many are left', () => {
    const { p, host, moves, texts } = setup();
    wear(p, U_RINGL, STD_TP_RING.index);
    cmdUserMoveXY(host, p, '20', '20', 1_000);
    cmdUserMoveXY(host, p, '21', '20', 4_500);
    cmdUserMoveXY(host, p, '22', '20', 1_000 + USER_MOVE_MS);
    cmdUserMoveXY(host, p, '23', '20', 1_001 + USER_MOVE_MS);
    expect(texts()).toEqual(['7秒之后才可以再使用此功能！！！', '0秒之后才可以再使用此功能！！！']);
    expect(moves.map((m) => m[1])).toEqual([20, 23]);
  });

  it('refuses a NOPOSITIONMOVE map and a cell with a creature on it', () => {
    const a = setup('D001');
    wear(a.p, U_RINGL, STD_TP_RING.index);
    cmdUserMoveXY(a.host, a.p, '20', '20', 0);
    expect(a.texts()).toEqual(['此地图禁止使用此命令！！！']);
    const b = setup();
    wear(b.p, U_RINGL, STD_TP_RING.index);
    cmdUserMoveXY(b.host, b.p, '5', '5', 0);
    expect(b.texts()).toEqual(['无法移动到地图: 0 X:5 Y:5']);
    expect([a.moves, b.moves]).toEqual([[], []]);
  });

  it('@move x y in chat runs it', () => {
    const { p, host, moves } = setup();
    wear(p, U_RINGL, STD_TP_RING.index);
    const chat = { players: [p], findPlayer: () => null, sendRef: () => {}, userMove: (pl: Player, sx: string, sy: string, now: number) => cmdUserMoveXY(host, pl, sx, sy, now) };
    processSayMsg(chat, p, '@Move 30 12', 0);
    expect(moves).toEqual([['0', 30, 12, 'ring']]);
  });
});
