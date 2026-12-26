// Binary framing (spec section 5). One WebSocket binary message = a batch of game messages.
// Each message: the 12-byte TDefaultMessage header (Common/Grobal2.pas:498-504), little-endian:
//   i32 Recog, u16 Ident, u16 Param, u16 Tag, u16 Series
// then u16 bodyLength and the body bytes. Strings in bodies: u16 byte length + UTF-8.

export const HEADER_SIZE = 12;
export const FRAME_OVERHEAD = HEADER_SIZE + 2;
export const MAX_BODY_LENGTH = 0xffff;

export interface GameMessage {
  recog: number;
  ident: number;
  param: number;
  tag: number;
  series: number;
  body: Uint8Array;
}

/** Malformed input from the other side. The server closes the connection on it. */
export class ProtocolError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'ProtocolError';
  }
}

const EMPTY = new Uint8Array(0);
const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8', { fatal: true });

export function makeMessage(
  ident: number,
  fields: { recog?: number; param?: number; tag?: number; series?: number } = {},
  body: Uint8Array = EMPTY,
): GameMessage {
  return { recog: fields.recog ?? 0, ident, param: fields.param ?? 0, tag: fields.tag ?? 0, series: fields.series ?? 0, body };
}

function checkInt(name: string, v: number, min: number, max: number): void {
  if (!Number.isInteger(v) || v < min || v > max) throw new RangeError(`${name} value ${v} is outside ${min}..${max}`);
}

export function encodeBatch(msgs: readonly GameMessage[]): Uint8Array {
  let size = 0;
  for (const m of msgs) {
    checkInt('body length', m.body.length, 0, MAX_BODY_LENGTH);
    size += FRAME_OVERHEAD + m.body.length;
  }
  const out = new Uint8Array(size);
  const v = new DataView(out.buffer);
  let o = 0;
  for (const m of msgs) {
    checkInt('recog', m.recog, -0x80000000, 0x7fffffff);
    checkInt('ident', m.ident, 0, 0xffff);
    checkInt('param', m.param, 0, 0xffff);
    checkInt('tag', m.tag, 0, 0xffff);
    checkInt('series', m.series, 0, 0xffff);
    v.setInt32(o, m.recog, true);
    v.setUint16(o + 4, m.ident, true);
    v.setUint16(o + 6, m.param, true);
    v.setUint16(o + 8, m.tag, true);
    v.setUint16(o + 10, m.series, true);
    v.setUint16(o + 12, m.body.length, true);
    out.set(m.body, o + FRAME_OVERHEAD);
    o += FRAME_OVERHEAD + m.body.length;
  }
  return out;
}

export function decodeBatch(bytes: Uint8Array): GameMessage[] {
  if (bytes.length === 0) throw new ProtocolError('empty batch');
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const out: GameMessage[] = [];
  let o = 0;
  while (o < bytes.length) {
    if (bytes.length - o < FRAME_OVERHEAD) throw new ProtocolError(`truncated header at byte ${o}`);
    const len = v.getUint16(o + 12, true);
    if (bytes.length - o - FRAME_OVERHEAD < len) throw new ProtocolError(`truncated body at byte ${o}`);
    out.push({
      recog: v.getInt32(o, true),
      ident: v.getUint16(o + 4, true),
      param: v.getUint16(o + 6, true),
      tag: v.getUint16(o + 8, true),
      series: v.getUint16(o + 10, true),
      body: bytes.slice(o + FRAME_OVERHEAD, o + FRAME_OVERHEAD + len),
    });
    o += FRAME_OVERHEAD + len;
  }
  return out;
}

export class BodyWriter {
  private readonly bytes: number[] = [];

  u8(v: number): this {
    checkInt('u8', v, 0, 0xff);
    this.bytes.push(v);
    return this;
  }

  u16(v: number): this {
    checkInt('u16', v, 0, 0xffff);
    this.bytes.push(v & 0xff, v >>> 8);
    return this;
  }

  u32(v: number): this {
    checkInt('u32', v, 0, 0xffffffff);
    this.bytes.push(v & 0xff, (v >>> 8) & 0xff, (v >>> 16) & 0xff, (v >>> 24) & 0xff);
    return this;
  }

  i32(v: number): this {
    checkInt('i32', v, -0x80000000, 0x7fffffff);
    return this.u32(v >>> 0);
  }

  str(s: string): this {
    const b = encoder.encode(s);
    this.u16(b.length);
    for (const x of b) this.bytes.push(x);
    return this;
  }

  finish(): Uint8Array {
    return Uint8Array.from(this.bytes);
  }
}

export class BodyReader {
  private o = 0;
  private readonly v: DataView;

  constructor(private readonly b: Uint8Array) {
    this.v = new DataView(b.buffer, b.byteOffset, b.byteLength);
  }

  private need(n: number): void {
    if (this.o + n > this.b.length) {
      throw new ProtocolError(`body too short: need ${n} bytes at offset ${this.o} of ${this.b.length}`);
    }
  }

  u8(): number {
    this.need(1);
    return this.v.getUint8(this.o++);
  }

  u16(): number {
    this.need(2);
    const x = this.v.getUint16(this.o, true);
    this.o += 2;
    return x;
  }

  u32(): number {
    this.need(4);
    const x = this.v.getUint32(this.o, true);
    this.o += 4;
    return x;
  }

  i32(): number {
    this.need(4);
    const x = this.v.getInt32(this.o, true);
    this.o += 4;
    return x;
  }

  str(): string {
    const n = this.u16();
    this.need(n);
    const s = this.b.subarray(this.o, this.o + n);
    this.o += n;
    try {
      return decoder.decode(s);
    } catch {
      throw new ProtocolError('string is not valid UTF-8');
    }
  }

  /** Throws if bytes are left over. */
  end(): void {
    if (this.o !== this.b.length) throw new ProtocolError(`${this.b.length - this.o} unexpected bytes at the end of the body`);
  }
}
