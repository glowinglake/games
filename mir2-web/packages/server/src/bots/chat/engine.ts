// Not Delphi: the bot chat template engine (user request 2026-12-02: far more varied bot chat).
//
// Template syntax:
//   {a|b|c}   one of the choices (choices may nest and hold any other syntax)
//   [x]       x or nothing (half the time)
//   @name     one line of the phrase set `name` (expanded again; sets hold no $vars)
//   $name     the value of the variable `name`; a template whose variables are not all given is never used
import { SAY_MAX_BYTES } from '@mir2/shared/game/shop';

export type Rand = (n: number) => number;
export type Vars = Readonly<Record<string, string | number | undefined>>;
export type PhraseSets = Readonly<Record<string, readonly string[]>>;

/** The longest line a bot says: the say limit (GBK bytes) with room for a style ending. */
export const LINE_MAX_BYTES = SAY_MAX_BYTES - 6;

/** GBK-like byte length (ASCII 1, other 2), as truncateSayMsg counts it. */
export function sayBytes(s: string): number {
  let n = 0;
  for (const ch of s) n += ch.charCodeAt(0) <= 0x7f ? 1 : 2;
  return n;
}

const varCache = new Map<string, readonly string[]>();
/** The $variables a template uses. */
export function varsOf(t: string): readonly string[] {
  let v = varCache.get(t);
  if (!v) {
    v = [...new Set([...t.matchAll(/\$([A-Za-z]+)/g)].map((m) => m[1]))];
    varCache.set(t, v);
  }
  return v;
}

/** True when every variable of the template has a value. */
export function canUse(t: string, vars: Vars): boolean {
  for (const k of varsOf(t)) if (vars[k] === undefined || vars[k] === '') return false;
  return true;
}

/** Index of the bracket that closes the one at `open` (same kind, nesting counted), or -1. */
function closing(t: string, open: number): number {
  const o = t[open];
  const c = o === '{' ? '}' : ']';
  let depth = 0;
  for (let i = open; i < t.length; i++) {
    if (t[i] === o) depth++;
    else if (t[i] === c && --depth === 0) return i;
  }
  return -1;
}

/** The top-level parts of a choice body split at `|` (not inside nested brackets). */
function choices(body: string): string[] {
  const out: string[] = [];
  let depth = 0;
  let start = 0;
  for (let i = 0; i < body.length; i++) {
    const ch = body[i];
    if (ch === '{' || ch === '[') depth++;
    else if (ch === '}' || ch === ']') depth--;
    else if (ch === '|' && depth === 0) {
      out.push(body.slice(start, i));
      start = i + 1;
    }
  }
  out.push(body.slice(start));
  return out;
}

/** Expands a template (see the syntax above). Unknown sets and variables expand to nothing. */
export function expand(t: string, rand: Rand, vars: Vars, sets: PhraseSets, depth = 0): string {
  if (depth > 8) return '';
  let out = '';
  for (let i = 0; i < t.length; i++) {
    const ch = t[i];
    if (ch === '{' || ch === '[') {
      const end = closing(t, i);
      if (end < 0) {
        out += ch;
        continue;
      }
      const body = t.slice(i + 1, end);
      if (ch === '{') {
        const parts = choices(body);
        out += expand(parts[rand(parts.length)], rand, vars, sets, depth + 1);
      } else if (rand(2) === 0) {
        out += expand(body, rand, vars, sets, depth + 1);
      }
      i = end;
    } else if ((ch === '@' || ch === '$') && /[A-Za-z]/.test(t[i + 1] ?? '')) {
      let j = i + 1;
      while (j < t.length && /[A-Za-z]/.test(t[j])) j++;
      const name = t.slice(i + 1, j);
      if (ch === '$') {
        out += String(vars[name] ?? '');
      } else {
        const set = sets[name];
        if (set && set.length > 0) out += expand(set[rand(set.length)], rand, vars, sets, depth + 1);
      }
      i = j - 1;
    } else {
      out += ch;
    }
  }
  return out;
}

/**
 * A line of one kind: a random template whose variables are all given, expanded; null when none fits. Lines longer
 * than LINE_MAX_BYTES are expanded again (a few tries).
 */
export function compose(templates: readonly string[], rand: Rand, vars: Vars, sets: PhraseSets): string | null {
  const usable = templates.filter((t) => canUse(t, vars));
  if (usable.length === 0) return null;
  for (let i = 0; i < 4; i++) {
    const s = expand(usable[rand(usable.length)], rand, vars, sets).replace(/\s{2,}/g, ' ').trim();
    if (s !== '' && sayBytes(s) <= LINE_MAX_BYTES) return s;
  }
  return null;
}
