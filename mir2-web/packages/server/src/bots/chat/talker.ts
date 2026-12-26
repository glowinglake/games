// Not Delphi: one bot's voice (user request 2026-12-02). It writes a line of a kind (lines.ts) in the bot's style
// (style.ts) and never says a line it said in its last OWN_MEMORY lines, or a line said on the same map in the last
// MAP_MEMORY_MS (shared RecentLines): it tries again with other choices, else says nothing.
import { compose, type Rand, type Vars } from './engine';
import { LINES, PHRASES, type ChatKind } from './lines';
import { applyStyle, styleOf, type ChatStyle } from './style';

export const OWN_MEMORY = 20;
/** Lines kept per place: enough for 10 minutes of the busiest map (probe 2026-12-02: 600 left 49 repeats in 5 min). */
export const MAP_MEMORY = 2000;
export const MAP_MEMORY_MS = 10 * 60_000;
const TRIES = 6;

/** The lines said lately per place (a map, or a guild channel): at most MAP_MEMORY each, for MAP_MEMORY_MS. */
export class RecentLines {
  private readonly byPlace = new Map<string, Map<string, number>>();

  seen(place: string, line: string, now: number): boolean {
    const at = this.byPlace.get(place)?.get(line);
    return at !== undefined && now - at < MAP_MEMORY_MS;
  }

  add(place: string, line: string, now: number): void {
    let m = this.byPlace.get(place);
    if (!m) this.byPlace.set(place, (m = new Map()));
    m.delete(line);
    m.set(line, now);
    // A Map keeps insertion order: the first keys are the oldest.
    while (m.size > MAP_MEMORY) m.delete(m.keys().next().value!);
  }
}

export class Talker {
  readonly style: ChatStyle;
  private readonly own: string[] = [];

  constructor(name: string, quiet: boolean, private readonly recent: RecentLines) {
    this.style = styleOf(name, quiet);
  }

  /** A line of `kind` for `place` (not yet said; see said()), or null when no fresh one fits. */
  line(kind: ChatKind, vars: Vars, rand: Rand, place: string, now: number): string | null {
    for (let i = 0; i < TRIES; i++) {
      const base = compose(LINES[kind], rand, vars, PHRASES);
      if (base === null) return null;
      const s = applyStyle(base, this.style, rand, () => compose(PHRASES.filler, rand, vars, PHRASES));
      if (!this.own.includes(s) && !this.recent.seen(place, s, now)) return s;
    }
    return null;
  }

  /** Records a line that was said. */
  said(line: string, place: string, now: number): void {
    this.own.push(line);
    if (this.own.length > OWN_MEMORY) this.own.shift();
    this.recent.add(place, line, now);
  }
}

/** Where a bot line goes: near (say), far on the map (shout `!`), its guild, or a whisper. */
export type ChatChannel = 'say' | 'shout' | 'guild' | 'whisper';

/** A line a bot wrote, with its kind and the facts it used (the other bots react to the kind). */
export interface ChatLine {
  text: string;
  kind: ChatKind;
  vars: Vars;
}
