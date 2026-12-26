// Loads converted libraries (manifest + per-chunk .idx and PNG pages) as Pixi textures.
// A chunk loads on the first request for any of its frames.
import { Assets, Rectangle, Texture, type TextureSource } from 'pixi.js';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';

export type AtlasScaleMode = 'nearest' | 'linear';

export interface FrameTexture {
  texture: Texture;
  width: number;
  height: number;
  offX: number;
  offY: number;
}

export class LibraryLoader {
  private readonly manifests = new Map<string, Promise<LibraryManifest>>();
  private readonly chunks = new Map<string, Promise<(FrameTexture | null)[]>>();
  /** The loaded manifests and chunks, for frameNow(). */
  private readonly readyManifests = new Map<string, LibraryManifest>();
  private readonly readyChunks = new Map<string, (FrameTexture | null)[]>();
  private readonly sources = new Set<TextureSource>();
  private scaleMode: AtlasScaleMode = 'nearest';

  constructor(private readonly baseUrl = '/assets/libs') {}

  /** Switches texture filtering ('nearest' or 'linear') for all loaded and future atlas pages. */
  setScaleMode(mode: AtlasScaleMode): void {
    if (this.scaleMode === mode) return;
    this.scaleMode = mode;
    for (const src of this.sources) {
      if (src.destroyed) {
        this.sources.delete(src);
        continue;
      }
      src.scaleMode = mode;
      src.style.update();
    }
  }

  manifest(lib: string): Promise<LibraryManifest> {
    let m = this.manifests.get(lib);
    if (!m) {
      m = fetch(`${this.baseUrl}/${lib}/manifest.json`).then((r) => {
        if (!r.ok) throw new Error(`manifest for ${lib}: HTTP ${r.status}`);
        return r.json() as Promise<LibraryManifest>;
      });
      m.then(
        (j) => this.readyManifests.set(lib, j),
        () => {},
      );
      this.manifests.set(lib, m);
    }
    return m;
  }

  /** Fire-and-forget chunk preload so monster/NPC sprites are already in GPU memory before first draw. */
  preloadFrame(lib: string, index: number): void {
    void this.frame(lib, index).catch(() => {});
  }

  /** Returns null for an empty frame or an index outside the library. */
  async frame(lib: string, index: number): Promise<FrameTexture | null> {
    const m = await this.manifest(lib);
    if (index < 0 || index >= m.frameCount) return null;
    const c = Math.floor(index / m.chunkSize);
    const frames = await this.chunk(lib, m, c);
    return frames[index - c * m.chunkSize] ?? null;
  }

  /**
   * Like frame(), but answers at once (no Promise) when the frame's chunk is already loaded, so a sprite can change
   * its texture in the same render frame (an async answer comes one render frame late).
   */
  frameNow(lib: string, index: number): FrameTexture | null | Promise<FrameTexture | null> {
    const m = this.readyManifests.get(lib);
    if (m) {
      if (index < 0 || index >= m.frameCount) return null;
      const c = Math.floor(index / m.chunkSize);
      const frames = this.readyChunks.get(`${lib}#${c}`);
      if (frames) return frames[index - c * m.chunkSize] ?? null;
    }
    return this.frame(lib, index);
  }

  private chunk(lib: string, m: LibraryManifest, c: number): Promise<(FrameTexture | null)[]> {
    const key = `${lib}#${c}`;
    let p = this.chunks.get(key);
    if (!p) {
      p = this.loadChunk(lib, m, c);
      p.then(
        (f) => this.readyChunks.set(key, f),
        () => {},
      );
      this.chunks.set(key, p);
    }
    return p;
  }

  private async loadChunk(lib: string, m: LibraryManifest, c: number): Promise<(FrameTexture | null)[]> {
    const info = m.chunks[c];
    const url = (file: string): string => `${this.baseUrl}/${lib}/${file}`;
    const [idx, pages] = await Promise.all([
      fetch(url(info.idx)).then(async (r) => {
        if (!r.ok) throw new Error(`${lib}/${info.idx}: HTTP ${r.status}`);
        return new Uint8Array(await r.arrayBuffer());
      }),
      Promise.all(info.pages.map((p) => Assets.load<Texture>(url(p)))),
    ]);
    for (const page of pages) {
      page.source.scaleMode = this.scaleMode;
      this.sources.add(page.source);
    }
    return decodeAtlasIndex(idx).entries.map((e) =>
      e.page === EMPTY_PAGE
        ? null
        : {
            texture: new Texture({ source: pages[e.page].source, frame: new Rectangle(e.x, e.y, e.w, e.h) }),
            width: e.w,
            height: e.h,
            offX: e.offX,
            offY: e.offY,
          },
    );
  }
}
