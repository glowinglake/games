import { afterEach, describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import { makeMonsterFeature } from '@mir2/shared/game/monsters';
import { moveClock, playerTickMs } from './actor';
import { HumanActor } from './humanActor';
import { MonsterActor } from './monsterActor';

/** Plays the action from `start` and returns how long it lasts (ms, in 10 ms steps). */
function duration(a: HumanActor | MonsterActor, start: number): number {
  for (let t = start; t < start + 5000; t += 10) {
    a.update(t);
    if (a.action === 'stand') return t - start;
  }
  return -1;
}

describe('player speed (server MIR2_PLAYER_SPEED, not Delphi)', () => {
  afterEach(() => {
    moveClock.playerSpeed = 1;
    moveClock.smooth = false;
  });

  it('plays a player hit 1.5 times faster; a monster hit keeps the Delphi time', () => {
    const slow = new HumanActor(1, 10, 10, 2, nakedHumanFeature(0, 0), 0);
    slow.enqueue({ action: 'hit', x: 10, y: 10, dir: 2 });
    slow.moveTick(0);
    const normal = duration(slow, 0);
    moveClock.playerSpeed = 1.5;
    const fast = new HumanActor(1, 10, 10, 2, nakedHumanFeature(0, 0), 0);
    fast.enqueue({ action: 'hit', x: 10, y: 10, dir: 2 });
    fast.moveTick(0);
    expect(duration(fast, 0)).toBeCloseTo(normal / 1.5, -2);
    const hen = new MonsterActor(2, 10, 10, 0, makeMonsterFeature(11, 0, 160), 0);
    hen.enqueue({ action: 'hit', x: 10, y: 10, dir: 0 });
    hen.moveTick(0);
    const henFast = duration(hen, 0);
    moveClock.playerSpeed = 1;
    const hen2 = new MonsterActor(2, 10, 10, 0, makeMonsterFeature(11, 0, 160), 0);
    hen2.enqueue({ action: 'hit', x: 10, y: 10, dir: 0 });
    hen2.moveTick(0);
    expect(henFast).toBe(duration(hen2, 0));
  });

  it('a player tick is 100 / speed ms, and smooth gliding follows the player tick', () => {
    moveClock.playerSpeed = 1.5;
    moveClock.smooth = true;
    expect(playerTickMs()).toBeCloseTo(66.67, 1);
    const a = new HumanActor(2, 10, 10, 2, nakedHumanFeature(0, 0), 0);
    a.enqueue({ action: 'walk', x: 11, y: 10, dir: 2 });
    moveClock.playerTickAt = 100;
    a.moveTick(100);
    const v = (t: number) => { const s = a.view(t); return s.rx * 48 + s.shiftX; };
    expect(v(100)).toBe(480);
    expect(v(100 + playerTickMs() / 2)).toBe(484); // half of the first 8 px step in half a player tick
  });
});
