// Not Delphi (怪物攻城): a flow field for the siege monsters of one town. A breadth-first search from the safe point
// over the map's own walk flags gives each cell in a box around the town its walk distance to the centre. A monster
// with no target steps to a free neighbour with a lower distance, so it finds the town gates through the diagonal
// walls (one greedy step, gotoTargetXY, cannot). Built once per town; the map walls do not change.
/** Direction steps 0 = up, clockwise (the client and server dir order). */
const DIR_X = [0, 1, 1, 1, 0, -1, -1, -1];
const DIR_Y = [-1, -1, 0, 1, 1, 1, 0, -1];

export const FLOW_UNKNOWN = 0xffff;

/** What the field needs of a map (Envir gives it; tests give a small grid). */
export interface FlowGrid {
  readonly width: number;
  readonly height: number;
  isGridWalkable(x: number, y: number): boolean;
}

export class SiegeFlow {
  private constructor(
    readonly cx: number,
    readonly cy: number,
    readonly radius: number,
    private readonly side: number,
    private readonly dists: Uint16Array,
  ) {}

  static build(grid: FlowGrid, cx: number, cy: number, radius: number): SiegeFlow {
    const side = radius * 2 + 1;
    const dists = new Uint16Array(side * side).fill(FLOW_UNKNOWN);
    const flow = new SiegeFlow(cx, cy, radius, side, dists);
    const start = flow.index(cx, cy);
    if (start < 0 || !grid.isGridWalkable(cx, cy)) return flow;
    const queue = new Int32Array(side * side);
    let head = 0;
    let tail = 0;
    dists[start] = 0;
    queue[tail++] = start;
    while (head < tail) {
      const i = queue[head++];
      const x = cx - radius + (i % side);
      const y = cy - radius + Math.floor(i / side);
      const d = dists[i] + 1;
      for (let dir = 0; dir < 8; dir++) {
        const nx = x + DIR_X[dir];
        const ny = y + DIR_Y[dir];
        const ni = flow.index(nx, ny);
        if (ni < 0 || dists[ni] !== FLOW_UNKNOWN) continue;
        if (nx < 0 || ny < 0 || nx >= grid.width || ny >= grid.height || !grid.isGridWalkable(nx, ny)) continue;
        dists[ni] = d;
        queue[tail++] = ni;
      }
    }
    return flow;
  }

  private index(x: number, y: number): number {
    const dx = x - this.cx + this.radius;
    const dy = y - this.cy + this.radius;
    if (dx < 0 || dy < 0 || dx >= this.side || dy >= this.side) return -1;
    return dy * this.side + dx;
  }

  /** Walk steps from (x, y) to the centre; FLOW_UNKNOWN = outside the box, blocked or cut off. */
  dist(x: number, y: number): number {
    const i = this.index(x, y);
    return i < 0 ? FLOW_UNKNOWN : this.dists[i];
  }

  /**
   * The direction of a free neighbour nearer the centre (the nearest first; `free` says a cell has no living object).
   * When every nearer cell is taken, a free cell at the same distance (so a crowd flows around); else null.
   */
  nextDir(x: number, y: number, free: (x: number, y: number) => boolean, random: (n: number) => number): number | null {
    const here = this.dist(x, y);
    if (here === FLOW_UNKNOWN) return null;
    let best = -1;
    let bestD = here;
    const start = random(8);
    let side = -1;
    for (let k = 0; k < 8; k++) {
      const dir = (start + k) & 7;
      const nx = x + DIR_X[dir];
      const ny = y + DIR_Y[dir];
      const d = this.dist(nx, ny);
      if (d === FLOW_UNKNOWN || d > here || !free(nx, ny)) continue;
      if (d < bestD) {
        bestD = d;
        best = dir;
      } else if (d === here && side < 0) {
        side = dir;
      }
    }
    if (best >= 0) return best;
    return side >= 0 ? side : null;
  }
}
