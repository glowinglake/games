// Mouse picking of actors and ground items (MirClient/PlayScn.pas).

export interface Rect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface PickCandidate {
  id: number;
  /** Logical cell row (m_nCurrY). */
  y: number;
  dead: boolean;
  /** Body frame rectangle in world pixels; null = not drawn yet. */
  rect: Rect | null;
  /** TActor.CheckSelect at a pixel of the body frame (frame-local); absent or null result = pixels unknown. */
  select?: (dx: number, dy: number) => boolean;
}

/**
 * GetAttackFocusCharacter (PlayScn.pas:1785-1820): first GetCharacter, the pixel test (CheckSelect on the body frame:
 * the pixel and its 4 neighbours opaque), then the box test (the body rectangle shrunk to at most 40 x 70 around its
 * centre). Both scan the rows from the mouse row + 8 up to the mouse row - 1, and in each row the actors from the last
 * added, so the nearer (lower) actor wins.
 */
export function pickActor(cands: readonly PickCandidate[], wx: number, wy: number, mouseCellY: number, liveOnly: boolean): number | null {
  return scan(cands, mouseCellY, liveOnly, (c, r) => c.select?.(wx - r.x, wy - r.y) === true)
    ?? scan(cands, mouseCellY, liveOnly, (_c, r) => {
      const cx = r.w > 40 ? Math.floor((r.w - 40) / 2) : 0;
      const cy = r.h > 70 ? Math.floor((r.h - 70) / 2) : 0;
      const dx = wx - r.x;
      const dy = wy - r.y;
      return dx >= cx && dx <= r.w - cx && dy >= cy && dy <= r.h - cy;
    });
}

function scan(
  cands: readonly PickCandidate[], mouseCellY: number, liveOnly: boolean, hit: (c: PickCandidate, r: Rect) => boolean,
): number | null {
  for (let k = mouseCellY + 8; k >= mouseCellY - 1; k--) {
    for (let i = cands.length - 1; i >= 0; i--) {
      const c = cands[i];
      if ((liveOnly && c.dead) || c.y !== k || !c.rect) continue;
      if (hit(c, c.rect)) return c.id;
    }
  }
  return null;
}
