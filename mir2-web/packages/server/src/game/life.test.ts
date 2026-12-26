import { describe, expect, it } from 'vitest';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_HEALTHSPELLCHANGED } from '@mir2/shared/protocol/idents';
import { HEN } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { Envir } from './envir';
import { baseRun, type LifeHost } from './life';
import { Monster } from './monster';
import { Player } from './player';

const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));

function host() {
  const died: Creature[] = [];
  const ghosts: Creature[] = [];
  const h: LifeHost = { die: (c) => died.push(c), makeGhost: (c) => ghosts.push(c) };
  return { h, died, ghosts };
}

describe('baseRun (ObjBase.pas:3672-3920)', () => {
  it('regenerates MaxHP div 75 + 1 once m_nHealthTick reaches 450 units of 20 ms (remainders are lost)', () => {
    const { h } = host();
    const sent: GameMessage[] = [];
    const p = new Player(1, { name: 'Ann', account: 'a', job: 0, sex: 1, hair: 3, level: 1, hp: 10 }, envir, 5, 5, 0, (m) => sent.push(m));
    // Every call adds floor(250 / 20) = 12 units: 37 calls = 444, 38 calls = 456.
    for (let i = 1; i <= 37; i++) baseRun(h, p, i * 250);
    expect(p.hp).toBe(10);
    baseRun(h, p, 38 * 250);
    expect([p.hp, p.healthTick]).toEqual([11, 0]);
    expect(sent.map((m) => [m.ident, m.recog, m.param, m.tag, m.series])).toEqual([[SM_HEALTHSPELLCHANGED, 1, 11, 15, 19]]);
  });

  it('calls die at HP 0 and ghosts a monster corpse after 3 minutes', () => {
    const { h, died, ghosts } = host();
    const m = new Monster(2, HEN, envir, 6, 6, 0, 0);
    m.hp = 0;
    baseRun(h, m, 100);
    expect(died).toEqual([m]);
    m.death = true;
    m.deathTick = 100;
    baseRun(h, m, 180_100);
    expect(ghosts).toEqual([]);
    baseRun(h, m, 180_101);
    expect(ghosts).toEqual([m]);
  });

  it('drops a target that is more than 15 cells away and an exp hitter after 6 s', () => {
    const { h } = host();
    const m = new Monster(3, HEN, envir, 6, 6, 0, 0);
    const p = new Player(4, { name: 'Bob', account: 'b', job: 0, sex: 0, hair: 3, level: 1 }, envir, 22, 6, 0, () => {});
    m.setTarget(p, 0);
    m.setLastHiter(p, 0);
    baseRun(h, m, 100);
    expect(m.target).toBeNull();
    expect(m.expHitter).toBe(p);
    baseRun(h, m, 6001);
    expect([m.expHitter, m.lastHiter]).toEqual([null, p]);
  });
});
