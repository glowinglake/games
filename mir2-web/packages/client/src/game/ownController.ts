// The client's move decision for its own character: TfrmMain.ProcessActionMessages (ClMain.pas:1852-2013),
// walk and run part. Not in M1: doors (CheckDoorAction), horse run, spells. The caller checks the locks
// (CanNextAction, ServerAcceptNextAction, IsUnLockAction) and clears the target after every step (ClMain.pas:1990).
import { getDistance, getNextDirection, nextDir, nextPos, prevDir } from '@mir2/shared/game/direction';
import { canRunTo, canWalkTo, type Occupied, type WalkGrid } from '@mir2/shared/game/movement';

export type MoveMode = 'walk' | 'run';

export interface PlannedMove {
  action: 'walk' | 'run' | 'turn';
  x: number;
  y: number;
  dir: number;
}

export interface PlanInput {
  x: number;
  y: number;
  dir: number;
  targetX: number;
  targetY: number;
  mode: MoveMode;
  /** g_boCanStartRun (SM_SERVERCONFIG; False by default, MShare.pas:423). */
  canStartRun: boolean;
  /** g_nRunReadyCount: run-up steps taken since the mouse went down. */
  runReadyCount: number;
}

export interface PlanResult {
  move: PlannedMove | null;
  runReadyCount: number;
}

export function planMove(i: PlanInput, grid: WalkGrid, occupied: Occupied): PlanResult {
  if (i.targetX === i.x && i.targetY === i.y) return { move: null, runReadyCount: i.runReadyCount };
  const ndir = getNextDirection(i.x, i.y, i.targetX, i.targetY);
  let ready = i.runReadyCount;
  if (i.mode === 'run') {
    if (i.canStartRun || ready >= 1) {
      // ClMain.pas:1945-1972: run needs distance >= 2 and both cells free, else it walks.
      if (getDistance(i.x, i.y, i.targetX, i.targetY) >= 2 && canRunTo(grid, occupied, i.x, i.y, ndir)) {
        const land = nextPos(i.x, i.y, ndir, 2);
        return { move: { action: 'run', x: land.x, y: land.y, dir: ndir }, runReadyCount: ready };
      }
    } else {
      ready += 1; // ClMain.pas:1984-1987: run-up, the first step is a walk
    }
  }
  return { move: planWalk(i, ndir, grid, occupied), runReadyCount: ready };
}

/** ClMain.pas:1870-1925 (caWalk). */
function planWalk(i: PlanInput, ndir: number, grid: WalkGrid, occupied: Occupied): PlannedMove | null {
  const n = nextPos(i.x, i.y, ndir);
  if (canWalkTo(grid, occupied, n.x, n.y)) return { action: 'walk', x: n.x, y: n.y, dir: ndir };
  // Blocked by the map, not by a person: try PrivDir, then NextDir (map test only, Map.CanMove).
  if (!occupied(n.x, n.y)) {
    for (const adir of [prevDir(ndir), nextDir(ndir)]) {
      const s = nextPos(i.x, i.y, adir);
      if (grid.isWalkable(s.x, s.y)) return { action: 'walk', x: s.x, y: s.y, dir: adir };
    }
  }
  // Cannot move: face the target (CM_TURN) if needed.
  return ndir !== i.dir ? { action: 'turn', x: i.x, y: i.y, dir: ndir } : null;
}
