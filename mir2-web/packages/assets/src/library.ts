// Opens a Shanda library (<name>.wzl + <name>.wzx). Shanda file names mix case
// (Tiles.wzl, Objects.wzx with objects.wzl), so names are matched without case.
import { readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { decodeWzlFrame, type DecodedFrame } from './wzl';
import { decodeWilFrame, readWix } from './wil';
import { readWzx } from './wzx';

export type FrameResult =
  | { kind: 'frame'; frame: DecodedFrame }
  | { kind: 'empty' }
  | { kind: 'error'; message: string };

export interface Library {
  /** Lower-case library name, used as the output directory name. */
  name: string;
  frameCount: number;
  headerCount: number;
  frame(index: number): FrameResult;
}

export function findLibraryFile(dir: string, name: string, ext: '.wzl' | '.wzx' | '.wil' | '.wix'): string {
  const wanted = (name + ext).toLowerCase();
  const hit = readdirSync(dir).find((entry) => entry.toLowerCase() === wanted);
  if (!hit) throw new Error(`library file ${name}${ext} not found in ${dir}`);
  return path.join(dir, hit);
}

export function openLibrary(dir: string, name: string): Library {
  const wzl = readFileSync(findLibraryFile(dir, name, '.wzl'));
  const { offsets, headerCount } = readWzx(readFileSync(findLibraryFile(dir, name, '.wzx')));
  return {
    name: name.toLowerCase(),
    frameCount: offsets.length,
    headerCount,
    frame(index: number): FrameResult {
      // offsets[index] would be undefined here and decode the bytes at offset 0.
      if (!Number.isInteger(index) || index < 0 || index >= offsets.length) {
        return { kind: 'error', message: `frame index ${index} outside 0..${offsets.length - 1}` };
      }
      try {
        const frame = decodeWzlFrame(wzl, offsets[index]);
        return frame ? { kind: 'frame', frame } : { kind: 'empty' };
      } catch (err) {
        return { kind: 'error', message: (err as Error).message };
      }
    },
  };
}

/** M10: a Korean (Wemade) .wil + .wix library (wil.ts). */
export function openWilLibrary(dir: string, name: string): Library {
  const wil = readFileSync(findLibraryFile(dir, name, '.wil'));
  const { offsets, headerCount } = readWix(readFileSync(findLibraryFile(dir, name, '.wix')));
  return {
    name: name.toLowerCase(),
    frameCount: offsets.length,
    headerCount,
    frame(index: number): FrameResult {
      if (!Number.isInteger(index) || index < 0 || index >= offsets.length) {
        return { kind: 'error', message: `frame index ${index} outside 0..${offsets.length - 1}` };
      }
      try {
        const frame = decodeWilFrame(wil, offsets[index]);
        return frame ? { kind: 'frame', frame } : { kind: 'empty' };
      } catch (err) {
        return { kind: 'error', message: (err as Error).message };
      }
    },
  };
}

/**
 * M10: the primary library's frame, else the fallback's (same frame layout; korea.ts lists the libraries). A primary
 * decode error also falls back. frameCount is the larger of the two.
 */
export function mergedLibrary(primary: Library, fallback: Library): Library {
  return {
    name: primary.name,
    frameCount: Math.max(primary.frameCount, fallback.frameCount),
    headerCount: primary.headerCount,
    frame(index: number): FrameResult {
      const p = index < primary.frameCount ? primary.frame(index) : null;
      if (p?.kind === 'frame') return p;
      const f = index < fallback.frameCount ? fallback.frame(index) : null;
      if (f?.kind === 'frame') return f;
      return p ?? f ?? { kind: 'empty' };
    },
  };
}
