// Delphi intro dialogs in SWH800 (800x600), from the M7 facts (docs/research/m7-delphi-facts.md sections 1-4):
// MirClient/FState.pas (panel and button Left/Top/frame, 771-1000), IntroScn.pas (edit boxes 263-565, 1182-1194, 1366-1378,
// figure and text positions 1485-1647) and FState.pas DMessageDlg (2022-2234).
// Frames are `prguse` unless named. Button frames are the PRESSED art, drawn only while the button is down (facts 0.5);
// the normal art is part of the panel or background. The message box buttons are the exception (normal + pressed = frame + 1).
//
// Convention: `buttons` are PANEL-RELATIVE (Delphi Left/Top); add the panel position with `screenRect`.
// `edits` are SCREEN coordinates (the Delphi TEdits are placed in screen space, IntroScn.pas:544-565). The select
// scene panel sits at (0,0), so its buttons are the same in both spaces. The create-dialog name edit moves with the
// slot, so it is stored panel-relative and `createNameEditRect(slot)` returns the screen rectangle.

export interface IntroPanel { frame: number; x: number; y: number; w: number; h: number }
/** Button rectangle relative to its panel; `frame` is the pressed art. */
export interface IntroButton { name: string; frame: number; x: number; y: number; w: number; h: number }
/** Create-dialog button; job/sex buttons also have the "selected" art drawn while they are the current choice (facts 3.2). */
export interface ChoiceButton extends IntroButton { selectedFrame?: number }
/** Edit box in screen coordinates. */
export interface IntroEdit { name: string; x: number; y: number; w: number; h: number; maxLength: number; password?: boolean }
export interface Point { x: number; y: number }
export interface Rect { x: number; y: number; w: number; h: number }

/** Screen rectangle of a panel-relative rect. `panelPos` is the panel's screen position. */
export function screenRect(panelPos: Point, rect: Rect): Rect {
  return { x: panelPos.x + rect.x, y: panelPos.y + rect.y, w: rect.w, h: rect.h };
}

/** Login dialog (facts 1.1-1.3). Background is `chrsel` 22 (opaque). Panel centred: ((800-296)/2, (600-254)/2). */
export const LOGIN: { background: { lib: string; frame: number }; panel: IntroPanel; buttons: readonly IntroButton[]; edits: readonly IntroEdit[] } = {
  background: { lib: 'chrsel', frame: 22 },
  panel: { frame: 60, x: 252, y: 173, w: 296, h: 254 },
  buttons: [
    { name: 'login-new', frame: 61, x: 25, y: 207, w: 100, h: 32 },
    { name: 'login-ok', frame: 62, x: 169, y: 163, w: 76, h: 33 },
    { name: 'login-chgpw', frame: 53, x: 130, y: 207, w: 128, h: 33 },
    { name: 'login-close', frame: 64, x: 252, y: 28, w: 16, h: 23 },
  ],
  edits: [
    { name: 'login-account', x: 350, y: 258, w: 112, h: 16, maxLength: 14 },
    { name: 'login-password', x: 350, y: 290, w: 112, h: 16, maxLength: 10, password: true },
  ],
};

/** New account dialog, the part we need (facts 1.5): panel 63 and the first three edits. Further edits are not used. */
export const NEW_ACCOUNT: { panel: IntroPanel; buttons: readonly IntroButton[]; edits: readonly IntroEdit[] } = {
  panel: { frame: 63, x: 80, y: 63, w: 640, h: 473 },
  buttons: [
    { name: 'newacc-ok', frame: 62, x: 158, y: 416, w: 76, h: 33 },
    { name: 'newacc-cancel', frame: 52, x: 446, y: 419, w: 96, h: 33 },
    { name: 'newacc-close', frame: 64, x: 587, y: 33, w: 16, h: 23 },
  ],
  edits: [
    { name: 'newacc-account', x: 241, y: 180, w: 116, h: 16, maxLength: 10 },
    { name: 'newacc-password', x: 241, y: 201, w: 116, h: 16, maxLength: 10, password: true },
    { name: 'newacc-confirm', x: 242, y: 222, w: 116, h: 16, maxLength: 10, password: true },
  ],
};

/** Character select scene (facts 2.1, 2.2, 2.5). Panel = background `prguse` 65 at (0,0); buttons are screen == panel-relative. */
export const SELECT: {
  panel: IntroPanel;
  buttons: readonly IntroButton[];
  text: {
    name: readonly Point[]; level: readonly Point[]; job: readonly Point[];
    server: { centerX: number; y: number }; jobNames: readonly string[];
  };
} = {
  panel: { frame: 65, x: 0, y: 0, w: 800, h: 600 },
  buttons: [
    { name: 'chr-select-0', frame: 66, x: 133, y: 453, w: 76, h: 33 },
    { name: 'chr-select-1', frame: 67, x: 685, y: 454, w: 76, h: 33 },
    { name: 'chr-start', frame: 68, x: 385, y: 456, w: 44, h: 21 },
    { name: 'chr-new', frame: 69, x: 348, y: 486, w: 120, h: 21 },
    { name: 'chr-delete', frame: 70, x: 347, y: 506, w: 120, h: 21 },
    { name: 'chr-exit', frame: 72, x: 379, y: 547, w: 56, h: 20 },
  ],
  /** BoldTextOut top-left per slot (facts 2.5); white with a 1 px black outline, 12 px SimSun. */
  text: {
    name: [{ x: 117, y: 493 }, { x: 671, y: 495 }],
    level: [{ x: 117, y: 522 }, { x: 671, y: 524 }],
    job: [{ x: 117, y: 552 }, { x: 671, y: 554 }],
    /** Server name is centred on x = 400 (drawn when at least one slot is valid). */
    server: { centerX: 400, y: 7 },
    /** Job names, index = job (MShare.pas:138-140). */
    jobNames: ['战士', '魔法师', '道士'],
  },
};

/**
 * Not Delphi: the page switch of the select screen (4 characters, 2 per page): ◀ and ▶ text buttons and the page
 * number between them, above the start button.
 */
export const SELECT_PAGES = {
  prev: { name: 'chr-page-prev', label: '◀', x: 346, y: 424, w: 28, h: 24 },
  next: { name: 'chr-page-next', label: '▶', x: 426, y: 424, w: 28, h: 24 },
  label: { centerX: 400, y: 428 },
} as const;

/** Create character dialog (facts 3). Panel 73 sits opposite to the figure's slot (IntroScn.pas:1366-1373). */
export const CREATE = {
  panel: { frame: 73, w: 300, h: 417 },
  /** Screen position of the panel per slot: slot 0 -> (420,15), slot 1 -> (70,15). */
  panelPos: [{ x: 420, y: 15 }, { x: 70, y: 15 }],
  /** Panel-relative. job/sex buttons draw `frame` while pressed, else `selectedFrame` when current, else nothing; ok/close draw `frame` only while pressed. */
  buttons: [
    { name: 'chr-job-0', frame: 74, selectedFrame: 55, x: 48, y: 157, w: 44, h: 36 },
    { name: 'chr-job-1', frame: 75, selectedFrame: 56, x: 93, y: 157, w: 44, h: 36 },
    { name: 'chr-job-2', frame: 76, selectedFrame: 57, x: 138, y: 157, w: 44, h: 36 },
    { name: 'chr-sex-0', frame: 77, selectedFrame: 58, x: 93, y: 231, w: 44, h: 35 },
    { name: 'chr-sex-1', frame: 78, selectedFrame: 59, x: 138, y: 231, w: 44, h: 35 },
    { name: 'chr-create-ok', frame: 62, x: 101, y: 359, w: 76, h: 33 },
    { name: 'chr-create-close', frame: 64, x: 247, y: 30, w: 16, h: 23 },
  ] as readonly ChoiceButton[],
  /** Name edit, PANEL-RELATIVE (+71,+107), 137x16, max 14 (facts 3.3). Use `createNameEditRect`. */
  nameEdit: { name: 'chr-name', x: 71, y: 107, w: 137, h: 16, maxLength: 14 },
};

/** Screen rectangle of the create-dialog name edit for a slot: slot 0 (491,122), slot 1 (141,122). */
export function createNameEditRect(slot: 0 | 1): Rect {
  return screenRect(CREATE.panelPos[slot], CREATE.nameEdit);
}

/** Message box, default size (facts 4.2). Buttons are placed from the right: Cancel, No, Yes, Ok, each 110 px further left. */
export const MSGBOX = {
  panel: { frame: 360, x: 174, y: 210, w: 452, h: 179 },
  button: { w: 80, h: 34 },
  /** Normal frame per result; pressed = normal + 1. */
  frames: { ok: 361, yes: 363, cancel: 365, no: 367 },
  /** Panel-relative position of the first (rightmost) button, and the step to the next. */
  firstX: 324,
  y: 126,
  step: 110,
  /** Text origin (panel-relative) and line pitch; white with black outline. */
  text: { x: 39, y: 38, pitch: 14 },
} as const;
