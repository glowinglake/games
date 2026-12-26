// A small port of the DWinCtl control set (MirClient/DWinCtl.pas): controls with a rectangle relative to the parent,
// mouse capture on mouse-down, click on mouse-up inside the same control (TDButton.MouseUp 680-700), grid cells with
// select on mouse-up in the same cell (TDGrid.MouseDown/MouseUp 731-778), and top-level windows in z-order
// (g_DWinMan). Pure logic: the windows draw themselves with Pixi and read these rectangles.

export interface UiRect {
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Mouse event data passed to the handlers: position local to the control, the buttons and the modifier keys. */
export interface UiMouse {
  /** Local x, y (relative to the control's top-left). */
  x: number;
  y: number;
  /** 0 left, 2 right (DOM MouseEvent.button). */
  button: number;
  ctrl: boolean;
  shift: boolean;
}

/** Share.pas:34-37: a dragged window keeps 60 px on screen at the left, right and top; its bottom stays above 570. */
export const WINLEFT = 60;
export const WINTOP = 60;
export const WINRIGHT = 800 - 60;
export const BOTTOMEDGE = 600 - 30;

/** TDWindow.MouseMove (DWinCtl.pas:822-840): the new top-left of a dragged window, kept on screen. */
export function clampWindow(left: number, top: number, w: number, h: number): { x: number; y: number } {
  let al = left;
  let at = top;
  if (al + w < WINLEFT) al = WINLEFT - w;
  if (al > WINRIGHT) al = WINRIGHT;
  if (at + h < WINTOP) at = WINTOP - h;
  if (at + h > BOTTOMEDGE) at = BOTTOMEDGE - h;
  return { x: al, y: at };
}

export class Control {
  readonly children: Control[] = [];
  parent: Control | null = null;
  visible = true;
  /** TDWindow.Floating: a top-level window the mouse can drag by its own area (not by a child control). */
  floating = false;
  onMouseDown?: (m: UiMouse) => void;
  onMouseUp?: (m: UiMouse) => void;
  onMouseMove?: (m: UiMouse) => void;
  onClick?: (m: UiMouse) => void;
  onDblClick?: (m: UiMouse) => void;

  constructor(public name: string, public x: number, public y: number, public w: number, public h: number) {}

  add<T extends Control>(c: T): T {
    c.parent = this;
    this.children.push(c);
    return c;
  }

  /** SurfaceX/SurfaceY: the top-left in screen pixels. */
  screenX(): number {
    return this.x + (this.parent ? this.parent.screenX() : 0);
  }

  screenY(): number {
    return this.y + (this.parent ? this.parent.screenY() : 0);
  }

  screenRect(): UiRect {
    return { x: this.screenX(), y: this.screenY(), w: this.w, h: this.h };
  }

  /** Shown when this control and all parents are visible. */
  shown(): boolean {
    return this.visible && (this.parent ? this.parent.shown() : true);
  }

  /**
   * OnInRealArea (DWinCtl.pas:407): an optional pixel test in local coordinates, e.g. DBottomInRealArea
   * (FState.pas:3895-3910) lets the mouse through where the bottom bar has no pixel.
   */
  realArea?: (x: number, y: number) => boolean;

  /** InRange: the point (screen pixels) is inside the rectangle (and passes `realArea`). */
  inRange(px: number, py: number): boolean {
    const x = this.screenX();
    const y = this.screenY();
    if (px < x || px >= x + this.w || py < y || py >= y + this.h) return false;
    return this.realArea ? this.realArea(px - x, py - y) : true;
  }

  /** The deepest shown control under the point (children first, the last child on top), or null. */
  hit(px: number, py: number): Control | null {
    if (!this.visible) return null;
    for (let i = this.children.length - 1; i >= 0; i--) {
      const h = this.children[i].hit(px, py);
      if (h) return h;
    }
    return this.inRange(px, py) ? this : null;
  }

  /** Finds a descendant (or this) by name. */
  find(name: string): Control | null {
    if (this.name === name) return this;
    for (const c of this.children) {
      const f = c.find(name);
      if (f) return f;
    }
    return null;
  }
}

/** TDButton: Downed while the mouse is held on it; OnClick on mouse-up inside. */
export class Button extends Control {
  downed = false;
}

/** TDGrid: cols x rows cells of colW x rowH; OnGridSelect on mouse-up in the cell of the mouse-down. */
export class Grid extends Control {
  onSelect?: (col: number, row: number, m: UiMouse) => void;
  onCellMove?: (col: number, row: number, m: UiMouse) => void;
  onCellDblClick?: (col: number, row: number, m: UiMouse) => void;
  private downCell: { col: number; row: number } | null = null;

  constructor(name: string, x: number, y: number, readonly cols: number, readonly rows: number, readonly colW: number, readonly rowH: number) {
    super(name, x, y, cols * colW, rows * rowH);
  }

  /** TDGrid.GetColRow: the cell under a local point, or null. */
  cellAt(lx: number, ly: number): { col: number; row: number } | null {
    if (lx < 0 || ly < 0 || lx >= this.w || ly >= this.h) return null;
    return { col: Math.floor(lx / this.colW), row: Math.floor(ly / this.rowH) };
  }

  /** The screen rectangle of a cell. */
  cellRect(col: number, row: number): UiRect {
    return { x: this.screenX() + col * this.colW, y: this.screenY() + row * this.rowH, w: this.colW, h: this.rowH };
  }

  gridDown(m: UiMouse): void {
    if (m.button !== 0) return;
    this.downCell = this.cellAt(m.x, m.y);
  }

  gridUp(m: UiMouse): void {
    const c = this.cellAt(m.x, m.y);
    const d = this.downCell;
    this.downCell = null;
    if (m.button !== 0 || !c || !d || c.col !== d.col || c.row !== d.row) return;
    this.onSelect?.(c.col, c.row, m);
  }
}

/**
 * g_DWinMan: the top-level windows in z-order (the last is on top). A mouse-down on a control captures the mouse
 * (SetDCapture); the mouse-up goes to the captured control; a click fires when the mouse-up is inside it.
 */
export class UiManager {
  readonly windows: Control[] = [];
  private capture: Control | null = null;
  /** A window drag (TDWindow.SpotX/SpotY): the mouse point and the window's top-left at the mouse-down. */
  private spot: { x: number; y: number; left: number; top: number } | null = null;

  add<T extends Control>(w: T): T {
    this.windows.push(w);
    return w;
  }

  /** Puts a window on top (TDWindow.SetVisible with Floating / ChangeChildOrder). */
  toFront(w: Control): void {
    const i = this.windows.indexOf(w);
    if (i >= 0) {
      this.windows.splice(i, 1);
      this.windows.push(w);
    }
  }

  /** The top-most shown control under the point. */
  hit(px: number, py: number): Control | null {
    for (let i = this.windows.length - 1; i >= 0; i--) {
      const h = this.windows[i].hit(px, py);
      if (h) return h;
    }
    return null;
  }

  private local(c: Control, px: number, py: number, button: number, ctrl: boolean, shift: boolean): UiMouse {
    return { x: px - c.screenX(), y: py - c.screenY(), button, ctrl, shift };
  }

  /** Returns true when a control took the event (the world below does not get it). */
  mouseDown(px: number, py: number, button: number, ctrl = false, shift = false): boolean {
    const c = this.hit(px, py);
    if (!c) return false;
    let top: Control = c;
    while (top.parent) top = top.parent;
    if (top.visible) this.toFront(top);
    this.capture = c;
    this.spot = c === top && top.floating ? { x: px, y: py, left: top.x, top: top.y } : null;
    const m = this.local(c, px, py, button, ctrl, shift);
    if (c instanceof Button && button === 0) c.downed = true;
    if (c instanceof Grid) c.gridDown(m);
    c.onMouseDown?.(m);
    return true;
  }

  mouseUp(px: number, py: number, button: number, ctrl = false, shift = false): boolean {
    const c = this.capture;
    this.capture = null;
    this.spot = null;
    if (!c) return false;
    const m = this.local(c, px, py, button, ctrl, shift);
    if (c instanceof Button) c.downed = false;
    if (c instanceof Grid) c.gridUp(m);
    c.onMouseUp?.(m);
    if (c.shown() && c.inRange(px, py) && button === 0) c.onClick?.(m);
    return true;
  }

  /** Mouse move: the captured control, else the control under the mouse. A held button stays down only inside. */
  mouseMove(px: number, py: number, buttons: number, ctrl = false, shift = false): boolean {
    const c = this.capture ?? this.hit(px, py);
    if (!c) return false;
    // TDWindow.MouseMove (DWinCtl.pas:822-840): a floating window held by its own area follows the mouse.
    if (this.spot && c === this.capture && c.floating && c.parent === null) {
      // From the mouse-down point, rounded: the scaled canvas gives fractional points, windows stay on whole pixels.
      const p = clampWindow(
        Math.round(this.spot.left + px - this.spot.x), Math.round(this.spot.top + py - this.spot.y), c.w, c.h,
      );
      c.x = p.x;
      c.y = p.y;
      return true;
    }
    const m = this.local(c, px, py, buttons & 2 ? 2 : 0, ctrl, shift);
    if (c instanceof Button && this.capture === c) c.downed = c.inRange(px, py);
    if (c instanceof Grid) {
      const cell = c.cellAt(m.x, m.y);
      if (cell) c.onCellMove?.(cell.col, cell.row, m);
    }
    c.onMouseMove?.(m);
    return true;
  }

  dblClick(px: number, py: number, ctrl = false, shift = false): boolean {
    const c = this.hit(px, py);
    if (!c) return false;
    const m = this.local(c, px, py, 0, ctrl, shift);
    if (c instanceof Grid) {
      const cell = c.cellAt(m.x, m.y);
      if (cell) c.onCellDblClick?.(cell.col, cell.row, m);
    }
    c.onDblClick?.(m);
    return true;
  }

  /** True when the point is over a shown window (the map below should not react). */
  covers(px: number, py: number): boolean {
    return this.hit(px, py) !== null;
  }
}
