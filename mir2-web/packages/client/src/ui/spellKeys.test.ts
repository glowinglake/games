import { describe, expect, it } from 'vitest';
import { isBindableKey, keyLabel, spellKeyOf } from './spellKeys';

describe('spell hotkeys (F1..F8 and free letters)', () => {
  it('maps key presses to the stored key char', () => {
    expect(['F1', 'F8', 'F9', 'q', 'Q', 'z', 's', '1', 'Enter'].map((k) => spellKeyOf(k))).toEqual([
      0x31, 0x38, null, 0x51, 0x51, null, null, null, null,
    ]);
  });

  it('labels and accepts only F slots and free letters', () => {
    expect([0x31, 0x38, 0x41, 0x47, 0x5a, 0x39, 0].map(keyLabel)).toEqual(['F1', 'F8', 'A', '', '', '', '']);
    expect([0x31, 0x41, 0x4d, 0x61, 0].map(isBindableKey)).toEqual([true, true, false, false, false]);
  });

  it('falls back to physical KeyboardEvent.code when Chinese IME reports Process', () => {
    expect(spellKeyOf('Process', 'KeyX')).toBe(0x58);
    expect(spellKeyOf('Process', 'KeyF')).toBe(0x46);
    expect(spellKeyOf('Process', 'KeyZ')).toBeNull(); // reserved letter still blocked
  });
});
