import { describe, expect, it } from 'vitest';
import { Button, Control, Grid, UiManager } from './widgets';

function setup() {
  const ui = new UiManager();
  const bag = ui.add(new Control('bag', 0, 0, 336, 270));
  const grid = bag.add(new Grid('grid', 20, 13, 8, 5, 36, 32));
  const close = bag.add(new Button('close', 309, 202, 16, 23));
  const state = ui.add(new Control('state', 568, 52, 232, 325));
  return { ui, bag, grid, close, state };
}

describe('Control (DWinCtl.pas TDControl)', () => {
  it('computes screen positions through the parents and hits the deepest shown control', () => {
    const { ui, bag, grid, close } = setup();
    expect(grid.screenRect()).toEqual({ x: 20, y: 13, w: 288, h: 160 });
    expect(ui.hit(25, 20)).toBe(grid);
    expect(ui.hit(310, 205)).toBe(close);
    expect(ui.hit(5, 5)).toBe(bag);
    expect(ui.hit(400, 300)).toBeNull();
    bag.visible = false;
    expect([ui.hit(25, 20), close.shown(), ui.covers(25, 20)]).toEqual([null, false, false]);
    expect(bag.find('close')).toBe(close);
  });
});

describe('UiManager (g_DWinMan, TDButton, TDGrid)', () => {
  it('a button clicks on mouse-up inside after a mouse-down on it; Downed follows the mouse while captured', () => {
    const { ui, close } = setup();
    let clicks = 0;
    close.onClick = () => clicks++;
    expect(ui.mouseDown(310, 205, 0)).toBe(true);
    expect(close.downed).toBe(true);
    ui.mouseMove(100, 100, 1);
    expect(close.downed).toBe(false);
    ui.mouseUp(100, 100, 0);
    expect(clicks).toBe(0);
    ui.mouseDown(310, 205, 0);
    ui.mouseUp(311, 206, 0);
    expect([clicks, close.downed]).toEqual([1, false]);
  });

  it('a grid selects the cell on mouse-up in the cell of the mouse-down', () => {
    const { ui, grid } = setup();
    const sel: [number, number][] = [];
    grid.onSelect = (c, r) => sel.push([c, r]);
    ui.mouseDown(20 + 36 * 2 + 5, 13 + 32 + 5, 0);
    ui.mouseUp(20 + 36 * 2 + 30, 13 + 32 + 20, 0);
    ui.mouseDown(25, 20, 0);
    ui.mouseUp(25 + 36, 20, 0);
    expect(sel).toEqual([[2, 1]]);
    expect(grid.cellAt(287, 159)).toEqual({ col: 7, row: 4 });
    expect(grid.cellRect(7, 4)).toEqual({ x: 272, y: 141, w: 36, h: 32 });
  });

  it('brings the clicked window to the front and reports cell moves and double clicks', () => {
    const { ui, bag, grid, state } = setup();
    ui.mouseDown(600, 100, 0);
    expect(ui.windows.at(-1)).toBe(state);
    ui.mouseUp(600, 100, 0);
    ui.mouseDown(5, 5, 0);
    expect(ui.windows.at(-1)).toBe(bag);
    ui.mouseUp(5, 5, 0);
    const moves: number[][] = [];
    const dbl: number[][] = [];
    grid.onCellMove = (c, r) => moves.push([c, r]);
    grid.onCellDblClick = (c, r, m) => dbl.push([c, r, m.ctrl ? 1 : 0]);
    ui.mouseMove(25 + 36 * 3, 20 + 32 * 4, 0);
    ui.dblClick(25, 20, true);
    expect([moves, dbl]).toEqual([[[3, 4]], [[0, 0, 1]]]);
  });
});

describe('floating window drag (TDWindow.MouseMove, DWinCtl.pas:822-840)', () => {
  it('drags a floating window by its own area, not by a child, and keeps it on screen', async () => {
    const { BOTTOMEDGE, Button, Control, UiManager, WINLEFT } = await import('./widgets');
    const ui = new UiManager();
    const win = ui.add(new Control('bag', 100, 100, 200, 150));
    const btn = win.add(new Button('btn', 10, 10, 20, 20));
    win.floating = true;
    // By a child: no drag.
    ui.mouseDown(115, 115, 0);
    ui.mouseMove(165, 165, 1);
    ui.mouseUp(165, 165, 0);
    expect([win.x, win.y, btn.downed]).toEqual([100, 100, false]);
    // By the window: follows the mouse.
    ui.mouseDown(150, 200, 0);
    ui.mouseMove(170, 210, 1);
    ui.mouseMove(200, 230, 1);
    ui.mouseUp(200, 230, 0);
    expect([win.x, win.y]).toEqual([150, 130]);
    // Far off screen: 60 px stay at the left; the bottom stays above 570.
    ui.mouseDown(250, 250, 0);
    ui.mouseMove(-900, 900, 1);
    ui.mouseUp(-900, 900, 0);
    expect([win.x, win.y]).toEqual([WINLEFT - 200, BOTTOMEDGE - 150]);
  });

  it('does not drag a window that is not floating', async () => {
    const { Control, UiManager } = await import('./widgets');
    const ui = new UiManager();
    const win = ui.add(new Control('merchant', 100, 100, 200, 150));
    ui.mouseDown(150, 150, 0);
    ui.mouseMove(250, 250, 1);
    expect([win.x, win.y]).toEqual([100, 100]);
  });
});
