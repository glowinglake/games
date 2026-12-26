// Not Delphi: the personality of an AI bot. It comes from the bot's name (a hash), so it stays the same across
// restarts without a database column.
//   focus 'level'  练级狂: hunts for exp, takes harder fights.
//   focus 'money'  财迷:   hunts for drops and gold, sells everything, keeps much gold.
//   focus 'gear'   装备党: spends its gold on gear first, keeps little.
//   brawler        好战:   attacks weaker players and bots outside safe zones.
//   talk           话痨 / 普通 / 沉默: how often it chats.
//   leader         领袖气质: founds a guild, recruits, declares guild wars and signs up for the 沙巴克 siege.
import type { MonsterDef } from '../data/gameData';
import type { GameData } from '../data/gameData';

export type Focus = 'level' | 'money' | 'gear';
export type Talk = 'chatty' | 'normal' | 'quiet';

export interface Personality {
  focus: Focus;
  brawler: boolean;
  talk: Talk;
  leader: boolean;
}

/** FNV-1a over the UTF-16 code units. */
function hash(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h;
}

/** Bots with 领袖气质 (in percent). */
export const LEADER_PERCENT = 8;

export function personalityOf(name: string): Personality {
  const h = hash(name);
  const f = h % 100;
  const focus: Focus = f < 45 ? 'level' : f < 75 ? 'money' : 'gear';
  const brawler = ((h >>> 8) % 100) < 12;
  const t = (h >>> 16) % 100;
  const talk: Talk = t < 40 ? 'chatty' : t < 92 ? 'normal' : 'quiet';
  const leader = (Math.imul(h, 0x9e3779b1) >>> 24) % 100 < LEADER_PERCENT;
  return { focus, brawler, talk, leader };
}

/** A short Chinese label (the bot panel shows it). */
export function personalityLabel(p: Personality): string {
  const focus = p.focus === 'level' ? '练级狂' : p.focus === 'money' ? '财迷' : '装备党';
  const talk = p.talk === 'chatty' ? '·话痨' : p.talk === 'quiet' ? '·沉默' : '';
  return `${p.leader ? '领袖·' : ''}${focus}${p.brawler ? '·好战' : ''}${talk}`;
}

/** Seconds between a bot's chat lines and the chance of an idle line, by talk. */
export const CHAT_GAP_MS: Record<Talk, number> = { chatty: 3_000, normal: 7_000, quiet: 25_000 };
export const IDLE_CHAT_CHANCE: Record<Talk, number> = { chatty: 1, normal: 0.8, quiet: 0.3 };

/** Gold a bot keeps after buying gear (it buys potions with it later). */
export function goldReserve(focus: Focus, level: number, gold: number): number {
  if (focus === 'gear') return Math.min(gold / 4, 100 + level * 10);
  if (focus === 'money') return Math.max(gold * 0.6, 400 + level * 60);
  return Math.min(gold / 2, 400 + level * 40);
}

/**
 * The expected sell value of one kill: the monster's drop list (MonItems: an item drops unless Random(max) > sel,
 * spawns.ts rollMonItems) at half the item price, plus its gold.
 */
export function dropValue(data: GameData, m: MonsterDef, cache: Map<string, number>): number {
  const hit = cache.get(m.name);
  if (hit !== undefined) return hit;
  let v = 0;
  for (const it of data.monItems.get(m.name) ?? []) {
    const p = it.maxPoint > 0 ? Math.min(1, (it.selPoint + 1) / it.maxPoint) : 0;
    if (it.name === '金币') v += p * it.count;
    else v += p * ((data.stdItems.get(it.name)?.price ?? 0) / 2) * Math.max(1, it.count);
  }
  cache.set(m.name, v);
  return v;
}
