import { describe, expect, it } from 'vitest';
import type { WalkGrid } from '@mir2/shared/game/movement';
import { planMove, type PlanInput } from './ownController';

function grid(blocked: string[] = []): WalkGrid {
  const set = new Set(blocked);
  return { width: 100, height: 100, isWalkable: (x, y) => x >= 0 && y >= 0 && x < 100 && y < 100 && !set.has(`${x},${y}`) };
}
const nobody = (): boolean => false;
const base: PlanInput = { x: 10, y: 10, dir: 4, targetX: 15, targetY: 10, mode: 'walk', canStartRun: false, runReadyCount: 0 };

describe('planMove (ClMain.pas:1852-2013)', () => {
  it('does nothing on the own cell', () => {
    expect(planMove({ ...base, targetX: 10 }, grid(), nobody)).toEqual({ move: null, runReadyCount: 0 });
  });

  it('walks one cell toward the target', () => {
    expect(planMove(base, grid(), nobody).move).toEqual({ action: 'walk', x: 11, y: 10, dir: 2 });
  });

  it('side-steps a map block: PrivDir first, then NextDir', () => {
    expect(planMove(base, grid(['11,10']), nobody).move).toEqual({ action: 'walk', x: 11, y: 9, dir: 1 });
    expect(planMove(base, grid(['11,10', '11,9']), nobody).move).toEqual({ action: 'walk', x: 11, y: 11, dir: 3 });
  });

  it('turns when all three cells are blocked, or does nothing if it already faces there', () => {
    const g = grid(['11,10', '11,9', '11,11']);
    expect(planMove(base, g, nobody).move).toEqual({ action: 'turn', x: 10, y: 10, dir: 2 });
    expect(planMove({ ...base, dir: 2 }, g, nobody).move).toBeNull();
  });

  it('does not side-step around a person (CrashMan)', () => {
    const someone = (x: number, y: number): boolean => x === 11 && y === 10;
    expect(planMove(base, grid(), someone).move).toEqual({ action: 'turn', x: 10, y: 10, dir: 2 });
  });

  it('run: the first step is a walk until the run-up count is 1', () => {
    expect(planMove({ ...base, mode: 'run' }, grid(), nobody)).toEqual({ move: { action: 'walk', x: 11, y: 10, dir: 2 }, runReadyCount: 1 });
    expect(planMove({ ...base, mode: 'run', runReadyCount: 1 }, grid(), nobody)).toEqual({ move: { action: 'run', x: 12, y: 10, dir: 2 }, runReadyCount: 1 });
    expect(planMove({ ...base, mode: 'run', canStartRun: true }, grid(), nobody).move).toEqual({ action: 'run', x: 12, y: 10, dir: 2 });
  });

  it('run falls back to a walk when the path is blocked or the target is 1 cell away', () => {
    expect(planMove({ ...base, mode: 'run', runReadyCount: 1 }, grid(['11,10']), nobody).move).toEqual({ action: 'walk', x: 11, y: 9, dir: 1 });
    expect(planMove({ ...base, mode: 'run', runReadyCount: 1, targetX: 11 }, grid(), nobody).move).toEqual({ action: 'walk', x: 11, y: 10, dir: 2 });
  });
});
