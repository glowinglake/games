import { describe, expect, it } from 'vitest';
import { mirCss, mirRgb, PALETTE } from './palette';

describe('Mir2 UI palette (WeMadeLibrary.cs:77, MShare.pas GetRGB)', () => {
  it('contains 256 opaque ARGB entries', () => {
    expect(PALETTE).toHaveLength(256);
    for (const c of PALETTE) expect(c >>> 24).toBe(0xff);
  });

  it('resolves key Mir2 chat colours via mirRgb and mirCss', () => {
    const expected: [number, number, string][] = [
      [0, 0x000000, '#000000'], // Hear F, Shout F (black)
      [255, 0xffffff, '#ffffff'], // Hear B, Whisper B, SysMsg B (white)
      [151, 0xf7e700, '#f7e700'], // Shout B (yellow/gold)
      [219, 0x005a00, '#005a00'], // Green SysMsg F, Guild F (dark green)
      [196, 0x424a00, '#424a00'], // Group F (olive)
      [252, 0x0000ff, '#0000ff'], // Whisper F, Blue SysMsg B (blue)
      [56, 0xdc0000, '#dc0000'], // GM Whisper B, Red SysMsg B (red)
      [180, 0x104ade, '#104ade'], // Local whisper echo F (royal blue)
    ];

    for (const [index, rgb, css] of expected) {
      expect(mirRgb(index), `mirRgb(${index})`).toBe(rgb);
      expect(mirCss(index), `mirCss(${index})`).toBe(css);
    }
  });

  it('masks out-of-range palette indices to 8 bits', () => {
    expect(mirRgb(256)).toBe(mirRgb(0));
    expect(mirRgb(-1)).toBe(mirRgb(255));
    expect(mirCss(256)).toBe('#000000');
  });
});
