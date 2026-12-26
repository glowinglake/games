// Not Delphi: guild life of AI bots. A bot with 领袖气质 (Personality.leader) founds a guild at the 国王 NPC
// (比奇皇宫 0122, the @@buildguildnow of Npc_def/国王-0122.txt) for the bot cost, recruits guild-less bots that come to it,
// declares guild wars (a 好战 chief, Delphi cost 30,000 gold) and signs up for the 沙巴克 siege. During a siege the
// members of the attacking and owning guilds go to 沙巴克 and fight for the palace (0150). The guild rules themselves
// are the Delphi ones in game/guild.ts and game/castle.ts.
import { GUILD_WAR_GOLD, isValidGuildName } from '@mir2/shared/game/social';
import type { Rng } from '@mir2/shared/util/rng';
import type { Personality } from './personality';

/** The 国王 NPC (Npcs.txt: 国王 0122 29 32): guilds, guild wars and siege sign-ups. */
export const KING_NPC = { map: '0122', x: 29, y: 32 } as const;
/** What a bot leader pays to found a guild (the user's choice; Delphi: 1,000,000 gold and a 沃玛号角). */
export const BOT_GUILD_COST = { gold: 10_000, horn: false } as const;
export const BOT_GUILD_LEVEL = 25;
/** A bot chief signs up for the siege with this level and gold (Delphi: one 祖玛头像) and at least this many members. */
export const BOT_SIEGE_LEVEL = 30;
export const BOT_SIEGE_GOLD = 50_000;
export const BOT_SIEGE_MEMBERS = 5;
/** A bot goes to a siege from this level. */
export const BOT_SIEGE_FIGHT_LEVEL = 22;
/** A bot chief takes members up to this count (Delphi allows 200). */
export const BOT_GUILD_MAX = 40;
/** A guild-less bot looks for a chief this far away on its map. */
export const JOIN_LOOK = 40;
/** Gold a 好战 chief keeps besides the war cost. */
const WAR_SPARE_GOLD = 5_000;

const GUILD_HEAD = [...'龙虎凤鹰狼豹熊蛟麟鹤风云雷电霜雪星月日天地玄青赤金银铁血战神霸王皇圣灵影剑刀'];
const GUILD_TAIL = ['盟', '会', '门', '帮', '堂', '殿', '阁', '团', '军', '宗', '社', '府'];

/** A free guild name: two characters and a tail (龙虎盟, 青云阁 ...). Null when none of `tries` names is free. */
export function makeGuildName(rng: Rng, taken: (name: string) => boolean, tries = 50): string | null {
  for (let i = 0; i < tries; i++) {
    const a = GUILD_HEAD[rng.random(GUILD_HEAD.length)];
    let b = GUILD_HEAD[rng.random(GUILD_HEAD.length)];
    if (b === a) b = GUILD_HEAD[(GUILD_HEAD.indexOf(a) + 1) % GUILD_HEAD.length];
    const name = `${a}${b}${GUILD_TAIL[rng.random(GUILD_TAIL.length)]}`;
    if (isValidGuildName(name) && !taken(name)) return name;
  }
  return null;
}

/** Does a bot join a guild when it can? Leaders found their own; 75% of the others join (from the name, like the rest). */
export function willJoin(name: string, pers: Personality): boolean {
  if (pers.leader) return false;
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (Math.imul(h, 31) + name.charCodeAt(i)) >>> 0;
  return h % 4 !== 0;
}

export type Errand =
  | { kind: 'build' }
  | { kind: 'signup' }
  | { kind: 'war'; guild: string }
  | { kind: 'join'; chief: string }
  | { kind: 'siege' };

/** What the decision needs to know about a bot and the world. */
export interface GuildFacts {
  name: string;
  pers: Personality;
  level: number;
  gold: number;
  guild: string | null;
  isChief: boolean;
  members: number;
  /** The castle owner guild ('' = none). */
  castleOwner: string;
  underWar: boolean;
  /** The guilds fighting the siege now (lower case; the owner included). */
  warGuilds: ReadonlySet<string>;
  /** The bot's guild has a sign-up waiting. */
  signedUp: boolean;
  /** The guilds the bot's guild is at war with. */
  atWarWith: number;
  /** Other guilds a war could be declared on. */
  rivals: readonly string[];
  /** A bot chief on this map within JOIN_LOOK with room (null = none). */
  chiefNear: string | null;
  pick(n: number): number;
}

/** The next guild errand of a hunting bot, or null (go on hunting). */
export function nextErrand(f: GuildFacts): Errand | null {
  const key = f.guild?.toLowerCase() ?? '';
  if (f.underWar && f.guild && f.level >= BOT_SIEGE_FIGHT_LEVEL && f.warGuilds.has(key)) return { kind: 'siege' };
  if (!f.guild && f.pers.leader && f.level >= BOT_GUILD_LEVEL && f.gold >= BOT_GUILD_COST.gold) return { kind: 'build' };
  if (f.isChief && !f.underWar && !f.signedUp && key !== f.castleOwner.toLowerCase() && f.members >= BOT_SIEGE_MEMBERS
    && f.level >= BOT_SIEGE_LEVEL && f.gold >= BOT_SIEGE_GOLD) return { kind: 'signup' };
  if (f.isChief && f.pers.brawler && f.atWarWith === 0 && f.rivals.length > 0 && f.gold >= GUILD_WAR_GOLD + WAR_SPARE_GOLD) {
    return { kind: 'war', guild: f.rivals[f.pick(f.rivals.length)] };
  }
  if (!f.guild && f.chiefNear && willJoin(f.name, f.pers)) return { kind: 'join', chief: f.chiefNear };
  return null;
}

/** The gold a bot keeps for its next guild step (it saves like for a skill book): 0 = none. */
export function guildSavings(f: Pick<GuildFacts, 'pers' | 'level' | 'guild' | 'isChief' | 'members' | 'signedUp' | 'castleOwner'>): number {
  if (!f.guild && f.pers.leader && f.level >= BOT_GUILD_LEVEL - 5) return BOT_GUILD_COST.gold;
  if (f.isChief && !f.signedUp && f.members >= BOT_SIEGE_MEMBERS && f.level >= BOT_SIEGE_LEVEL - 3
    && f.guild?.toLowerCase() !== f.castleOwner.toLowerCase()) return BOT_SIEGE_GOLD;
  return 0;
}
