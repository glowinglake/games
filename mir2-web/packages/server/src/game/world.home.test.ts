// TPlayObject.GetHomePoint (ObjBase.pas:9885-9917) and m_sHomeMap: a player's home is the last town start point it
// stood near (within 50 cells, checked every 3 s), saved with the character; escape / home scrolls and a respawn use it.
import { describe, expect, it } from 'vitest';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { RED_HOME } from '@mir2/shared/game/social';
import { createRng } from '@mir2/shared/util/rng';
import { HOME_POINT_INTERVAL_MS } from '../config';
import type { CharacterState } from './player';
import { World } from './world';

const map = parseMap(buildMapBytes(900, 900));
const world = () => new World({ loadMap: () => map, home: { map: '0', x: 289, y: 618 }, rng: createRng(1) });
const ch = (extra: Partial<CharacterState> = {}): CharacterState => ({ name: 'Hom', account: 'a', job: 0, sex: 0, hair: 1, level: 30, ...extra });

describe('GetHomePoint and the per-player home', () => {
  it('standing in 封魔谷 town makes it home within 3 s; a dungeon does not change it; leave() saves it', () => {
    const w = world();
    const p = w.enter(ch(), { map: '4', x: 240, y: 210, dir: 0 }, () => {}, 0);
    w.tick(10);
    expect(p.home).toEqual({ map: '4', x: 245, y: 215 });
    w.spaceMove(p, 'D2003', 27, 85, 20);
    w.tick(20 + HOME_POINT_INTERVAL_MS);
    expect(p.home).toEqual({ map: '4', x: 245, y: 215 });
    expect(w.leave(p).home).toEqual({ map: '4', x: 245, y: 215 });
  });

  it('49 cells away still counts, 50 does not (abs < 50)', () => {
    const w = world();
    const near = w.enter(ch({ name: 'Near' }), { map: '4', x: 245 + 49, y: 215, dir: 0 }, () => {}, 0);
    const far = w.enter(ch({ name: 'Far' }), { map: '4', x: 245 + 50, y: 215, dir: 0 }, () => {}, 0);
    w.tick(10);
    expect([near.home?.map, far.home]).toEqual(['4', null]);
  });

  it('a red name (PK level 2) always has the red home', () => {
    const w = world();
    const p = w.enter(ch({ pkPoint: 200 }), { map: '4', x: 245, y: 215, dir: 0 }, () => {}, 0);
    w.tick(10);
    expect(p.home).toEqual({ map: RED_HOME.map, x: RED_HOME.x, y: RED_HOME.y });
  });

  it('a dead character comes back near its own home (UsrEngn.pas:576-607), else near the world home', () => {
    const w = world();
    const own = w.enter(ch({ hp: 0, home: { map: '4', x: 245, y: 215 } }), { map: 'D2003', x: 27, y: 85, dir: 0 }, () => {}, 0);
    expect([own.envir.name, Math.abs(own.x - 245) <= 2, Math.abs(own.y - 215) <= 2]).toEqual(['4', true, true]);
    const none = w.enter(ch({ name: 'New', hp: 0 }), { map: 'D2003', x: 27, y: 85, dir: 0 }, () => {}, 0);
    expect(none.envir.name).toBe('0');
  });
});
