// Not Delphi: AI bots stand still now and then, like people at a keyboard. A short pause (looks around, reads chat)
// can come anywhere; a long AFK break (food, phone) comes mostly in a safe zone (town), and after shopping. A hit
// ends any idle at once. 练级狂 bots idle the least.
import type { Focus } from './personality';

export type IdleKind = 'pause' | 'afk';

export interface IdlePlan {
  kind: IdleKind;
  ms: number;
}

/** A bot thinks about a break once in this many ms (min, random extra). */
export const IDLE_CHECK_MS = 60_000;
export const IDLE_CHECK_EXTRA_MS = 120_000;
/** A pause lasts PAUSE_MS + up to PAUSE_EXTRA_MS. */
const PAUSE_MS = 3_000;
const PAUSE_EXTRA_MS = 12_000;
/** An AFK break in a safe zone lasts AFK_MS + up to AFK_EXTRA_MS. */
const AFK_MS = 60_000;
const AFK_EXTRA_MS = 300_000;
/** An AFK break outside a safe zone is short (the bot is hit soon anyway). */
const FIELD_AFK_MS = 15_000;
const FIELD_AFK_EXTRA_MS = 45_000;

/** Chances in percent per check, by focus: [pause, AFK in a safe zone, AFK outside]. */
const CHANCE: Record<Focus, readonly [number, number, number]> = {
  level: [20, 12, 2],
  money: [35, 25, 4],
  gear: [35, 25, 4],
};
/** After shopping a bot stays in town for a while this often (percent): it chats, it looks at others. */
const AFTER_SHOP_AFK: Record<Focus, number> = { level: 20, money: 40, gear: 45 };

/**
 * The break a bot takes at a check, or null. `safe` = it stands in a safe zone; `afterShop` = it just finished its
 * shopping in town. `pick(n)` = 0..n-1.
 */
export function nextIdle(focus: Focus, safe: boolean, afterShop: boolean, pick: (n: number) => number): IdlePlan | null {
  const [pause, afkSafe, afkField] = CHANCE[focus];
  const roll = pick(100);
  if (afterShop && safe) return roll < AFTER_SHOP_AFK[focus] ? { kind: 'afk', ms: AFK_MS + pick(AFK_EXTRA_MS) } : null;
  const afk = safe ? afkSafe : afkField;
  if (roll < afk) {
    return { kind: 'afk', ms: safe ? AFK_MS + pick(AFK_EXTRA_MS) : FIELD_AFK_MS + pick(FIELD_AFK_EXTRA_MS) };
  }
  if (roll < afk + pause) return { kind: 'pause', ms: PAUSE_MS + pick(PAUSE_EXTRA_MS) };
  return null;
}
