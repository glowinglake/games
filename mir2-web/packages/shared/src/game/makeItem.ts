// 炼药 recipes: Envir/MakeItem.txt. Ported from M2Server/LocalDB.pas:405-445 LoadMakeItem.
// `[item]` starts a recipe; each next line is `<material> <count>` (count default 1). `;` lines are comments.

export interface MakeMaterial {
  name: string;
  count: number;
}

/** item name -> its materials, in file order. A later `[item]` with the same name replaces the earlier one. */
export function parseMakeItems(text: string): Map<string, MakeMaterial[]> {
  const out = new Map<string, MakeMaterial[]>();
  let current: MakeMaterial[] | null = null;
  for (const raw of text.split(/\r?\n/)) {
    const s = raw.trim();
    if (s === '' || s.startsWith(';')) continue;
    if (s.startsWith('[')) {
      const close = s.indexOf(']');
      current = [];
      out.set((close >= 0 ? s.slice(1, close) : s.slice(1)).trim(), current);
      continue;
    }
    if (!current) continue;
    const m = /^(\S+)\s*(.*)$/.exec(s)!;
    const n = Number.parseInt(m[2].trim(), 10);
    current.push({ name: m[1], count: Number.isFinite(n) && String(n) === m[2].trim() ? n : 1 });
  }
  return out;
}
