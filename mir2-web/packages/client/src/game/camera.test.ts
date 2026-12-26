import { describe, expect, it } from 'vitest';
import { cellToScreen, mouseToCell, PLAYER_SCREEN_X, PLAYER_SCREEN_Y, SmoothCamera, viewWindow, worldOffset } from './camera';

const standing = { rx: 289, ry: 618, shiftX: 0, shiftY: 0 };

describe('camera (PlayScn.pas, 800x600)', () => {
  it('puts the player render cell at (366, 192)', () => {
    expect([PLAYER_SCREEN_X, PLAYER_SCREEN_Y]).toEqual([366, 192]);
    expect(cellToScreen(standing, 289, 618)).toEqual({ x: 366, y: 192 });
    expect(cellToScreen(standing, 290, 617)).toEqual({ x: 414, y: 160 });
    expect(cellToScreen({ ...standing, shiftX: 8 }, 289, 618)).toEqual({ x: 358, y: 192 });
  });

  it('worldOffset moves world pixel (x*48, y*32) onto the same screen point', () => {
    const o = worldOffset(standing);
    expect(o).toEqual({ x: 366 - 289 * 48, y: 192 - 618 * 32 });
    expect(290 * 48 + o.x).toBe(414);
    const s = { rx: 289, ry: 618, shiftX: -24, shiftY: 16 };
    const os = worldOffset(s);
    expect(290 * 48 + os.x).toBe(cellToScreen(s, 290, 618).x);
    expect(618 * 32 + os.y).toBe(cellToScreen(s, 290, 618).y);
  });

  it('mouseToCell copies CXYfromMouseXY with banker rounding (PlayScn.pas:1859-1868)', () => {
    expect(mouseToCell(standing, 390, 208)).toEqual({ x: 289, y: 618 });
    expect(mouseToCell(standing, 436, 240)).toEqual({ x: 289, y: 618 });
    expect(mouseToCell(standing, 437, 241)).toEqual({ x: 290, y: 619 });
    expect(mouseToCell(standing, 508, 224)).toEqual({ x: 291, y: 618 });
    expect(mouseToCell({ ...standing, shiftX: 8 }, 404, 224)).toEqual({ x: 289, y: 618 });
  });

  it('viewWindow covers the Delphi tile and object loops', () => {
    expect(viewWindow(289, 618)).toEqual({ x0: 277, x1: 301, y0: 608, y1: 661 });
  });

  it('SmoothCamera damps small moves, snaps on teleports and when smooth is off', () => {
    const cam = new SmoothCamera();
    expect(cam.update({ x: 100, y: 200 }, 16, true)).toEqual({ x: 100, y: 200 });
    const mid = cam.update({ x: 148, y: 200 }, 16, true);
    expect(mid.x).toBeGreaterThan(100);
    expect(mid.x).toBeLessThan(148);
    // Large jump (teleport) snaps immediately
    expect(cam.update({ x: 500, y: 200 }, 16, true)).toEqual({ x: 500, y: 200 });
    // Smooth off snaps immediately
    expect(cam.update({ x: 510, y: 200 }, 16, false)).toEqual({ x: 510, y: 200 });
  });
});
