// Player Killing (PK), attack modes, safe zones, self-defence flag, area state and weapon curse/name colours.
// Ported from M2Server/ObjBase.pas:2234-2432, 4467-4476, 10679-10705, 18868-19272, 20884-21590; M2Share.pas:1643-2949 (GPL-3.0).
import { itemType, U_WEAPON } from '@mir2/shared/game/items';
import type { MapFlags, MapInfoData } from '@mir2/shared/game/mapInfo';
import {
  computeCharNameColor, formatShowName, MAP_MOVE_PROTECT_MS, NAME_COLOR_WHITE, HUMAN_PK_MAX_POINTS, HUMAN_PK_STEP_MS, PK_DECAY_MS, PK_FLAG_MS,
  PK_LUCK_PENALTY, PK_MAX_POINTS, PK_PER_MURDER, pkLevel, RED_HOME, RED_PK_PROTECT_LEVEL, SAFE_AREA_RADIUS,
  SAFE_ZONE_RADIUS, type GuildRelKind,
} from '@mir2/shared/game/social';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  AREA_FIGHT, AREA_FREEPK, AREA_SAFE, HAM_ALL, HAM_GROUP, HAM_GUILD, HAM_PEACE, HAM_PKATTACK, SM_ABILITY,
  SM_AREASTATE, SM_CHANGENAMECOLOR, SM_SUBABILITY, SM_SYSMESSAGE, SM_USERNAME,
} from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import { VIEW_RANGE } from '../config';
import type { GameContext } from './context';
import type { Creature } from './creature';
import { abilityMessage, subAbilityMessage } from './death';
import { sysMessage } from './drops';
import { useItemsMessage } from './equipment';
import { areGroupMates } from './group';
import { Player } from './player';

export interface SafePoint {
  map: string;
  x: number;
  y: number;
}

/** Classic 1.76 town StartPoints + Red Home (M2Share.pas:1693-1715, StartPoint defaults). */
export const DEFAULT_SAFE_ZONES: readonly SafePoint[] = [
  { map: '0', x: 333, y: 268 },
  { map: '0', x: 289, y: 618 },
  { map: '0', x: 650, y: 626 },
  { map: '2', x: 504, y: 485 },
  { map: '3', x: 330, y: 330 },
  { map: '11', x: 177, y: 324 },
  // Not from M2Share: 封魔谷 (M9), 苍月岛 (5), 魔龙城 (6). GeeM2's StartPoint.txt is not fetched; these are the middle
  // of each town's merchants so the towns are safe zones and home points.
  { map: '4', x: 245, y: 215 },
  { map: '5', x: 140, y: 335 },
  { map: '6', x: 120, y: 155 },
  { map: RED_HOME.map, x: RED_HOME.x, y: RED_HOME.y },
];

/** M2Share.pas:1643 SlaveColor[0..8]. */
export const SLAVE_COLORS: readonly number[] = [0xff, 0xfe, 0x93, 0x9a, 0xe5, 0xa8, 0xb4, 0xfc, 249];

/** M2Share.pas:2940-2949 @AttackMode reply lines. */
export const ATTACK_MODE_MESSAGES: readonly { text: string; color: number }[] = [
  { text: '[攻击模式: 全体攻击]', color: makeWord(255, 198) },
  { text: '[攻击模式: 和平攻击]', color: makeWord(219, 255) },
  { text: '[攻击模式: 编组攻击]', color: makeWord(219, 255) },
  { text: '[攻击模式: 行会攻击]', color: makeWord(219, 255) },
  { text: '[攻击模式: 红名攻击]', color: makeWord(219, 255) },
];

export const MSG_MURDER = '你犯了谋杀罪！';
export const MSG_KILLED_BY = (killer: string): string => `你被 ${killer} 杀害了！`;
export const MSG_PROTECTED_BY_LAW = '[你受到正当规则保护。]';
export const MSG_WEAPON_CURSED = '你的武器被诅咒了。';

/** Optional world-provided social/castle/safe-zone hooks (tests with fakeContext may omit them). */
export interface PkContext extends GameContext {
  readonly safeZones?: readonly SafePoint[];
  readonly players?: Iterable<Player>;
  isFreePk?(c: Creature): boolean;
  inGuildWarArea?(c: Creature): boolean;
  guildRelation?(a: Player, b: Player): GuildRelKind;
  areGuildMates?(a: Player, b: Player): boolean;
  guildShowInfo?(p: Player): { guildName: string | null; rankName: string | null; castleName: string | null; isCastleOwner: boolean };
  castleSiegeActiveOn?(c: Creature): boolean;
  castleSide?(p: Player): 'owner' | 'attacker' | 'none';
}

export function getMapFlags(ctx: GameContext | undefined, mapName: string): MapFlags | undefined {
  return (ctx?.data as (GameContext['data'] & { mapInfo?: MapInfoData }) | undefined)?.mapInfo?.maps.get(mapName)?.flags;
}

/**
 * TPlayObject.GetHomePoint (ObjBase.pas:9885-9917, at logon and every 3 s): standing within 50 cells of a start point
 * makes it the player's home (m_sHomeMap / m_nHomeX / m_nHomeY, saved with the character); a red name (PK level 2+)
 * always has the red home.
 */
export function getHomePoint(p: Player, ctx?: GameContext): void {
  for (const pt of safePoints(ctx)) {
    if (pt.map === p.envir.name && Math.abs(p.x - pt.x) < 50 && Math.abs(p.y - pt.y) < 50) {
      p.home = { map: pt.map, x: pt.x, y: pt.y };
      break;
    }
  }
  if (pkLevel(p.pkPoint) >= 2) p.home = { map: RED_HOME.map, x: RED_HOME.x, y: RED_HOME.y };
}

function safePoints(ctx?: GameContext): readonly SafePoint[] {
  return (ctx as PkContext | undefined)?.safeZones ?? DEFAULT_SAFE_ZONES;
}

/** ObjBase.pas:21527-21590 TBaseObject.InSafeZone. */
export function inSafeZone(c: Creature, ctx?: GameContext): boolean {
  if (getMapFlags(ctx, c.envir.name)?.safe) return true;
  for (const pt of safePoints(ctx)) {
    if (pt.map === c.envir.name && Math.abs(c.x - pt.x) <= SAFE_ZONE_RADIUS && Math.abs(c.y - pt.y) <= SAFE_ZONE_RADIUS) {
      return true;
    }
  }
  return false;
}

/** ObjBase.pas:19214-19240 TBaseObject.InSafeArea (radius 60 around start points). */
export function inSafeArea(c: Creature, ctx?: GameContext): boolean {
  if (getMapFlags(ctx, c.envir.name)?.safe) return true;
  for (const pt of safePoints(ctx)) {
    if (pt.map === c.envir.name && Math.abs(c.x - pt.x) <= SAFE_AREA_RADIUS && Math.abs(c.y - pt.y) <= SAFE_AREA_RADIUS) {
      return true;
    }
  }
  return false;
}

export function isInFreePkArea(c: Creature, ctx?: GameContext): boolean {
  return (ctx as PkContext | undefined)?.isFreePk?.(c) ?? false;
}

/** ObjBase.pas:4467-4476 RefUserState bitmask: FIGHT 1, SAFE 2, FREEPK 4. */
export function computeAreaState(p: Player, ctx?: GameContext): number {
  let state = 0;
  const f = getMapFlags(ctx, p.envir.name);
  if (f?.fight || f?.fight3) state |= AREA_FIGHT;
  if (inSafeZone(p, ctx)) state |= AREA_SAFE;
  if (isInFreePkArea(p, ctx)) state |= AREA_FREEPK;
  return state;
}

/** Emits SM_AREASTATE only when the player's area state changed. */
export function syncAreaState(ctx: GameContext, p: Player): void {
  const next = computeAreaState(p, ctx);
  if (next === p.areaState) return;
  p.areaState = next;
  p.send(makeMessage(SM_AREASTATE, { recog: next }));
}

/** ObjBase.pas:19091-19201 GetNamecolor / GetCharColor evaluated for viewer -> target. */
export function actorNameColorFor(viewer: Creature | null, target: Creature, ctx?: GameContext): number {
  if (!(target instanceof Player)) {
    if (target.master && !target.isPlayer) {
      const idx = Math.max(0, Math.min(SLAVE_COLORS.length - 1, (target as Creature & { slaveExpLevel?: number }).slaveExpLevel ?? 0));
      let color = SLAVE_COLORS[idx] ?? NAME_COLOR_WHITE;
      if ((target as Creature & { crazyMode?: boolean }).crazyMode) color = 0xf9;
      if (target.holySeize) color = 0x7d;
      return color;
    }
    return NAME_COLOR_WHITE;
  }
  const pkCtx = ctx as PkContext | undefined;
  const vPlayer = viewer instanceof Player ? viewer : null;
  const flags = getMapFlags(ctx, target.envir.name);
  const viewerInFreePk = vPlayer ? isInFreePkArea(vPlayer, ctx) : false;
  const targetInFreePk = isInFreePkArea(target, ctx);
  let rel: GuildRelKind = 0;
  if (vPlayer && vPlayer !== target) {
    rel = pkCtx?.guildRelation?.(vPlayer, target) ?? 0;
    if (rel === 0 && pkCtx?.areGuildMates?.(vPlayer, target)) rel = 1;
  }
  // During active castle siege, castle defenders treat each other as ally ($B4) and attackers as war ($45).
  let sameOrAllyGuild = rel === 1 || rel === 3;
  let warGuild = rel === 2;
  if (viewerInFreePk && targetInFreePk && pkCtx?.castleSide && vPlayer) {
    const vSide = pkCtx.castleSide(vPlayer);
    const tSide = pkCtx.castleSide(target);
    if (vSide === 'owner') {
      if (tSide === 'owner' || (rel === 3)) sameOrAllyGuild = true;
      else if (tSide === 'attacker') warGuild = true;
    } else if (vSide === 'attacker') {
      if (rel === 1 || rel === 3) sameOrAllyGuild = true;
      else if (tSide === 'owner') warGuild = true;
    }
  }
  let fight3SameGuild: boolean | null = null;
  if (flags?.fight3 && vPlayer && pkCtx?.guildShowInfo) {
    const vg = pkCtx.guildShowInfo(vPlayer).guildName;
    const tg = pkCtx.guildShowInfo(target).guildName;
    fight3SameGuild = Boolean(vg && tg && vg.toLowerCase() === tg.toLowerCase());
  }
  return computeCharNameColor({
    targetPkPoint: target.pkPoint,
    targetPkFlag: target.pkFlag,
    viewerInFreePk,
    targetInFreePk,
    sameOrAllyGuild,
    warGuild,
    fight3SameGuild,
  });
}

/** M2Share.pas:3197-3210 stock `name\guild[rank]` / `name\(<castle>)guild[rank]` (decision D1). */
export function actorShowNameFor(c: Creature, ctx?: GameContext): string {
  if (!(c instanceof Player)) return c.name;
  const info = (ctx as PkContext | undefined)?.guildShowInfo?.(c);
  if (!info) return c.name;
  return formatShowName(c.name, info.guildName, info.rankName, info.castleName, info.isCastleOwner);
}

function sendViewerTargeted(ctx: GameContext, target: Creature, make: (viewer: Player | null) => ReturnType<typeof makeMessage>): void {
  if (target instanceof Player) target.send(make(target));
  const players = (ctx as PkContext).players;
  if (!players) {
    ctx.sendRef(target, make(null), false);
    return;
  }
  for (const o of players) {
    if (o === target || o.envir !== target.envir) continue;
    if (Math.abs(o.x - target.x) <= VIEW_RANGE && Math.abs(o.y - target.y) <= VIEW_RANGE) o.send(make(o));
  }
}

/** ObjBase.pas:2263 RefNameColor -> SM_CHANGENAMECOLOR per observer. */
export function refNameColor(ctx: GameContext, c: Creature): void {
  sendViewerTargeted(ctx, c, (v) => makeMessage(SM_CHANGENAMECOLOR, { recog: c.id, param: actorNameColorFor(v, c, ctx) }));
}

/** ObjBase.pas:4478 RefShowName -> SM_USERNAME per observer. */
export function refShowName(ctx: GameContext, c: Creature): void {
  const showName = actorShowNameFor(c, ctx);
  sendViewerTargeted(ctx, c, (v) =>
    makeMessage(SM_USERNAME, { recog: c.id, param: actorNameColorFor(v, c, ctx) }, encodeString(showName)),
  );
}

/** ObjBase.pas:10679-10705 CmdChangeAttackMode (Ctrl+H / `@AttackMode [0..4]`). */
export function changeAttackMode(p: Player, explicitMode?: number): void {
  if (explicitMode !== undefined && explicitMode >= HAM_ALL && explicitMode <= HAM_PKATTACK) {
    p.attackMode = explicitMode;
  } else {
    p.attackMode = p.attackMode < HAM_PKATTACK ? p.attackMode + 1 : HAM_ALL;
  }
  const msg = ATTACK_MODE_MESSAGES[p.attackMode] ?? ATTACK_MODE_MESSAGES[HAM_ALL];
  p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id, param: msg.color }, encodeString(msg.text)));
}

/** ObjBase.pas:21258-21328 TBaseObject.IsProtectTarget (safe zones, newbie red-PK shield, 3 s move grace). */
export function isProtectTarget(attacker: Player, target: Player, now: number, ctx?: GameContext): boolean {
  if (inSafeZone(attacker, ctx) || inSafeZone(target, ctx)) return false;
  if (!isInFreePkArea(target, ctx)) {
    const aPk = pkLevel(attacker.pkPoint);
    const tPk = pkLevel(target.pkPoint);
    if (aPk >= 2 && attacker.level > RED_PK_PROTECT_LEVEL && target.level <= RED_PK_PROTECT_LEVEL && tPk < 2) return false;
    if (attacker.level <= RED_PK_PROTECT_LEVEL && aPk < 2 && tPk >= 2 && target.level > RED_PK_PROTECT_LEVEL) return false;
    if (now - attacker.mapMoveTick < MAP_MOVE_PROTECT_MS || now - target.mapMoveTick < MAP_MOVE_PROTECT_MS) return false;
  }
  return true;
}

/** ObjBase.pas:21332-21478 TBaseObject.IsAttackTarget. */
export function isAttackTarget(attacker: Creature, target: Creature | null, ctx?: GameContext): boolean {
  if (!target || target === attacker) return false;
  if (!attacker.isPlayer) {
    const master = attacker.master;
    if (master) {
      let ok = target === master.lastHiter || target === master.expHitter || target === master.target;
      const tt = target.target;
      if (tt && (tt === master || (tt.master === master && !target.isPlayer))) ok = true;
      if (tt === attacker && !target.isPlayer) ok = true;
      if (target.master && (target.master === master.lastHiter || target.master === master.target)) ok = true;
      if (target.master === master || target.holySeize) ok = false;
      if (target.isPlayer && inSafeZone(target, ctx)) ok = false;
      return ok;
    }
    return target.isPlayer || target.master !== null;
  }
  const p = attacker as Player;
  if (!target.isPlayer) return true;
  const t = target as Player;
  const pkCtx = ctx as PkContext | undefined;
  switch (p.attackMode) {
    case HAM_ALL:
      return true;
    case HAM_PEACE:
      return false;
    case HAM_GROUP:
      return !areGroupMates(p, t);
    case HAM_GUILD: {
      const rel = pkCtx?.guildRelation?.(p, t) ?? (pkCtx?.areGuildMates?.(p, t) ? 1 : 0);
      if (rel === 1) return false;
      if (rel === 3 && ((pkCtx?.inGuildWarArea?.(p) ?? false) || isInFreePkArea(p, ctx))) return false;
      return true;
    }
    case HAM_PKATTACK: {
      const aRed = pkLevel(p.pkPoint) >= 2;
      const tRed = pkLevel(t.pkPoint) >= 2;
      return aRed !== tRed;
    }
    default:
      return true;
  }
}

/** ObjBase.pas:21480-21525 TBaseObject.IsProperTarget. */
export function isProperTarget(attacker: Creature, target: Creature | null, now = 0, ctx?: GameContext): target is Creature {
  if (!attacker || !target || attacker.isNpc || target === attacker || target.death || target.ghost || target.isNpc) return false;
  if ((target as { stoneMode?: boolean }).stoneMode || (target as { fixedHideMode?: boolean }).fixedHideMode || (target as { adminMode?: boolean }).adminMode) return false;
  if (attacker.isPlayer && (target as { peaceGuard?: boolean }).peaceGuard) return false;
  if (!isAttackTarget(attacker, target, ctx)) return false;
  if (attacker instanceof Player && target instanceof Player) {
    return isProtectTarget(attacker, target, now, ctx);
  }
  if (attacker instanceof Player && target.master && !target.isPlayer) {
    if (target.master === attacker) return attacker.attackMode === HAM_ALL;
    if (inSafeZone(attacker, ctx) || inSafeZone(target, ctx)) return false;
    return isAttackTarget(attacker, target.master, ctx);
  }
  // A slave owned by a player must obey the owner's protection rules against players.
  if (!attacker.isPlayer && attacker.master instanceof Player && target instanceof Player) {
    return isProtectTarget(attacker.master, target, now, ctx) && isAttackTarget(attacker.master, target, ctx);
  }
  return true;
}

/** ObjBase.pas:24091-24200 TBaseObject.IsProperFriend for heals/buffs. */
export function isProperFriend(c: Creature, target: Creature | null, ctx?: GameContext): target is Creature {
  if (!target || target.death || target.ghost || target.isNpc) return false;
  if (target === c) return true;
  if (!(c instanceof Player)) return (target.master ?? target).isPlayer;
  const owner = target.master ?? target;
  if (!(owner instanceof Player)) return false;
  const pkCtx = ctx as PkContext | undefined;
  switch (c.attackMode) {
    case HAM_ALL:
    case HAM_PEACE:
      return true;
    case HAM_GROUP:
      return owner === c || areGroupMates(c, owner);
    case HAM_GUILD: {
      if (owner === c) return true;
      const rel = pkCtx?.guildRelation?.(c, owner) ?? (pkCtx?.areGuildMates?.(c, owner) ? 1 : 0);
      if (rel === 1) return true;
      if (rel === 3 && ((pkCtx?.inGuildWarArea?.(c) ?? false) || isInFreePkArea(c, ctx))) return true;
      return false;
    }
    case HAM_PKATTACK:
      return (pkLevel(c.pkPoint) >= 2) === (pkLevel(owner.pkPoint) >= 2);
    default:
      return true;
  }
}

/** ObjBase.pas:21220-21234 SetPKFlag: attacking an innocent white/yellow player outside fight/free-PK flags the attacker. */
export function setPkFlag(ctx: GameContext, victim: Player, attacker: Creature, now: number): void {
  const realAttacker = attacker instanceof Player ? attacker : attacker.master instanceof Player ? attacker.master : null;
  if (!realAttacker || realAttacker === victim) return;
  if (pkLevel(realAttacker.pkPoint) >= 2 || pkLevel(victim.pkPoint) >= 2) return;
  const flags = getMapFlags(ctx, victim.envir.name);
  if (flags?.fight || flags?.fight3 || isInFreePkArea(victim, ctx)) return;
  const pkCtx = ctx as PkContext;
  if ((pkCtx.guildRelation?.(realAttacker, victim) ?? 0) === 2) return;
  if (victim.pkFlag) return; // Self-defence: hitting an already-flagged aggressor keeps white name.
  const wasFlagged = realAttacker.pkFlag;
  realAttacker.pkFlag = true;
  realAttacker.pkFlagTick = now;
  if (!wasFlagged) refNameColor(ctx, realAttacker);
}

/** Hooks Player.onStruck and poisonArrives to trigger self-defence PK flag. */
export function onPlayerStruck(ctx: GameContext, victim: Player, attacker: Creature, now: number): void {
  setPkFlag(ctx, victim, attacker, now);
}

/** ObjBase.pas:18868-18895 CheckPKStatus & DecPKPoint on each 250 ms player tick. */
export function pkRun(ctx: GameContext, p: Player, now: number): void {
  syncAreaState(ctx, p);
  if (p.pkFlag && now - p.pkFlagTick > PK_FLAG_MS) {
    p.pkFlag = false;
    refNameColor(ctx, p);
  }
  if (!p.bot) {
    // Not Delphi: one whole PK level (one name colour) per HUMAN_PK_STEP_MS, red -> yellow -> normal.
    if (p.pkPoint <= 0) {
      p.pkDecayTick = now;
    } else if (now - p.pkDecayTick >= HUMAN_PK_STEP_MS) {
      const prevLv = pkLevel(p.pkPoint);
      p.pkPoint = Math.max(0, (prevLv - 1) * PK_PER_MURDER);
      p.pkDecayTick = now;
      if (pkLevel(p.pkPoint) !== prevLv) refNameColor(ctx, p);
    }
    return;
  }
  if (p.pkPoint > 0 && now - p.pkDecayTick >= PK_DECAY_MS) {
    const steps = Math.floor((now - p.pkDecayTick) / PK_DECAY_MS);
    const prevLv = pkLevel(p.pkPoint);
    p.pkPoint = Math.max(0, p.pkPoint - steps);
    p.pkDecayTick += steps * PK_DECAY_MS;
    if (pkLevel(p.pkPoint) !== prevLv) refNameColor(ctx, p);
  } else if (p.pkPoint <= 0) {
    p.pkDecayTick = now;
  }
}

/** ObjBase.pas:2393-2407 MakeWeaponUnlock: strips 1 Luck (btValue[3]) or adds +1 Curse (btValue[4], cap 10). */
export function makeWeaponUnlock(ctx: GameContext, p: Player): boolean {
  const w = p.useItems[U_WEAPON];
  const std = w ? p.stdItem(w.index) : undefined;
  if (!w || !std || itemType(std.stdMode) !== 'weapon') return false;
  const values = w.values ? [...w.values] : new Array<number>(14).fill(0);
  if (values[3] > 0) {
    values[3]--;
  } else if (values[4] < 10) {
    values[4]++;
  } else {
    return false;
  }
  w.values = values;
  sysMessage(p, MSG_WEAPON_CURSED);
  p.recalcAbility();
  p.send(useItemsMessage(p));
  p.send(abilityMessage(p));
  p.send(subAbilityMessage(p));
  return true;
}

/**
 * ObjBase.pas:20884-21145 PKDie: when a player kills another player outside fight / free-PK / guild-war, murder
 * adds +100 PK points, subtracts 500 bodyLuck, and has a 1/5 chance to curse the killer's weapon if victim PKLevel < 1.
 */
export function pkDie(ctx: GameContext, victim: Player, now?: number): void {
  const hiter = victim.lastHiter;
  if (!hiter) return;
  const killer = hiter instanceof Player ? hiter : hiter.master instanceof Player ? hiter.master : null;
  if (!killer || killer === victim) return;
  const flags = getMapFlags(ctx, victim.envir.name);
  if (flags?.fight || flags?.fight3 || isInFreePkArea(victim, ctx)) return;
  const pkCtx = ctx as PkContext;
  if ((pkCtx.guildRelation?.(killer, victim) ?? 0) === 2) return;
  if (victim.pkFlag) {
    sysMessage(killer, MSG_PROTECTED_BY_LAW);
    return;
  }
  const prevLv = pkLevel(killer.pkPoint);
  killer.pkPoint = Math.min(killer.bot ? PK_MAX_POINTS : HUMAN_PK_MAX_POINTS, killer.pkPoint + PK_PER_MURDER);
  // Not Delphi: a human's red / yellow time counts from the last murder (HUMAN_PK_STEP_MS per colour).
  if (!killer.bot && now !== undefined) killer.pkDecayTick = now;
  killer.bodyLuck -= PK_LUCK_PENALTY;
  sysMessage(killer, MSG_MURDER);
  sysMessage(victim, MSG_KILLED_BY(killer.name));
  if (pkLevel(victim.pkPoint) < 1 && ctx.rng.random(5) === 0) makeWeaponUnlock(ctx, killer);
  if (pkLevel(killer.pkPoint) !== prevLv) refNameColor(ctx, killer);
}
