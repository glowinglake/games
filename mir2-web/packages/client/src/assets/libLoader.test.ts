import { Texture } from 'pixi.js';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { encodeAtlasIndex } from '@mir2/shared/assets/atlasFormat';

vi.mock('pixi.js', async (orig) => {
  const pixi = await orig<typeof import('pixi.js')>();
  return { ...pixi, Assets: { load: vi.fn(async () => Texture.WHITE) } };
});

const { LibraryLoader } = await import('./libLoader');

const manifest = { name: 'magic_mid', frameCount: 2, chunkSize: 1000, blend: 'add', chunks: [{ idx: 'c0.idx', pages: ['c0_p0.png'] }] };
const idx = encodeAtlasIndex({
  pageCount: 1,
  entries: [
    { page: 0, x: 0, y: 0, w: 1, h: 1, offX: 3, offY: 4 },
    { page: 0xffff, x: 0, y: 0, w: 0, h: 0, offX: 0, offY: 0 },
  ],
});

afterEach(() => vi.unstubAllGlobals());

describe('LibraryLoader.frameNow', () => {
  it('answers with a Promise until the chunk is loaded, then at once', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) =>
        url.endsWith('manifest.json')
          ? new Response(JSON.stringify(manifest))
          : new Response(idx.buffer.slice(idx.byteOffset, idx.byteOffset + idx.byteLength) as ArrayBuffer),
      ),
    );
    const loader = new LibraryLoader('/libs');
    const first = loader.frameNow('magic_mid', 0);
    expect(first).toBeInstanceOf(Promise);
    expect((await first)?.offX).toBe(3);
    const now = loader.frameNow('magic_mid', 0);
    expect(now).not.toBeInstanceOf(Promise);
    expect((now as { offY: number }).offY).toBe(4);
    expect(loader.frameNow('magic_mid', 1)).toBeNull();
    expect(loader.frameNow('magic_mid', 5)).toBeNull();
  });
});
