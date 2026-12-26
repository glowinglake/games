// Not Delphi: one A* worker for the bots (pathPool.ts). It keeps the shared grid of each map it was sent and runs
// PathSearch (the same search as the main thread) for each job. A path goes back as a flat Int32Array [x0, y0, x1, ...].
import { parentPort } from 'node:worker_threads';
import { PathSearch } from './path';
import { GridWalkable } from './pathGrid';

export interface GridMsg {
  type: 'grid';
  gridId: number;
  sab: SharedArrayBuffer;
  width: number;
  height: number;
}
export interface JobMsg {
  type: 'job';
  id: number;
  gridId: number;
  sx: number;
  sy: number;
  tx: number;
  ty: number;
  near: number;
  allowed: number;
  maxNodes: number;
}
export interface DoneMsg {
  id: number;
  /** null = no path within maxNodes. */
  path: Int32Array | null;
  nodes: number;
}

const grids = new Map<number, { sab: SharedArrayBuffer; width: number; height: number }>();

parentPort?.on('message', (m: GridMsg | JobMsg | { type: 'drop'; gridId: number }) => {
  if (m.type === 'grid') {
    grids.set(m.gridId, { sab: m.sab, width: m.width, height: m.height });
    return;
  }
  if (m.type === 'drop') {
    grids.delete(m.gridId);
    return;
  }
  const g = grids.get(m.gridId);
  let path: Int32Array | null = null;
  let nodes = 0;
  if (g) {
    const search = new PathSearch(new GridWalkable(g.sab, g.width, g.height, m.allowed), m.sx, m.sy, m.tx, m.ty, m.near, m.maxNodes);
    const found = search.run() as ReturnType<PathSearch['run']>;
    nodes = search.nodes;
    if (Array.isArray(found)) {
      path = new Int32Array(found.length * 2);
      found.forEach((c, i) => {
        path![i * 2] = c.x;
        path![i * 2 + 1] = c.y;
      });
    }
  }
  const done: DoneMsg = { id: m.id, path, nodes };
  parentPort!.postMessage(done, path ? [path.buffer] : []);
});
