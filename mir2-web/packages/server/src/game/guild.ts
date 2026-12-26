// Guild management, ranks, notices, alliances, 3 h guild wars and `!~` chat (M2Server/Guild.pas:16-1250,
// ObjBase.pas:18012-18300, M2Share.pas:3197-3210; Decisions D1 & D2, GPL-3.0).
import {
  BUILD_GUILD_GOLD, DEFAULT_GUILD_CHIEF_TITLE, DEFAULT_GUILD_MEMBER_TITLE, GUILD_CHIEF_RANK, GUILD_MAX_MEMBERS,
  GUILD_MEMBER_RANK, GUILD_WAR_GOLD, GUILD_WAR_MS, isValidGuildName, parseAndValidateRankEdit, WOMA_HORN_NAME,
  type GuildRelKind,
} from '@mir2/shared/game/social';
import {
  encodeGuildHome, encodeGuildMemberList, type GuildRankEntry,
} from '@mir2/shared/protocol/bodies';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  SM_BUILDGUILD_FAIL, SM_BUILDGUILD_OK, SM_CHANGEGUILDNAME, SM_DELITEMS, SM_GOLDCHANGED,
  SM_GUILDADDMEMBER_FAIL, SM_GUILDADDMEMBER_OK, SM_GUILDBREAKALLY_FAIL, SM_GUILDBREAKALLY_OK,
  SM_GUILDDELMEMBER_FAIL, SM_GUILDDELMEMBER_OK, SM_GUILDMAKEALLY_FAIL, SM_GUILDMAKEALLY_OK, SM_GUILDMESSAGE,
  SM_GUILDRANKUPDATE_FAIL, SM_OPENGUILDDLG, SM_OPENGUILDDLG_FAIL, SM_SENDGUILDMEMBERLIST, SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import type { Database, GuildRow } from '../db/database';
import { poseCreature } from './attack';
import { sysMessage } from './drops';
import { weightChanged } from './equipment';
import { Player } from './player';

const COLOR_GUILD_CHAT = makeWord(219, 255);
const WAR_SYNC_INTERVAL_MS = 60_000;

export interface GuildRecord {
  name: string;
  notices: string[];
  enableAuthAlly: boolean;
  createdAt: number;
  ranks: GuildRankEntry[];
  allies: Set<string>; // lower-case guild keys
  wars: Map<string, number>; // lower-case enemy guild key -> remaining ms
}

export interface GuildHost {
  players: Iterable<Player>;
  findPlayer(name: string): Player | null;
  notifyMemberUpdate(p: Player): void;
  castleOwnerGuild?(): string;
  castleName?(): string;
  db?: Pick<Database, 'listGuilds' | 'saveGuild' | 'deleteGuild' | 'setGuildAlly' | 'setGuildWar'>;
}

export class GuildManager {
  private readonly guilds = new Map<string, GuildRecord>();
  private readonly memberIndex = new Map<string, { guildKey: string; rankNo: number }>();
  private warSyncAccumMs = 0;

  constructor(private readonly host: GuildHost) {
    this.loadFromDb();
  }

  private loadFromDb(): void {
    const rows = this.host.db?.listGuilds() ?? [];
    for (const r of rows) {
      const key = r.name.toLowerCase();
      const rankMap = new Map<number, GuildRankEntry>();
      for (const rk of r.ranks) {
        rankMap.set(rk.rankNo, { rankNo: rk.rankNo, rankName: rk.rankName, members: [] });
      }
      if (!rankMap.has(GUILD_CHIEF_RANK)) {
        rankMap.set(GUILD_CHIEF_RANK, { rankNo: GUILD_CHIEF_RANK, rankName: DEFAULT_GUILD_CHIEF_TITLE, members: [] });
      }
      for (const m of r.members) {
        let rank = rankMap.get(m.rankNo);
        if (!rank) {
          rank = { rankNo: m.rankNo, rankName: DEFAULT_GUILD_MEMBER_TITLE, members: [] };
          rankMap.set(m.rankNo, rank);
        }
        rank.members.push(m.charName);
        this.memberIndex.set(m.charName.toLowerCase(), { guildKey: key, rankNo: m.rankNo });
      }
      const ranks = [...rankMap.values()].sort((a, b) => a.rankNo - b.rankNo);
      const wars = new Map<string, number>();
      for (const w of r.wars) if (w.remainingMs > 0) wars.set(w.enemy.toLowerCase(), w.remainingMs);
      this.guilds.set(key, {
        name: r.name,
        notices: r.notices === '' ? [] : r.notices.split('\n'),
        enableAuthAlly: r.enableAuthAlly,
        createdAt: r.createdAt,
        ranks,
        allies: new Set(r.allies.map((a) => a.toLowerCase())),
        wars,
      });
    }
  }

  private persistGuild(g: GuildRecord): void {
    const row: Omit<GuildRow, 'allies' | 'wars'> = {
      name: g.name,
      notices: g.notices.join('\n'),
      enableAuthAlly: g.enableAuthAlly,
      createdAt: g.createdAt,
      ranks: g.ranks.map((r) => ({ rankNo: r.rankNo, rankName: r.rankName })),
      members: g.ranks.flatMap((r) => r.members.map((charName) => ({ charName, rankNo: r.rankNo }))),
    };
    this.host.db?.saveGuild(row);
  }

  getGuild(name: string): GuildRecord | undefined {
    return this.guilds.get(name.toLowerCase());
  }

  guildOfPlayer(who: string | Player): { guild: GuildRecord; rankNo: number; rankName: string } | undefined {
    const idx = this.memberIndex.get(typeof who === 'string' ? who.toLowerCase() : who.nameKey);
    if (!idx) return undefined;
    const g = this.guilds.get(idx.guildKey);
    if (!g) return undefined;
    const rankName = g.ranks.find((r) => r.rankNo === idx.rankNo)?.rankName ?? '';
    return { guild: g, rankNo: idx.rankNo, rankName };
  }

  /** Every guild. */
  list(): GuildRecord[] {
    return [...this.guilds.values()];
  }

  /** The name of the guild's chief (the first member of rank 1), or ''. */
  chiefName(g: GuildRecord): string {
    return g.ranks.find((r) => r.rankNo === GUILD_CHIEF_RANK)?.members[0] ?? '';
  }

  memberCount(g: GuildRecord): number {
    let n = 0;
    for (const r of g.ranks) n += r.members.length;
    return n;
  }

  isChief(p: Player): boolean {
    return this.memberIndex.get(p.nameKey)?.rankNo === GUILD_CHIEF_RANK;
  }

  /** The online, non-ghost members (by the guild's own member list: a scan of all players cost 8% CPU at 20 000 bots). */
  onlineMembers(g: GuildRecord): Player[] {
    const out: Player[] = [];
    for (const r of g.ranks) {
      for (const name of r.members) {
        const pl = this.host.findPlayer(name);
        if (pl && !pl.ghost) out.push(pl);
      }
    }
    return out;
  }

  /** ObjBase.pas:19091-19155 guild relation between two players: 0 none, 1 same, 2 war, 3 ally. */
  relation(a: Player, b: Player): GuildRelKind {
    // No guildOfPlayer() here: it allocates a record, and a siege crowd calls this thousands of times per tick.
    const ma = this.memberIndex.get(a.nameKey);
    const mb = this.memberIndex.get(b.nameKey);
    if (!ma || !mb) return 0;
    const ga = this.guilds.get(ma.guildKey);
    if (!ga || !this.guilds.has(mb.guildKey)) return 0;
    if (ma.guildKey === mb.guildKey) return 1;
    if (ga.wars.has(mb.guildKey)) return 2;
    if (ga.allies.has(mb.guildKey)) return 3;
    return 0;
  }

  showInfo(p: Player): { guildName: string | null; rankName: string | null; castleName: string | null; isCastleOwner: boolean } {
    const mem = this.guildOfPlayer(p.name);
    if (!mem) return { guildName: null, rankName: null, castleName: null, isCastleOwner: false };
    const owner = this.host.castleOwnerGuild?.() ?? '';
    const castleName = this.host.castleName?.() ?? null;
    const isCastleOwner = owner !== '' && owner.toLowerCase() === mem.guild.name.toLowerCase();
    return { guildName: mem.guild.name, rankName: mem.rankName, castleName, isCastleOwner };
  }

  sendChangeGuildName(p: Player): void {
    const mem = this.guildOfPlayer(p.name);
    const body = mem ? `${mem.guild.name}/${mem.rankName}` : '';
    p.send(makeMessage(SM_CHANGEGUILDNAME, {}, encodeString(body)));
  }

  private refreshGuildMembers(g: GuildRecord): void {
    for (const pl of this.onlineMembers(g)) {
      this.sendChangeGuildName(pl);
      this.host.notifyMemberUpdate(pl);
    }
  }

  sendGuildMsg(g: GuildRecord, text: string): void {
    const msg = makeMessage(SM_GUILDMESSAGE, { param: COLOR_GUILD_CHAT }, encodeString(text));
    for (const pl of this.onlineMembers(g)) {
      if (pl.banGuildChat) pl.send(msg);
    }
  }

  /** Handles `!~message` guild chat (ObjBase.pas:10228-10260). */
  chat(p: Player, text: string): void {
    const mem = this.guildOfPlayer(p.name);
    if (!mem) return;
    if (!p.banGuildChat) {
      sysMessage(p, '你已关闭行会聊天！[@允许行会聊天]');
      return;
    }
    this.sendGuildMsg(mem.guild, `${p.name}: ${text}`);
  }

  /** King NPC @@buildguildnow (ObjNpc.pas:11261-11350): consumes 1,000,000 gold + 沃玛号角. */
  /**
   * `cost`: what the founder pays (Delphi: BUILD_GUILD_GOLD and one 沃玛号角). Not Delphi: an AI bot leader pays the
   * bot cost (bots/guilds.ts BOT_GUILD_COST).
   */
  buildGuild(founder: Player, rawName: string, now: number, cost: { gold: number; horn: boolean } = { gold: BUILD_GUILD_GOLD, horn: true }):
    { ok: true; guild: GuildRecord } | { ok: false; code: number } {
    const guildName = rawName.trim();
    if (!isValidGuildName(guildName)) {
      founder.send(makeMessage(SM_BUILDGUILD_FAIL, { recog: -1 }));
      return { ok: false, code: -1 };
    }
    if (this.guildOfPlayer(founder.name)) {
      founder.send(makeMessage(SM_BUILDGUILD_FAIL, { recog: -2 }));
      return { ok: false, code: -2 };
    }
    if (this.guilds.has(guildName.toLowerCase())) {
      founder.send(makeMessage(SM_BUILDGUILD_FAIL, { recog: -3 }));
      return { ok: false, code: -3 };
    }
    const hornIdx = cost.horn ? founder.bag.findIndex((u) => founder.stdItem(u.index)?.name === WOMA_HORN_NAME) : -1;
    if (founder.gold < cost.gold || (cost.horn && hornIdx < 0)) {
      founder.send(makeMessage(SM_BUILDGUILD_FAIL, { recog: -4 }));
      return { ok: false, code: -4 };
    }

    founder.gold -= cost.gold;
    founder.send(makeMessage(SM_GOLDCHANGED, { recog: founder.gold }));
    if (cost.horn) {
      const [horn] = founder.bag.splice(hornIdx, 1);
      founder.send(makeMessage(SM_DELITEMS, { series: 1 }, encodeString(`${WOMA_HORN_NAME}/${horn!.makeIndex}/`)));
      weightChanged(founder);
    }

    const g: GuildRecord = {
      name: guildName,
      notices: [],
      enableAuthAlly: false,
      createdAt: now,
      ranks: [{ rankNo: GUILD_CHIEF_RANK, rankName: DEFAULT_GUILD_CHIEF_TITLE, members: [founder.name] }],
      allies: new Set(),
      wars: new Map(),
    };
    this.guilds.set(guildName.toLowerCase(), g);
    this.memberIndex.set(founder.name.toLowerCase(), { guildKey: guildName.toLowerCase(), rankNo: GUILD_CHIEF_RANK });
    this.persistGuild(g);
    founder.send(makeMessage(SM_BUILDGUILD_OK));
    this.sendChangeGuildName(founder);
    this.host.notifyMemberUpdate(founder);
    return { ok: true, guild: g };
  }

  /** CM_OPENGUILDDLG / CM_GUILDHOME -> SM_OPENGUILDDLG or SM_OPENGUILDDLG_FAIL. */
  openGuildDlg(p: Player): void {
    const mem = this.guildOfPlayer(p.name);
    if (!mem) {
      p.send(makeMessage(SM_OPENGUILDDLG_FAIL));
      return;
    }
    const g = mem.guild;
    const body = encodeGuildHome({
      guildName: g.name,
      isMaster: mem.rankNo === GUILD_CHIEF_RANK,
      notices: g.notices,
      warGuilds: [...g.wars.keys()].map((k) => this.guilds.get(k)?.name ?? k),
      allyGuilds: [...g.allies].map((k) => this.guilds.get(k)?.name ?? k),
    });
    p.send(makeMessage(SM_OPENGUILDDLG, { series: 1 }, body));
  }

  /** CM_GUILDMEMBERLIST -> SM_SENDGUILDMEMBERLIST. */
  sendMemberList(p: Player): void {
    const mem = this.guildOfPlayer(p.name);
    if (!mem) return;
    p.send(makeMessage(SM_SENDGUILDMEMBERLIST, { series: 1 }, encodeGuildMemberList(mem.guild.ranks)));
  }

  /** CM_GUILDUPDATENOTICE -> updates notices and re-sends guild home. */
  updateNotice(p: Player, rawNotices: string): void {
    const mem = this.guildOfPlayer(p.name);
    if (!mem || mem.rankNo !== GUILD_CHIEF_RANK) return;
    const lines = rawNotices.replace(/\r\n/g, '\n').replace(/\r/g, '\n').split('\n');
    while (lines.length > 0 && lines.at(-1) === '') lines.pop();
    mem.guild.notices = lines;
    this.persistGuild(mem.guild);
    this.openGuildDlg(p);
  }

  /** CM_GUILDUPDATERANKINFO -> validates and persists edited ranks & member titles. */
  updateRankInfo(p: Player, rawText: string): void {
    const mem = this.guildOfPlayer(p.name);
    if (!mem || mem.rankNo !== GUILD_CHIEF_RANK) return;
    const res = parseAndValidateRankEdit(rawText, mem.guild.ranks, (name) => {
      const pl = this.host.findPlayer(name);
      return pl !== null && !pl.ghost;
    });
    if (!res.ok) {
      if (res.code <= -2) p.send(makeMessage(SM_GUILDRANKUPDATE_FAIL, { recog: res.code }));
      return;
    }
    const key = mem.guild.name.toLowerCase();
    mem.guild.ranks = res.ranks;
    for (const r of mem.guild.ranks) {
      for (const m of r.members) this.memberIndex.set(m.toLowerCase(), { guildKey: key, rankNo: r.rankNo });
    }
    this.persistGuild(mem.guild);
    this.sendMemberList(p);
    this.refreshGuildMembers(mem.guild);
  }

  /** CM_GUILDADDMEMBER / `@加入门派` -> SM_GUILDADDMEMBER_OK or SM_GUILDADDMEMBER_FAIL (codes 1..5). */
  addMember(p: Player, targetName: string): void {
    const mem = this.guildOfPlayer(p.name);
    if (!mem || mem.rankNo !== GUILD_CHIEF_RANK) {
      p.send(makeMessage(SM_GUILDADDMEMBER_FAIL, { recog: 1 }));
      return;
    }
    const target = this.host.findPlayer(targetName.trim());
    if (!target || target.ghost || target.death) {
      p.send(makeMessage(SM_GUILDADDMEMBER_FAIL, { recog: 2 }));
      return;
    }
    const near = poseCreature(target) === p || poseCreature(p) === target ||
      (target.envir === p.envir && Math.abs(target.x - p.x) <= 2 && Math.abs(target.y - p.y) <= 2);
    if (!near) {
      p.send(makeMessage(SM_GUILDADDMEMBER_FAIL, { recog: 2 }));
      return;
    }
    if (!target.allowGuild) {
      sysMessage(target, '对方试图邀请你加入行会，但你关闭了加入开关。[@允许加入门派]');
      p.send(makeMessage(SM_GUILDADDMEMBER_FAIL, { recog: 5 }));
      return;
    }
    const existing = this.guildOfPlayer(target.name);
    if (existing?.guild === mem.guild) {
      p.send(makeMessage(SM_GUILDADDMEMBER_FAIL, { recog: 3 }));
      return;
    }
    if (existing || this.memberCount(mem.guild) >= GUILD_MAX_MEMBERS) {
      p.send(makeMessage(SM_GUILDADDMEMBER_FAIL, { recog: 4 }));
      return;
    }

    let rank = mem.guild.ranks.find((r) => r.rankNo === GUILD_MEMBER_RANK);
    if (!rank) {
      rank = { rankNo: GUILD_MEMBER_RANK, rankName: DEFAULT_GUILD_MEMBER_TITLE, members: [] };
      mem.guild.ranks.push(rank);
    }
    rank.members.push(target.name);
    this.memberIndex.set(target.name.toLowerCase(), { guildKey: mem.guild.name.toLowerCase(), rankNo: rank.rankNo });
    this.persistGuild(mem.guild);
    p.send(makeMessage(SM_GUILDADDMEMBER_OK));
    this.sendChangeGuildName(target);
    this.host.notifyMemberUpdate(target);
    sysMessage(target, `已加入行会: ${mem.guild.name} (${rank.rankName})`);
  }

  /** Removes a member or leaves guild (self-leave by non-chief or sole-member disband). */
  delMember(p: Player, rawTargetName: string): void {
    const targetName = rawTargetName.trim() || p.name;
    const mem = this.guildOfPlayer(p.name);
    if (!mem) {
      p.send(makeMessage(SM_GUILDDELMEMBER_FAIL, { recog: 1 }));
      return;
    }
    const selfLeave = targetName.toLowerCase() === p.name.toLowerCase();
    if (!selfLeave && mem.rankNo !== GUILD_CHIEF_RANK) {
      p.send(makeMessage(SM_GUILDDELMEMBER_FAIL, { recog: 1 }));
      return;
    }
    const g = mem.guild;
    const tInfo = this.guildOfPlayer(targetName);
    if (!tInfo || tInfo.guild !== g) {
      p.send(makeMessage(SM_GUILDDELMEMBER_FAIL, { recog: 2 }));
      return;
    }
    if (selfLeave && mem.rankNo === GUILD_CHIEF_RANK) {
      if (this.memberCount(g) > 1) {
        p.send(makeMessage(SM_GUILDDELMEMBER_FAIL, { recog: 3 }));
        return;
      }
      // Sole chief leaves -> disband guild cleanly
      this.removeFromRanks(g, targetName);
      this.memberIndex.delete(p.name.toLowerCase());
      this.clearGuildLinks(g);
      this.guilds.delete(g.name.toLowerCase());
      this.host.db?.deleteGuild(g.name);
      this.sendChangeGuildName(p);
      this.host.notifyMemberUpdate(p);
      p.send(makeMessage(SM_GUILDDELMEMBER_OK));
      return;
    }

    this.removeFromRanks(g, targetName);
    this.memberIndex.delete(targetName.toLowerCase());
    this.persistGuild(g);
    const kicked = this.host.findPlayer(targetName);
    if (kicked && !kicked.ghost) {
      this.sendChangeGuildName(kicked);
      this.host.notifyMemberUpdate(kicked);
      sysMessage(kicked, `你已离开行会 ${g.name}。`);
    }
    p.send(makeMessage(SM_GUILDDELMEMBER_OK));
  }

  private removeFromRanks(g: GuildRecord, charName: string): void {
    const low = charName.toLowerCase();
    for (const r of g.ranks) {
      const idx = r.members.findIndex((m) => m.toLowerCase() === low);
      if (idx >= 0) {
        r.members.splice(idx, 1);
        return;
      }
    }
  }

  private clearGuildLinks(g: GuildRecord): void {
    const key = g.name.toLowerCase();
    for (const allyKey of g.allies) this.guilds.get(allyKey)?.allies.delete(key);
    for (const enemyKey of g.wars.keys()) this.guilds.get(enemyKey)?.wars.delete(key);
  }

  /** Toggles `enableAuthAlly` for the calling guild chief (`@允许联盟`). */
  toggleAuthAlly(p: Player): void {
    const mem = this.guildOfPlayer(p.name);
    if (!mem || mem.rankNo !== GUILD_CHIEF_RANK) {
      sysMessage(p, '只有行会掌门可以设置联盟开关。');
      return;
    }
    mem.guild.enableAuthAlly = !mem.guild.enableAuthAlly;
    this.persistGuild(mem.guild);
    sysMessage(p, mem.guild.enableAuthAlly ? '[允许行会联盟]' : '[禁止行会联盟]');
  }

  /** CM_GUILDALLY / `@联盟`: requires facing partner chief with `enableAuthAlly` enabled and no active war. */
  makeAlly(p: Player): { ok: true; code: 0 } | { ok: false; code: number } {
    const fail = (code: number): { ok: false; code: number } => {
      p.send(makeMessage(SM_GUILDMAKEALLY_FAIL, { recog: code }));
      return { ok: false, code };
    };
    const m1 = this.guildOfPlayer(p.name);
    if (!m1 || m1.rankNo !== GUILD_CHIEF_RANK) return fail(-1);
    const pose = poseCreature(p);
    if (!(pose instanceof Player) || pose === p || poseCreature(pose) !== p) return fail(-1);
    const m2 = this.guildOfPlayer(pose.name);
    if (!m2 || m2.rankNo !== GUILD_CHIEF_RANK || m1.guild === m2.guild) return fail(-3);
    if (!m2.guild.enableAuthAlly) return fail(-4);
    const k1 = m1.guild.name.toLowerCase();
    const k2 = m2.guild.name.toLowerCase();
    if (m1.guild.wars.has(k2) || m2.guild.wars.has(k1)) return fail(-2);

    m1.guild.allies.add(k2);
    m2.guild.allies.add(k1);
    this.host.db?.setGuildAlly(m1.guild.name, m2.guild.name, true);
    this.sendGuildMsg(m1.guild, `${m2.guild.name} 行会已与本行会结成同盟！`);
    this.sendGuildMsg(m2.guild, `${m1.guild.name} 行会已与本行会结成同盟！`);
    p.send(makeMessage(SM_GUILDMAKEALLY_OK));
    this.refreshGuildMembers(m1.guild);
    this.refreshGuildMembers(m2.guild);
    return { ok: true, code: 0 };
  }

  /** CM_GUILDBREAKALLY: chief breaks alliance with named guild. */
  breakAlly(p: Player, targetGuildName: string): boolean {
    const m1 = this.guildOfPlayer(p.name);
    const g2 = this.guilds.get(targetGuildName.trim().toLowerCase());
    if (!m1 || m1.rankNo !== GUILD_CHIEF_RANK || !g2) {
      p.send(makeMessage(SM_GUILDBREAKALLY_FAIL));
      return false;
    }
    const k1 = m1.guild.name.toLowerCase();
    const k2 = g2.name.toLowerCase();
    if (!m1.guild.allies.has(k2)) {
      p.send(makeMessage(SM_GUILDBREAKALLY_FAIL));
      return false;
    }
    m1.guild.allies.delete(k2);
    g2.allies.delete(k1);
    this.host.db?.setGuildAlly(m1.guild.name, g2.name, false);
    this.sendGuildMsg(m1.guild, `本行会已解除与 ${g2.name} 的同盟。`);
    this.sendGuildMsg(g2, `${m1.guild.name} 已解除与本行会的同盟。`);
    p.send(makeMessage(SM_GUILDBREAKALLY_OK));
    this.refreshGuildMembers(m1.guild);
    this.refreshGuildMembers(g2);
    return true;
  }

  /** King NPC `@guildwar` (ObjNpc.pas:11351-11400): declares 3-hour guild war for 30,000 gold. */
  declareWar(challenger: Player, targetGuildName: string): { ok: true } | { ok: false; reason: string } {
    const m1 = this.guildOfPlayer(challenger.name);
    if (!m1 || m1.rankNo !== GUILD_CHIEF_RANK) return { ok: false, reason: '只有行会掌门可以申请行会战争。' };
    const g2 = this.guilds.get(targetGuildName.trim().toLowerCase());
    if (!g2) return { ok: false, reason: '找不到该行会。' };
    if (g2 === m1.guild) return { ok: false, reason: '不能向自己行会宣战。' };
    const k1 = m1.guild.name.toLowerCase();
    const k2 = g2.name.toLowerCase();
    if (m1.guild.allies.has(k2)) return { ok: false, reason: '同盟行会之间无法宣战。' };
    if (m1.guild.wars.has(k2)) return { ok: false, reason: '你们已经处于行会战争状态。' };
    if (challenger.gold < GUILD_WAR_GOLD) return { ok: false, reason: `需要 ${GUILD_WAR_GOLD} 金币。` };

    challenger.gold -= GUILD_WAR_GOLD;
    challenger.send(makeMessage(SM_GOLDCHANGED, { recog: challenger.gold }));
    m1.guild.wars.set(k2, GUILD_WAR_MS);
    g2.wars.set(k1, GUILD_WAR_MS);
    this.host.db?.setGuildWar(m1.guild.name, g2.name, GUILD_WAR_MS);

    const notice = `[行会战争] ${m1.guild.name} 向 ${g2.name} 发起了行会战争（持续 3 小时）！`;
    const msg = makeMessage(SM_SYSMESSAGE, { recog: 0, param: makeWord(255, 56) }, encodeString(notice));
    for (const pl of this.host.players) if (!pl.ghost) pl.send(msg);
    this.refreshGuildMembers(m1.guild);
    this.refreshGuildMembers(g2);
    return { ok: true };
  }

  /** Test hook only: creates a guild with `p` as chief, or joins `p` into an existing guild cleanly. */
  testAssignGuild(p: Player, guildName: string, asChief: boolean): GuildRecord {
    const trimmed = guildName.trim();
    const key = trimmed.toLowerCase();
    const prev = this.guildOfPlayer(p.name);
    if (prev && prev.guild.name.toLowerCase() !== key) {
      this.removeFromRanks(prev.guild, p.name);
      this.memberIndex.delete(p.name.toLowerCase());
      this.persistGuild(prev.guild);
    }
    let g = this.guilds.get(key);
    if (!g) {
      g = {
        name: trimmed,
        notices: [],
        enableAuthAlly: false,
        createdAt: Date.now(),
        ranks: [{ rankNo: GUILD_CHIEF_RANK, rankName: DEFAULT_GUILD_CHIEF_TITLE, members: [] }],
        allies: new Set(),
        wars: new Map(),
      };
      this.guilds.set(key, g);
    }
    const targetRankNo = asChief ? GUILD_CHIEF_RANK : GUILD_MEMBER_RANK;
    let rank = g.ranks.find((r) => r.rankNo === targetRankNo);
    if (!rank) {
      rank = {
        rankNo: targetRankNo,
        rankName: asChief ? DEFAULT_GUILD_CHIEF_TITLE : DEFAULT_GUILD_MEMBER_TITLE,
        members: [],
      };
      g.ranks.push(rank);
    }
    if (!rank.members.some((m) => m.toLowerCase() === p.name.toLowerCase())) rank.members.push(p.name);
    this.memberIndex.set(p.name.toLowerCase(), { guildKey: key, rankNo: targetRankNo });
    this.persistGuild(g);
    this.sendChangeGuildName(p);
    this.host.notifyMemberUpdate(p);
    return g;
  }

  /** Decrements active guild wars and clears expired ones (decision D2). */
  tick(dtMs: number): void {
    if (dtMs <= 0) return;
    this.warSyncAccumMs += dtMs;
    const syncDb = this.warSyncAccumMs >= WAR_SYNC_INTERVAL_MS;
    if (syncDb) this.warSyncAccumMs = 0;

    const visited = new Set<string>();
    for (const [k1, g1] of this.guilds) {
      for (const [k2, rem] of [...g1.wars]) {
        const pairKey = k1 < k2 ? `${k1}|${k2}` : `${k2}|${k1}`;
        if (visited.has(pairKey)) continue;
        visited.add(pairKey);
        const next = Math.max(0, rem - dtMs);
        const g2 = this.guilds.get(k2);
        if (next <= 0) {
          g1.wars.delete(k2);
          g2?.wars.delete(k1);
          this.host.db?.setGuildWar(g1.name, g2?.name ?? k2, 0);
          this.sendGuildMsg(g1, `与 ${g2?.name ?? k2} 的行会战争已结束。`);
          if (g2) this.sendGuildMsg(g2, `与 ${g1.name} 的行会战争已结束。`);
          this.refreshGuildMembers(g1);
          if (g2) this.refreshGuildMembers(g2);
        } else {
          g1.wars.set(k2, next);
          g2?.wars.set(k1, next);
          if (syncDb) this.host.db?.setGuildWar(g1.name, g2?.name ?? k2, next);
        }
      }
    }
  }
}
