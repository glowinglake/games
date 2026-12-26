// Sabuk Castle siege, treasury, gates/walls, guards, shop discount/tax and King/Official NPC hooks
// (M2Server/Castle.pas:197-1249, ObjNpc.pas:11150-11550; Decisions D2 & D5, GPL-3.0).
import { STATE_STONE_MODE } from '@mir2/shared/game/magic';
import {
  CASTLE_DAILY_GOLD, CASTLE_GET_MIN_MS, CASTLE_MAX_GOLD, CASTLE_WAR_HOUR, CASTLE_WARN_MS, CASTLE_MEMBER_PRICE_RATE, CASTLE_TAX_RATE,
  CASTLE_WAR_MS, CASTLE_WAR_RANGE_X, CASTLE_WAR_RANGE_Y, GUILD_WAR_GOLD, HIRE_GUARD_GOLD,
  REPAIR_DOOR_GOLD, REPAIR_WALL_GOLD, SABUK_ARCHER_SLOTS, SABUK_CASTLE_NAME, SABUK_DOOR_POS,
  SABUK_GUARD_SLOTS, SABUK_HOME, SABUK_MAP, SABUK_PALACE_MAP, SABUK_SECRET_MAP, SABUK_WALLS,
  ZUMA_PIECE_NAME,
} from '@mir2/shared/game/social';
import { HUMAN_MAX_GOLD } from './drops';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { SM_DELITEMS, SM_GOLDCHANGED, SM_MERCHANTSAY, SM_TURN } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import type { Rng } from '@mir2/shared/util/rng';
import type { GameData } from '../data/gameData';
import type { CastleAttackerRow, CastleGuardRow, CastleStateRow, Database } from '../db/database';
import type { GameContext } from './context';
import type { Creature } from './creature';
import type { Envir } from './envir';
import { weightChanged } from './equipment';
import type { GuildManager } from './guild';
import { Monster } from './monster';
import { closeCastleDoor, openCastleDoor, refreshStructureAlive, syncStructureCells } from './monsterAi';
import type { Npc } from './npc';
import type { Player } from './player';
import { gotoLabel, type ScriptHost } from './scriptRunner';
import { refreshStatus } from './status';

export { HUMAN_MAX_GOLD };

export interface CastleHost {
  players: Iterable<Player>;
  data: GameData;
  guildMgr: GuildManager;
  rng: Rng;
  tryEnvir(map: string): Envir<Creature> | undefined;
  newId(): number;
  registerStructure(m: Monster): void;
  sendRef(c: Creature, m: GameMessage, includeSelf?: boolean): void;
  broadcast(text: string): void;
  refreshPlayerAppearance(p: Player): void;
  refreshAreaState(p: Player): void;
  db?: Pick<Database, 'getCastleState' | 'saveCastleState' | 'listCastleAttackers' | 'saveCastleAttackers'>;
  /** Wall clock in ms (the 20:00 war start and the day keys); default Date.now. */
  wallNow?: () => number;
}

export interface StartWarOptions {
  durationMs?: number;
  captureDelayMs?: number;
  guilds?: readonly string[];
}

/** The local date as YYYY-MM-DD (Delphi compares DecodeDate(Now): the server's local day). */
export function todayKey(d = new Date()): string {
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}

export class CastleManager {
  castleName = SABUK_CASTLE_NAME;
  ownGuild = '';
  changeDate = todayKey();
  warDate = todayKey();
  incomeDate = todayKey();
  totalGold = 0;
  todayIncome = 0;
  underWar = false;
  warStartTick = 0;
  warDurationMs = CASTLE_WAR_MS;
  captureDelayMs = CASTLE_GET_MIN_MS;
  guardRulePkAttack = false;

  attackers: CastleAttackerRow[] = [];
  readonly activeAttackGuilds = new Set<string>(); // lower-case guild keys
  readonly activeAttackerNames: string[] = [];

  mainDoor: Monster | null = null;
  walls: [Monster | null, Monster | null, Monster | null] = [null, null, null];
  archers: (Monster | null)[] = new Array<Monster | null>(SABUK_ARCHER_SLOTS.length).fill(null);
  guards: (Monster | null)[] = new Array<Monster | null>(SABUK_GUARD_SLOTS.length).fill(null);

  private savedDoorHp = 10_000;
  private savedDoorOpen = false;
  private savedWallHps: [number, number, number] = [5000, 5000, 5000];
  private savedGuards: CastleGuardRow[] = [];
  private structuresReady = false;

  constructor(private readonly host: CastleHost, private readonly gameCtx: () => GameContext) {
    this.loadFromDb();
  }

  private loadFromDb(): void {
    const row = this.host.db?.getCastleState(0);
    if (row) {
      this.castleName = row.name || SABUK_CASTLE_NAME;
      this.ownGuild = row.ownGuild;
      this.changeDate = row.changeDate || this.today();
      this.warDate = row.warDate || this.today();
      this.incomeDate = row.incomeDate || this.today();
      this.totalGold = Math.max(0, row.totalGold);
      this.todayIncome = Math.max(0, row.todayIncome);
      this.savedDoorHp = row.doorHp;
      this.savedDoorOpen = row.doorOpen;
      this.savedWallHps = [row.leftWallHp, row.centerWallHp, row.rightWallHp];
      this.savedGuards = [...row.guards];
    }
    this.attackers = this.host.db?.listCastleAttackers() ?? [];
  }

  save(): void {
    const guardsOut: CastleGuardRow[] = [];
    for (let i = 0; i < this.archers.length; i++) {
      const m = this.archers[i];
      if (m && !m.ghost && m.hp > 0) guardsOut.push({ slot: i, kind: 'archer', hp: m.hp });
    }
    for (let i = 0; i < this.guards.length; i++) {
      const m = this.guards[i];
      if (m && !m.ghost && m.hp > 0) guardsOut.push({ slot: i, kind: 'guard', hp: m.hp });
    }
    const row: CastleStateRow = {
      id: 0,
      name: this.castleName,
      ownGuild: this.ownGuild,
      changeDate: this.changeDate,
      warDate: this.warDate,
      totalGold: this.totalGold,
      todayIncome: this.todayIncome,
      incomeDate: this.incomeDate,
      doorHp: this.mainDoor ? (this.mainDoor.death ? 0 : this.mainDoor.hp) : this.savedDoorHp,
      doorOpen: this.mainDoor ? this.mainDoor.doorOpen : this.savedDoorOpen,
      leftWallHp: this.walls[0] ? (this.walls[0].death ? 0 : this.walls[0].hp) : this.savedWallHps[0],
      centerWallHp: this.walls[1] ? (this.walls[1].death ? 0 : this.walls[1].hp) : this.savedWallHps[1],
      rightWallHp: this.walls[2] ? (this.walls[2].death ? 0 : this.walls[2].hp) : this.savedWallHps[2],
      guards: guardsOut,
    };
    this.host.db?.saveCastleState(row);
  }

  /** Spawns Sabuk Door, 3 Walls and any hired Guards/Archers if full map `3` (>680x340) is present. */
  initStructures(now = 0): void {
    if (this.structuresReady) return;
    const env = this.host.tryEnvir(SABUK_MAP);
    if (!env || env.width <= 680 || env.height <= 340) return;
    this.structuresReady = true;

    const place = (monName: string, x: number, y: number, hp?: number): Monster | null => {
      const d = this.host.data.monsters.get(monName);
      if (!d) return null;
      const m = Monster.create(this.gameCtx(), this.host.newId(), d, env, x, y, now);
      m.castleOwned = true;
      m.dir = 0;
      if (hp !== undefined) {
        m.hp = Math.min(m.maxHp, Math.max(0, hp));
        if (m.hp === 0) m.death = true;
      }
      env.add(m);
      this.host.registerStructure(m);
      syncStructureCells(m);
      this.host.sendRef(m, makeMessage(SM_TURN, { recog: m.id, param: m.x, tag: m.y, series: m.dir }));
      return m;
    };

    this.mainDoor = place(SABUK_DOOR_POS.name, SABUK_DOOR_POS.x, SABUK_DOOR_POS.y, this.savedDoorHp);
    if (this.mainDoor && !this.mainDoor.death) {
      if (this.savedDoorOpen) openCastleDoor(this.gameCtx(), this.mainDoor);
      else closeCastleDoor(this.gameCtx(), this.mainDoor);
    }

    for (let i = 0; i < SABUK_WALLS.length; i++) {
      const wDef = SABUK_WALLS[i];
      const w = place(wDef.name, wDef.x, wDef.y, this.savedWallHps[i]);
      if (w) {
        w.stoneMode = !this.underWar;
        if (w.stoneMode) w.charStatusEx |= STATE_STONE_MODE;
        else w.charStatusEx &= ~STATE_STONE_MODE;
        refreshStatus(this.gameCtx(), w);
      }
      this.walls[i] = w;
    }

    for (const g of this.savedGuards) {
      if (g.hp <= 0) continue;
      if (g.kind === 'archer' && SABUK_ARCHER_SLOTS[g.slot]) {
        const pt = SABUK_ARCHER_SLOTS[g.slot];
        const m = place('弓箭守卫', pt.x, pt.y, g.hp);
        if (m) {
          m.dir = 3;
          m.guardHome = { x: pt.x, y: pt.y, dir: 3 };
          this.archers[g.slot] = m;
        }
      } else if (g.kind === 'guard' && SABUK_GUARD_SLOTS[g.slot]) {
        const pt = SABUK_GUARD_SLOTS[g.slot];
        const m = place('卫士', pt.x, pt.y, g.hp);
        if (m) {
          m.guardHome = { x: pt.x, y: pt.y, dir: 0 };
          this.guards[g.slot] = m;
        }
      }
    }
  }

  lordName(): string {
    if (!this.ownGuild) return '无';
    const g = this.host.guildMgr.getGuild(this.ownGuild);
    return g?.ranks[0]?.members[0] ?? '无';
  }

  inWarArea(mapName: string, x: number, y: number): boolean {
    if (mapName === SABUK_PALACE_MAP || mapName === SABUK_SECRET_MAP) return true;
    if (mapName !== SABUK_MAP) return false;
    return Math.abs(SABUK_HOME.x - x) < CASTLE_WAR_RANGE_X && Math.abs(SABUK_HOME.y - y) < CASTLE_WAR_RANGE_Y;
  }

  isFreePk(c: Creature): boolean {
    return this.underWar && this.inWarArea(c.envir.name, c.x, c.y);
  }

  castleSide(p: Player): 'owner' | 'attacker' | 'none' {
    if (!this.underWar) return 'none';
    const g = this.host.guildMgr.guildOfPlayer(p.name)?.guild;
    if (!g) return 'none';
    const gKey = g.name.toLowerCase();
    const ownKey = this.ownGuild.toLowerCase();
    if (ownKey && (gKey === ownKey || g.allies.has(ownKey))) return 'owner';
    if (this.activeAttackGuilds.has(gKey)) return 'attacker';
    for (const atk of this.activeAttackGuilds) {
      if (atk !== ownKey && g.allies.has(atk)) return 'attacker';
    }
    return 'none';
  }

  priceFor(isCastleMerchant: boolean, p: Player, rawPrice: number): number {
    if (!isCastleMerchant || this.underWar || !this.ownGuild) return rawPrice;
    const mem = this.host.guildMgr.guildOfPlayer(p.name);
    if (mem && mem.guild.name.toLowerCase() === this.ownGuild.toLowerCase()) {
      return Math.max(1, Math.floor((rawPrice * CASTLE_MEMBER_PRICE_RATE) / 100));
    }
    return rawPrice;
  }

  onShopIncome(isCastleMerchant: boolean, goldSpent: number): void {
    if (!isCastleMerchant || goldSpent <= 0) return;
    const today = this.today();
    if (today !== this.incomeDate) {
      this.incomeDate = today;
      this.todayIncome = 0;
    }
    const tax = goldSpent >= 20 ? Math.max(1, Math.floor(goldSpent * CASTLE_TAX_RATE)) : Math.floor(goldSpent * CASTLE_TAX_RATE);
    if (tax <= 0) return;
    const roomDay = Math.max(0, CASTLE_DAILY_GOLD - this.todayIncome);
    const inGold = Math.min(tax, roomDay);
    if (inGold <= 0) return;
    this.todayIncome += inGold;
    this.totalGold = Math.min(CASTLE_MAX_GOLD, this.totalGold + inGold);
    this.save();
  }

  /** The local day key of the wall clock. */
  private today(): string {
    return todayKey(new Date(this.wallNow()));
  }

  private wallNow(): number {
    return this.host.wallNow?.() ?? Date.now();
  }

  /**
   * Not Delphi (AddAttackerInfo adds nStartCastleWarDays = 4): the war is the same day when the sign-up is before
   * 20:00 (CASTLE_WAR_HOUR), else the next day.
   */
  signUpDate(): string {
    const d = new Date(this.wallNow());
    if (d.getHours() >= CASTLE_WAR_HOUR) d.setDate(d.getDate() + 1);
    return todayKey(d);
  }

  /** The guilds signed up for the war of `day` (default today). */
  attackersOn(day = this.today()): string[] {
    return this.attackers.filter((a) => a.attackDate === day).map((a) => a.guildName);
  }

  registerAttacker(guildName: string, attackDate = this.signUpDate()): boolean {
    const key = guildName.trim().toLowerCase();
    if (!key) return false;
    if (this.attackers.some((a) => a.guildName.toLowerCase() === key)) return false;
    this.attackers.push({ guildName: guildName.trim(), attackDate });
    this.host.db?.saveCastleAttackers(this.attackers);
    return true;
  }

  setOwnerGuild(guildName: string, _now = 0): void {
    const prevKey = this.ownGuild;
    this.ownGuild = guildName.trim();
    this.changeDate = this.today();
    this.save();
    for (const pl of this.host.players) {
      if (pl.ghost) continue;
      const gName = this.host.guildMgr.guildOfPlayer(pl.name)?.guild.name;
      if (gName && (gName.toLowerCase() === prevKey.toLowerCase() || gName.toLowerCase() === this.ownGuild.toLowerCase())) {
        this.host.refreshPlayerAppearance(pl);
      }
    }
  }

  openDoor(): boolean {
    if (!this.mainDoor) return false;
    openCastleDoor(this.gameCtx(), this.mainDoor);
    this.save();
    return true;
  }

  closeDoor(): boolean {
    if (!this.mainDoor) return false;
    closeCastleDoor(this.gameCtx(), this.mainDoor);
    this.save();
    return true;
  }

  setDoorHp(hp: number): boolean {
    if (!this.mainDoor) return false;
    const clamped = Math.max(0, Math.min(this.mainDoor.maxHp, hp));
    this.mainDoor.hp = clamped;
    this.mainDoor.death = clamped === 0;
    if (clamped === 0) this.mainDoor.doorOpen = false;
    syncStructureCells(this.mainDoor);
    refreshStructureAlive(this.gameCtx(), this.mainDoor);
    this.save();
    return true;
  }

  startWar(now: number, opts: StartWarOptions = {}): void {
    this.initStructures(now);
    this.underWar = true;
    this.endNoticeSent = false;
    this.warStartTick = now;
    this.warDurationMs = opts.durationMs ?? CASTLE_WAR_MS;
    this.captureDelayMs = opts.captureDelayMs ?? CASTLE_GET_MIN_MS;
    this.warDate = this.today();
    this.activeAttackGuilds.clear();
    this.activeAttackerNames.length = 0;

    const picked = opts.guilds ?? this.attackers.map((a) => a.guildName);
    for (const raw of picked) {
      const key = raw.trim().toLowerCase();
      if (!key || this.activeAttackGuilds.has(key)) continue;
      this.activeAttackGuilds.add(key);
      this.activeAttackerNames.push(raw.trim());
    }
    if (!opts.guilds && this.attackers.length > 0) {
      this.attackers = [];
      this.host.db?.saveCastleAttackers([]);
    }
    if (this.mainDoor && !this.mainDoor.death && this.mainDoor.doorOpen) {
      closeCastleDoor(this.gameCtx(), this.mainDoor);
    }
    for (const w of this.walls) {
      if (!w || w.death) continue;
      w.stoneMode = false;
      w.charStatusEx &= ~STATE_STONE_MODE;
      refreshStatus(this.gameCtx(), w);
    }
    this.host.broadcast(`[${this.castleName} 攻城战已经开始]`);
    for (const pl of this.host.players) {
      if (pl.ghost) continue;
      this.host.refreshPlayerAppearance(pl);
      this.host.refreshAreaState(pl);
    }
    this.save();
  }

  stopWar(_now: number): void {
    if (!this.underWar) return;
    this.underWar = false;
    this.activeAttackGuilds.clear();
    this.activeAttackerNames.length = 0;
    for (const w of this.walls) {
      if (!w) continue;
      w.stoneMode = true;
      w.charStatusEx |= STATE_STONE_MODE;
      refreshStatus(this.gameCtx(), w);
    }
    this.host.broadcast(`[${this.castleName} 攻城战已经结束]`);
    for (const pl of this.host.players) {
      if (pl.ghost) continue;
      this.host.refreshPlayerAppearance(pl);
      this.host.refreshAreaState(pl);
    }
    this.save();
  }

  /**
   * TUserCastle.Run (Castle.pas:619-700): once a day, in the hour CASTLE_WAR_HOUR (20), the war starts when guilds
   * signed up for today (they and the owner fight); CASTLE_WARN_MS (5 min) before the end a notice goes out; after
   * CASTLE_WAR_MS (30 min) it stops.
   */
  tick(now: number): void {
    if (!this.underWar) {
      this.checkWarStart(now);
      return;
    }
    if (!this.endNoticeSent && now - this.warStartTick > this.warDurationMs - CASTLE_WARN_MS) {
      this.endNoticeSent = true;
      this.host.broadcast(`[${this.castleName} 攻城战离结束还有${Math.round(CASTLE_WARN_MS / 60_000)}分钟]`);
    }
    if (now - this.warStartTick >= this.warDurationMs) {
      this.stopWar(now);
      return;
    }
    if (now - this.warStartTick < this.captureDelayMs) return;

    const palaceEnv = this.host.tryEnvir(SABUK_PALACE_MAP);
    if (!palaceEnv) return;
    const occupants: { player: Player; guildName: string; guildKey: string }[] = [];
    for (const pl of this.host.players) {
      if (pl.ghost || pl.death || pl.envir !== palaceEnv) continue;
      const g = this.host.guildMgr.guildOfPlayer(pl.name)?.guild;
      if (!g) return; // unguilded player contesting palace prevents capture
      occupants.push({ player: pl, guildName: g.name, guildKey: g.name.toLowerCase() });
    }
    if (occupants.length === 0) return;

    const winner = occupants[0];
    if (winner.guildKey === this.ownGuild.toLowerCase()) return;
    if (this.activeAttackGuilds.size > 0 && !this.activeAttackGuilds.has(winner.guildKey)) return;
    if (!occupants.every((o) => o.guildKey === winner.guildKey)) return;

    if (this.ownGuild) this.activeAttackGuilds.add(this.ownGuild.toLowerCase());
    this.setOwnerGuild(winner.guildName, now);
    this.activeAttackGuilds.delete(winner.guildKey);
    this.host.broadcast(`[${this.castleName} 已被 ${winner.guildName} 占领]`);
  }

  /** m_boStartWar: the day the 20:00 check last ran (one check a day). */
  private startCheckedDay = '';
  /** m_boShowOverMsg. */
  private endNoticeSent = false;

  private checkWarStart(now: number): void {
    const wall = new Date(this.wallNow());
    if (wall.getHours() !== CASTLE_WAR_HOUR) return;
    const day = todayKey(wall);
    if (this.startCheckedDay === day) return;
    this.startCheckedDay = day;
    const due = this.attackersOn(day);
    // Not Delphi: sign-ups for a past day are dropped (Delphi keeps them; they never match again).
    const before = this.attackers.length;
    this.attackers = this.attackers.filter((a) => a.attackDate > day);
    if (this.attackers.length !== before) this.host.db?.saveCastleAttackers(this.attackers);
    if (due.length === 0) return;
    this.startWar(now, { guilds: due });
  }

  resolveVar(tag: string): string | null {
    switch (tag) {
      case '$CASTLEGOLD': return String(this.totalGold);
      case '$TODAYINCOME': return String(this.todayIncome);
      case '$CASTLEDOORSTATE':
        if (!this.mainDoor) return '正常';
        return this.mainDoor.death ? '损毁' : this.mainDoor.doorOpen ? '开启' : '关闭';
      case '$REPAIRDOORGOLD': return String(REPAIR_DOOR_GOLD);
      case '$REPAIRWALLGOLD': return String(REPAIR_WALL_GOLD);
      case '$GUARDFEE': return String(HIRE_GUARD_GOLD);
      case '$ARCHERFEE': return String(HIRE_GUARD_GOLD);
      case '$GUARDRULE': return this.guardRulePkAttack ? '攻击模式' : '一般攻击';
      case '$GUILDWARFEE': return String(GUILD_WAR_GOLD);
      case '$CASTLEWARDATE': return this.warDate;
      case '$LISTOFWAR': {
        const list = [...new Set([...this.activeAttackerNames, ...this.attackers.map((a) => a.guildName)])];
        return list.length > 0 ? list.join(', ') : '无';
      }
      default: return null;
    }
  }

  /** Decision D5: King NPC `@main` includes `<申请攻城战./@requestcastlewar>`. */
  npcRenderMain(npc: Npc, sayText: string): string {
    if (npc.npcType !== 1) return sayText;
    if (sayText.toLowerCase().includes('@requestcastlewar')) return sayText;
    return `${sayText.trimEnd()}\\ <申请攻城战./@requestcastlewar>`;
  }

  private say(npc: Npc, p: Player, text: string): void {
    p.send(makeMessage(SM_MERCHANTSAY, { recog: npc.id, param: 0 }, encodeString(`${npc.name}/${text}`)));
  }

  handleBuiltInNpc(
    ctx: GameContext,
    host: ScriptHost,
    npc: Npc,
    p: Player,
    lowerLabel: string,
    rawData: string,
    now: number,
  ): boolean {
    if (npc.npcType === 1) return this.handleKing(ctx, host, npc, p, lowerLabel, rawData, now);
    if (npc.npcType === 2) return this.handleOfficial(ctx, host, npc, p, lowerLabel, rawData, now);
    return false;
  }

  private handleKing(
    ctx: GameContext,
    host: ScriptHost,
    npc: Npc,
    p: Player,
    lowerLabel: string,
    rawData: string,
    now: number,
  ): boolean {
    const cr = rawData.indexOf('\r');
    const arg = cr >= 0 ? rawData.slice(cr + 1).trim() : '';

    if (lowerLabel === '@@buildguildnow') {
      const res = this.host.guildMgr.buildGuild(p, arg, now);
      if (res.ok) {
        this.say(npc, p, `恭喜！你已经成功创立行会 <${res.guild.name}>。\\ \\ <确定/@exit>`);
      } else if (res.code === -4) {
        this.say(npc, p, '创立行会需要 1,000,000 金币和一个沃玛号角。\\ \\ <返回/@main>');
      } else {
        this.say(npc, p, '无法创建该行会，请检查行会名称或是否已加入行会。\\ \\ <返回/@main>');
      }
      return true;
    }

    if (lowerLabel === '@@guildwar') {
      const res = this.host.guildMgr.declareWar(p, arg);
      if (res.ok) this.say(npc, p, `行会战争申请成功，将持续 3 小时。\\ \\ <关闭/@exit>`);
      else this.say(npc, p, `${res.reason}\\ \\ <返回/@main>`);
      return true;
    }

    if (lowerLabel === '@requestcastlewarnow' || (lowerLabel === '@requestcastlewar' && !npc.script.byLabel.has('@requestcastlewar'))) {
      const mem = this.host.guildMgr.guildOfPlayer(p.name);
      if (!mem || !this.host.guildMgr.isChief(p)) {
        this.say(npc, p, '只有行会掌门人才能申请攻城战。\\ \\ <返回/@main>');
        return true;
      }
      if (this.ownGuild && mem.guild.name.toLowerCase() === this.ownGuild.toLowerCase()) {
        this.say(npc, p, '你们行会已经是这座城堡的主人了。\\ \\ <返回/@main>');
        return true;
      }
      const idx = p.bag.findIndex((u) => p.stdItem(u.index)?.name === ZUMA_PIECE_NAME);
      if (idx < 0) {
        this.say(npc, p, '申请攻城战需要携带一个祖玛头像。\\ \\ <返回/@main>');
        return true;
      }
      const [item] = p.bag.splice(idx, 1);
      p.send(makeMessage(SM_DELITEMS, { series: 1 }, encodeString(`${ZUMA_PIECE_NAME}/${item!.makeIndex}/`)));
      weightChanged(p);
      this.registerAttacker(mem.guild.name);
      if (npc.script.byLabel.has('~@request_ok')) {
        gotoLabel(ctx, host, npc, p, '~@request_ok', false, now);
      } else {
        this.say(npc, p, `攻城战申请已经受理，请注意攻城时间。\\ \\ <确定/@exit>`);
      }
      return true;
    }

    return false;
  }

  private handleOfficial(
    ctx: GameContext,
    host: ScriptHost,
    npc: Npc,
    p: Player,
    lowerLabel: string,
    rawData: string,
    now: number,
  ): boolean {
    const castleAction = lowerLabel === '@@withdrawal' || lowerLabel === '@@receipts' ||
      lowerLabel === '@openmaindoor' || lowerLabel === '@closemaindoor' || lowerLabel === '@repairdoornow' ||
      lowerLabel.startsWith('@repairwallnow') || lowerLabel.startsWith('@hireguardnow') ||
      lowerLabel.startsWith('@hirearchernow') || lowerLabel.startsWith('@guardrule_');
    if (!castleAction) return false;

    const mem = this.host.guildMgr.guildOfPlayer(p.name);
    const isLord = Boolean(this.ownGuild && mem && mem.guild.name.toLowerCase() === this.ownGuild.toLowerCase() && this.host.guildMgr.isChief(p));
    if (!isLord) {
      this.say(npc, p, '只有沙巴克城主才可以执行该管理命令。\\ \\ <返回/@main>');
      return true;
    }

    const cr = rawData.indexOf('\r');
    const amount = cr >= 0 ? Number.parseInt(rawData.slice(cr + 1).trim(), 10) : 0;

    if (lowerLabel === '@@withdrawal') {
      if (!Number.isInteger(amount) || amount <= 0 || amount > this.totalGold || p.gold + amount > HUMAN_MAX_GOLD) {
        this.say(npc, p, '提取金额无效或城堡资金不足。\\ \\ <返回/@main>');
        return true;
      }
      this.totalGold -= amount;
      p.gold += amount;
      p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
      this.save();
      this.say(npc, p, `已提取 ${amount} 金币，当前城堡资金 ${this.totalGold}。\\ \\ <返回/@main>`);
      return true;
    }

    if (lowerLabel === '@@receipts') {
      if (!Number.isInteger(amount) || amount <= 0 || amount > p.gold || this.totalGold + amount > CASTLE_MAX_GOLD) {
        this.say(npc, p, '存入金额无效或背包金币不足。\\ \\ <返回/@main>');
        return true;
      }
      p.gold -= amount;
      this.totalGold += amount;
      p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
      this.save();
      this.say(npc, p, `已存入 ${amount} 金币，当前城堡资金 ${this.totalGold}。\\ \\ <返回/@main>`);
      return true;
    }

    if (lowerLabel === '@openmaindoor') {
      this.openDoor();
      if (npc.script.byLabel.has('@openmaindoor')) gotoLabel(ctx, host, npc, p, '@openmaindoor', false, now);
      else this.say(npc, p, '大门被打开了。\\ \\ <返回/@treatdoor>');
      return true;
    }

    if (lowerLabel === '@closemaindoor') {
      this.closeDoor();
      if (npc.script.byLabel.has('@closemaindoor')) gotoLabel(ctx, host, npc, p, '@closemaindoor', false, now);
      else this.say(npc, p, '大门被关闭了。\\ \\ <返回/@treatdoor>');
      return true;
    }

    if (lowerLabel === '@repairdoornow') {
      if (this.underWar || !this.mainDoor || (!this.mainDoor.death && this.mainDoor.hp >= this.mainDoor.maxHp)) {
        this.say(npc, p, '攻城战期间或大门完好时无需修理。\\ \\ <返回/@repaircastle>');
        return true;
      }
      if (this.totalGold < REPAIR_DOOR_GOLD) {
        this.say(npc, p, `城堡资金不足 ${REPAIR_DOOR_GOLD} 金币。\\ \\ <返回/@repaircastle>`);
        return true;
      }
      this.totalGold -= REPAIR_DOOR_GOLD;
      this.mainDoor.hp = this.mainDoor.maxHp;
      this.mainDoor.death = false;
      this.mainDoor.doorOpen = false;
      this.mainDoor.stoneMode = false;
      this.mainDoor.charStatusEx &= ~STATE_STONE_MODE;
      refreshStatus(ctx, this.mainDoor);
      refreshStructureAlive(ctx, this.mainDoor);
      this.save();
      this.say(npc, p, '城门已加固修复。\\ \\ <返回/@repaircastle>');
      return true;
    }

    if (lowerLabel.startsWith('@repairwallnow')) {
      const idx = Number.parseInt(lowerLabel.slice('@repairwallnow'.length), 10) - 1;
      const wall = this.walls[idx];
      if (this.underWar || !wall || (!wall.death && wall.hp >= wall.maxHp)) {
        this.say(npc, p, '攻城战期间或城墙完好时无需修理。\\ \\ <返回/@repaircastle>');
        return true;
      }
      if (this.totalGold < REPAIR_WALL_GOLD) {
        this.say(npc, p, `城堡资金不足 ${REPAIR_WALL_GOLD} 金币。\\ \\ <返回/@repaircastle>`);
        return true;
      }
      this.totalGold -= REPAIR_WALL_GOLD;
      wall.hp = wall.maxHp;
      wall.death = false;
      refreshStructureAlive(ctx, wall);
      this.save();
      this.say(npc, p, '城墙已修复。\\ \\ <返回/@repaircastle>');
      return true;
    }

    if (lowerLabel.startsWith('@hirearchernow') || lowerLabel.startsWith('@hireguardnow')) {
      const isArcher = lowerLabel.startsWith('@hirearchernow');
      const idx = Number.parseInt(lowerLabel.slice(isArcher ? '@hirearchernow'.length : '@hireguardnow'.length), 10) - 1;
      const slots = isArcher ? SABUK_ARCHER_SLOTS : SABUK_GUARD_SLOTS;
      const arr = isArcher ? this.archers : this.guards;
      if (idx < 0 || idx >= slots.length || (arr[idx] && !arr[idx]!.death && !arr[idx]!.ghost)) {
        this.say(npc, p, '该位置已有守卫，无法重复雇佣。\\ \\ <返回/@guardcmd>');
        return true;
      }
      if (this.totalGold < HIRE_GUARD_GOLD) {
        this.say(npc, p, `城堡资金不足 ${HIRE_GUARD_GOLD} 金币。\\ \\ <返回/@guardcmd>`);
        return true;
      }
      const env = this.host.tryEnvir(SABUK_MAP);
      const monDef = this.host.data.monsters.get(isArcher ? '弓箭守卫' : '卫士');
      if (!env || !monDef) {
        this.say(npc, p, '当前无法部署守卫。\\ \\ <返回/@guardcmd>');
        return true;
      }
      this.totalGold -= HIRE_GUARD_GOLD;
      const pt = slots[idx];
      const m = Monster.create(ctx, this.host.newId(), monDef, env, pt.x, pt.y, now);
      m.castleOwned = true;
      m.dir = isArcher ? 3 : 0;
      m.guardHome = { x: pt.x, y: pt.y, dir: m.dir };
      env.add(m);
      this.host.registerStructure(m);
      this.host.sendRef(m, makeMessage(SM_TURN, { recog: m.id, param: m.x, tag: m.y, series: m.dir }));
      arr[idx] = m;
      this.save();
      this.say(npc, p, `已雇佣${isArcher ? '弓箭手' : '卫士'}。\\ \\ <返回/@guardcmd>`);
      return true;
    }

    if (lowerLabel === '@guardrule_pkattack' || lowerLabel === '@guardrule_normalnow') {
      this.guardRulePkAttack = lowerLabel === '@guardrule_pkattack';
      this.say(npc, p, `卫士攻击模式已切换为: ${this.guardRulePkAttack ? '攻击模式' : '一般攻击'}。\\ \\ <返回/@guardcmd>`);
      return true;
    }

    return false;
  }
}
