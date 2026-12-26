import { describe, expect, it } from 'vitest';
import { readWzx, WZX_HEADER_SIZE } from './wzx';

function buildWzx(offsets: number[], headerCount = offsets.length, trailing = 0): Uint8Array {
  const bytes = new Uint8Array(WZX_HEADER_SIZE + offsets.length * 4 + trailing);
  const v = new DataView(bytes.buffer);
  v.setInt32(44, headerCount, true);
  offsets.forEach((o, i) => v.setInt32(WZX_HEADER_SIZE + i * 4, o, true));
  return bytes;
}

describe('readWzx', () => {
  it('reads int32 offsets after the 48-byte header', () => {
    expect(readWzx(buildWzx([64, 0, 1234567]))).toEqual({ offsets: [64, 0, 1234567], headerCount: 3 });
  });

  it('derives the count from the file length and ignores a partial trailing word', () => {
    expect(readWzx(buildWzx([10, 20], 99, 2))).toEqual({ offsets: [10, 20], headerCount: 99 });
  });

  it('reads an empty library (48-byte file)', () => {
    expect(readWzx(buildWzx([]))).toEqual({ offsets: [], headerCount: 0 });
  });

  it('throws when the file is shorter than the header', () => {
    expect(() => readWzx(new Uint8Array(47))).toThrow(/too short/);
  });
});
