// Shelf packer for atlas pages. Tallest rects first; each shelf fills left to right.
// A rect that does not fit in pageSize (with padding) gets its own page of exact size.
// Page size in the result is the used extent, not pageSize.

export interface PackRect { id: number; w: number; h: number }
export interface Placement { id: number; page: number; x: number; y: number }
export interface PageSize { width: number; height: number }
export interface PackResult { pages: PageSize[]; placements: Placement[] }

export function pack(rects: readonly PackRect[], pageSize = 2048, padding = 1): PackResult {
  const pages: PageSize[] = [];
  const placements: Placement[] = [];
  const sorted = [...rects].sort((a, b) => b.h - a.h || b.w - a.w || a.id - b.id);
  let page = -1;
  let shelfY = 0;
  let shelfH = 0;
  let cursorX = 0;

  for (const r of sorted) {
    if (r.w + padding > pageSize || r.h + padding > pageSize) {
      pages.push({ width: r.w, height: r.h });
      placements.push({ id: r.id, page: pages.length - 1, x: 0, y: 0 });
      continue;
    }
    if (page >= 0 && cursorX + r.w + padding > pageSize) {
      shelfY += shelfH;
      cursorX = 0;
      shelfH = 0;
    }
    if (page < 0 || shelfY + r.h + padding > pageSize) {
      page = pages.length;
      pages.push({ width: 0, height: 0 });
      shelfY = 0;
      shelfH = 0;
      cursorX = 0;
    }
    placements.push({ id: r.id, page, x: cursorX, y: shelfY });
    const p = pages[page];
    p.width = Math.max(p.width, cursorX + r.w);
    p.height = Math.max(p.height, shelfY + r.h);
    cursorX += r.w + padding;
    shelfH = Math.max(shelfH, r.h + padding);
  }

  placements.sort((a, b) => a.id - b.id);
  return { pages, placements };
}
