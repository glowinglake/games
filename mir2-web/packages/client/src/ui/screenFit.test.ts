import { describe, expect, it } from 'vitest';
import { fitScale, MAX_RENDER_RESOLUTION, MIN_SCALE, renderResolution } from './screenFit';

describe('fitScale: the 800x600 game fills the browser window below the link bar', () => {
  it('uses the largest scale that fits, fractions allowed', () => {
    // 1440 x 900 window, 32 px bar: min(1440/800, 868/600) = 1.4466...
    expect(fitScale(1440, 900, 32)).toBeCloseTo(868 / 600);
    expect(fitScale(1920, 1080, 32)).toBeCloseTo(1048 / 600);
    expect(fitScale(1700, 1300, 32)).toBeCloseTo(2.1133, 3);
  });

  it('is limited by the width on a tall window', () => {
    expect(fitScale(1000, 2000, 32)).toBeCloseTo(1000 / 800);
  });

  it('never goes below MIN_SCALE on a tiny window', () => {
    expect(fitScale(100, 100, 32)).toBe(MIN_SCALE);
  });
});

describe('renderResolution: native HiDPI backing resolution for 800x600 logical stage', () => {
  it('multiplies CSS scale by devicePixelRatio and clamps to 1..MAX_RENDER_RESOLUTION', () => {
    expect(renderResolution(1, 1)).toBe(1);
    expect(renderResolution(0.5, 1)).toBe(1);
    expect(renderResolution(1.5, 2)).toBeCloseTo(3);
    expect(renderResolution(2.5, 2)).toBe(MAX_RENDER_RESOLUTION);
  });
});
