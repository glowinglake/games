// Checks one converted library directory: decode errors, counts, index and page files.
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { decodeAtlasIndex, EMPTY_PAGE, type LibraryManifest } from '@mir2/shared/assets/atlasFormat';
import type { ConvertReport } from './atlasWriter';

export interface LibraryCheck {
  name: string;
  frameCount: number;
  problems: string[];
  warnings: string[];
}

export function checkLibraryDir(dir: string): LibraryCheck {
  const problems: string[] = [];
  const warnings: string[] = [];
  const manifest = JSON.parse(readFileSync(path.join(dir, 'manifest.json'), 'utf8')) as LibraryManifest;
  const report = JSON.parse(readFileSync(path.join(dir, 'report.json'), 'utf8')) as ConvertReport;

  if (report.errors.length > 0) {
    const first = report.errors[0];
    problems.push(`${report.errors.length} decode errors, first: #${first.index} ${first.message}`);
  }
  if (manifest.frameCount !== report.frameCount) {
    problems.push(`manifest frameCount ${manifest.frameCount} != wzx count ${report.frameCount}`);
  }
  if (report.headerCount !== report.frameCount) {
    warnings.push(`wzx header count ${report.headerCount} != count from file length ${report.frameCount}`);
  }
  if (report.frameCount > 0 && report.decoded === 0) problems.push('no frame decoded');

  const expectedChunks = Math.ceil(manifest.frameCount / manifest.chunkSize);
  if (manifest.chunks.length !== expectedChunks) {
    problems.push(`${manifest.chunks.length} chunks, expected ${expectedChunks}`);
  }

  let entryCount = 0;
  manifest.chunks.forEach((chunk, c) => {
    const idxPath = path.join(dir, chunk.idx);
    if (!existsSync(idxPath)) {
      problems.push(`missing ${chunk.idx}`);
      return;
    }
    const index = decodeAtlasIndex(readFileSync(idxPath));
    entryCount += index.entries.length;
    if (index.pageCount !== chunk.pages.length) {
      problems.push(`chunk ${c}: index has ${index.pageCount} pages, manifest lists ${chunk.pages.length}`);
    }
    for (const page of chunk.pages) {
      if (!existsSync(path.join(dir, page))) problems.push(`missing ${page}`);
    }
    index.entries.forEach((e, i) => {
      if (e.page !== EMPTY_PAGE && e.page >= index.pageCount) problems.push(`chunk ${c} entry ${i}: page ${e.page} out of range`);
    });
  });
  if (entryCount !== manifest.frameCount) problems.push(`index entries ${entryCount} != frameCount ${manifest.frameCount}`);

  return { name: manifest.name, frameCount: manifest.frameCount, problems, warnings };
}
