// Select-scene figure of one slot (IntroScn.pas:1485-1616, M7 facts 2.4). All frames are in `chrsel`.
// Pure state machine: callers pass `now` in ms and draw the returned frame at the returned position.

export type FigurePhase = 'frozen' | 'unfreeze' | 'stand' | 'freeze';
export interface FigureDraw {
  frame: number;
  x: number;
  y: number;
  /** DarkLevel (30 -> 0, -1 per 25 ms) while the create dialog fade runs, else 0. Delphi draws the stand frame with
   *  MakeDark(30 - dark) when dark > 0 (IntroScn.pas:1587-1592); the exact maths is INFERRED to be a brightness ramp. */
  dark: number;
  /** Additive light effect (chrsel 4+), only while unfreezing. Facts section 6: the art may be missing. */
  effect: { frame: number; x: number; y: number } | null;
}

export const STAND_FRAMES = 16;  // SELECTEDFRAME
export const MELT_FRAMES = 13;   // FREEZEFRAME, unfreeze and freeze
export const STAND_MS = 300;
export const MELT_MS = 50;
export const EFFECT_MS = 50;
export const DARK_STEP_MS = 25;
export const DARK_START = 30;

/** Per job (0 warrior, 1 wizard, 2 taoist) and sex (0 male, 1 female): (bx,by) frozen/unfreeze/freeze, (fx,fy) standing. Slot 0. */
export const FIGURE_POS: readonly (readonly { bx: number; by: number; fx: number; fy: number }[])[] = [
  [{ bx: 71, by: 52, fx: 71, fy: 52 }, { bx: 65, by: 55, fx: 65, fy: 55 }],
  [{ bx: 77, by: 46, fx: 77, fy: 46 }, { bx: 171, by: 97, fx: 141, fy: 83 }],
  [{ bx: 85, by: 63, fx: 85, fy: 63 }, { bx: 164, by: 103, fx: 141, fy: 83 }],
];
/** Slot 1 is drawn this far right and down of slot 0 (IntroScn.pas:1528-1535). */
export const SLOT1_OFFSET = { x: 340, y: 2 } as const;
/** Light effect position per slot (IntroScn.pas:1485-1486, 1529-1530). */
export const EFFECT_POS = [{ x: 90, y: 58 }, { x: 430, y: 60 }] as const;

export class SelectFigure {
  phase: FigurePhase;
  private since: number;
  private darkSince = 0;
  private dark = 0;
  /** Deselect arrived during unfreeze: Delphi finishes the unfreeze first, then freezes (IntroScn.pas:1536-1567). */
  private freezeAfter = false;

  constructor(readonly slot: 0 | 1, public job: number, public sex: number, phase: FigurePhase = 'frozen', now = 0) {
    this.phase = phase;
    this.since = now;
  }

  /** Slot clicked: frozen or freezing figures start to unfreeze. Standing or unfreezing ones are unchanged. */
  select(now: number): void {
    if (this.phase === 'frozen' || this.phase === 'freeze') {
      this.phase = 'unfreeze';
      this.since = now;
      this.freezeAfter = false;
      this.dark = 0;
    } else if (this.phase === 'unfreeze' && this.freezeAfter) {
      // Delphi restarts the unfreeze (aniIndex 0, effIndex 0, new start time), IntroScn.pas:1230-1245.
      this.freezeAfter = false;
      this.since = now;
    }
  }

  /** The other slot was selected: a standing figure freezes; an unfreezing one freezes right after it finished. */
  deselect(now: number): void {
    if (this.phase === 'stand') {
      this.phase = 'freeze';
      this.since = now;
    } else if (this.phase === 'unfreeze') {
      this.freezeAfter = true;
    }
  }

  /** Create dialog job/sex change (SelectChr, IntroScn.pas:1391-1399): DarkLevel back to 30. The stand loop keeps its
   *  frame (aniIndex is not reset). Only acts while standing. */
  restartFade(now: number): void {
    if (this.phase !== 'stand') return;
    this.dark = DARK_START;
    this.darkSince = now;
  }

  /** Advances phase changes (unfreeze -> stand, freeze -> frozen) and returns what to draw. */
  draw(now: number): FigureDraw {
    // Invalid job/sex are clamped (job 0..2, sex 0..1) for both position and frames.
    const job = Math.min(2, Math.max(0, Math.trunc(this.job) || 0));
    const sex = Math.min(1, Math.max(0, Math.trunc(this.sex) || 0));
    const p = FIGURE_POS[job][sex];
    const ox = this.slot === 1 ? SLOT1_OFFSET.x : 0;
    const oy = this.slot === 1 ? SLOT1_OFFSET.y : 0;
    const melt = 60 + job * 40 + sex * 120;
    const stand = 40 + job * 40 + sex * 120;

    if (this.phase === 'unfreeze') {
      const steps = Math.max(0, Math.floor((now - this.since) / MELT_MS));
      if (steps < MELT_FRAMES) {
        const e = EFFECT_POS[this.slot];
        const effStep = Math.max(0, Math.floor((now - this.since) / EFFECT_MS));
        return { frame: melt + steps, x: p.bx + ox, y: p.by + oy, dark: 0, effect: { frame: 4 + effStep, x: e.x, y: e.y } };
      }
      this.since += MELT_FRAMES * MELT_MS;
      if (this.freezeAfter) {
        this.freezeAfter = false;
        this.phase = 'freeze';
      } else {
        this.phase = 'stand';
      }
    }
    if (this.phase === 'freeze') {
      const steps = Math.max(0, Math.floor((now - this.since) / MELT_MS));
      if (steps < MELT_FRAMES) {
        return { frame: melt + (MELT_FRAMES - 1 - steps), x: p.bx + ox, y: p.by + oy, dark: 0, effect: null };
      }
      this.phase = 'frozen';
    }
    if (this.phase === 'frozen') return { frame: melt, x: p.bx + ox, y: p.by + oy, dark: 0, effect: null };

    const i = Math.max(0, Math.floor((now - this.since) / STAND_MS)) % STAND_FRAMES;
    const dark = Math.max(0, this.dark - Math.max(0, Math.floor((now - this.darkSince) / DARK_STEP_MS)));
    return { frame: stand + i, x: p.fx + ox, y: p.fy + oy, dark: this.dark > 0 ? dark : 0, effect: null };
  }
}
