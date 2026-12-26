// Numbers for the bottom bar (FState.pas:3725-3845 DBottomDirectPaint).
import { bankersRound } from '@mir2/shared/util/delphi';

/** rc.Top := Round(rc.Bottom / Max * (Max - Cur)): the rows of the orb image that stay hidden. */
export function orbTop(height: number, max: number, cur: number): number {
  if (max <= 0) return height;
  return Math.max(0, Math.min(height, bankersRound((height / max) * (max - cur))));
}

/** rc.Right := Round(rc.Right / (Max / Cur)) when Cur > 0, else 0: the shown width of the exp or weight bar. */
export function barWidth(width: number, max: number, cur: number): number {
  if (cur <= 0 || max <= 0) return 0;
  return Math.min(width, bankersRound(width / (max / cur)));
}

/** FState.pas:3776: warriors below level 28 have the HP-only orb (Prguse 5 + 6); the others the split orb (Prguse 4). */
export function hasHpOnlyOrb(job: number, level: number): boolean {
  return job === 0 && level < 28;
}
