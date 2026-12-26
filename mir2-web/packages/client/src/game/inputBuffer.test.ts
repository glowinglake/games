import { describe, expect, it } from 'vitest';
import { SPELL_BUFFER_MS, SpellInputBuffer } from './inputBuffer';

describe('SpellInputBuffer', () => {
  it('holds the latest skill id for the buffer window and expires afterward', () => {
    const buf = new SpellInputBuffer(180);
    expect(buf.peek(0)).toBeNull();
    buf.push(13, 100);
    expect(buf.peek(100)).toBe(13);
    expect(buf.peek(280)).toBe(13);
    expect(buf.peek(281)).toBeNull();
    expect(buf.peek(200)).toBeNull(); // cleared on expiry
  });

  it('replaces an earlier buffered skill with a newer press and resets the window', () => {
    const buf = new SpellInputBuffer(SPELL_BUFFER_MS);
    buf.push(13, 100);
    buf.push(30, 200);
    expect(buf.peek(300)).toBe(30);
    expect(buf.peek(200 + SPELL_BUFFER_MS)).toBe(30);
    expect(buf.peek(200 + SPELL_BUFFER_MS + 1)).toBeNull();
  });

  it('clears explicitly', () => {
    const buf = new SpellInputBuffer();
    buf.push(2, 50);
    buf.clear();
    expect(buf.peek(60)).toBeNull();
  });
});
