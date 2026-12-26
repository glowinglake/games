import { describe, expect, it } from 'vitest';
import { AlphaMask } from './alphaMask';
import { Control, UiManager } from './widgets';

describe('pixel hit test (OnInRealArea / DBottomInRealArea)', () => {
  // 4 x 2 image: the top row is see-through, the bottom row visible.
  const mask = new AlphaMask(4, 2, new Uint8Array([0, 0, 0, 0, 255, 255, 255, 255]));

  it('is opaque only on visible pixels inside the image', () => {
    expect([mask.opaque(1, 0), mask.opaque(1, 1), mask.opaque(1.7, 1.2), mask.opaque(4, 1), mask.opaque(-1, 1)]).toEqual([
      false, true, true, false, false,
    ]);
  });

  it('lets the mouse through a control where its image has no pixel', () => {
    const ui = new UiManager();
    const board = new Control('board', 10, 20, 4, 2);
    ui.add(board);
    expect(ui.covers(11, 20)).toBe(true); // no realArea: the whole rectangle
    board.realArea = (x, y) => mask.opaque(x, y);
    expect([ui.covers(11, 20), ui.covers(11, 21)]).toEqual([false, true]);
  });
});
