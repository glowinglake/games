import { describe, expect, it } from 'vitest';
import { FLOAT_LIFETIME_MS, FLOAT_RISE_PX, FloatingTextLayer } from './floatingText';

describe('FloatingTextLayer', () => {
  it('spawns floating damage/heal text, rises smoothly, fades out, and cleans up', () => {
    const layer = new FloatingTextLayer();
    layer.spawn(128, 100, 200, 'hit', 1000);
    expect(layer.count).toBe(1);
    const child = layer.container.children[0];
    const startY = child.y;

    layer.update(1000 + FLOAT_LIFETIME_MS / 2);
    expect(child.y).toBeLessThan(startY);
    expect(child.y).toBeGreaterThan(startY - FLOAT_RISE_PX);
    expect(child.alpha).toBe(1);

    layer.update(1000 + FLOAT_LIFETIME_MS * 0.8);
    expect(child.alpha).toBeLessThan(1);

    layer.update(1000 + FLOAT_LIFETIME_MS);
    expect(layer.count).toBe(0);
    expect(layer.container.children.length).toBe(0);
  });

  it('ignores non-positive amounts and clears cleanly', () => {
    const layer = new FloatingTextLayer();
    layer.spawn(0, 10, 20, 'hit', 0);
    layer.spawn(-5, 10, 20, 'heal', 0);
    expect(layer.count).toBe(0);
    layer.spawn(25, 10, 20, 'heal', 0);
    expect(layer.count).toBe(1);
    layer.clear();
    expect(layer.count).toBe(0);
  });
});
