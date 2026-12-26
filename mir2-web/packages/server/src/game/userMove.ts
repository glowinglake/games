// 传送戒指: the @move command (ObjBase.pas:15190-15232 CmdUserMoveXY, GPL-3.0). A worn ring with Shape or AniCount 112
// sets m_boTeleport (ObjBase.pas:3269, 3282); then `@move x y` moves the player on the current map every 10 seconds
// (M2Share.pas:2036 dwUserMoveTime). The other m_boTeleport items (AniCount / Shape 157-160) are not in the GeeM2 data.
import { U_RINGL, U_RINGR } from '@mir2/shared/game/items';
import type { MapFlags } from '@mir2/shared/game/mapInfo';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_SYSMESSAGE } from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import type { SpaceMoveEffect } from './context';
import type { Player } from './player';

/** g_Config.dwUserMoveTime: 10 seconds between two moves. */
export const USER_MOVE_MS = 10_000;
const TELEPORT = 112;
const COLOR_GREEN = makeWord(219, 255);
const COLOR_RED = makeWord(255, 56);

export interface UserMoveHost {
  mapFlags?(mapName: string): MapFlags | undefined;
  spaceMove(p: Player, map: string, x: number | null, y: number | null, now: number, effect?: SpaceMoveEffect): boolean;
}

/** m_boTeleport: a 传送戒指 (Shape or AniCount 112) on either ring slot. */
export function hasTeleportRing(p: Player): boolean {
  return [U_RINGL, U_RINGR].some((i) => {
    const u = p.useItems[i];
    const std = u ? p.stdItem(u.index) : undefined;
    return std !== undefined && (std.shape === TELEPORT || std.aniCount === TELEPORT);
  });
}

function sysMsg(p: Player, text: string, color: number): void {
  p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id, param: color }, encodeString(text)));
}

/** Str_ToInt(s, -1). */
function toInt(s: string): number {
  return /^[+-]?\d+$/.test(s.trim()) ? Number.parseInt(s, 10) : -1;
}

/**
 * CmdUserMoveXY. CanWalkOfItem(x, y, boUserMoveCanDupObj = False, boUserMoveCanOnItem = True) refuses only a cell with a
 * living creature on it (sic: a wall cell or a cell off the map passes; SpaceMove then takes a free cell near it). The
 * viewers see RM_SPACEMOVE_FIRE (SM_SPACEMOVE_HIDE), then SpaceMove(..., 0) shows SM_SPACEMOVE_SHOW.
 */
export function cmdUserMoveXY(host: UserMoveHost, p: Player, sx: string, sy: string, now: number): void {
  if (!hasTeleportRing(p)) {
    sysMsg(p, '您现在还无法使用此功能！！！', COLOR_RED);
    return;
  }
  if (host.mapFlags?.(p.envir.name)?.noPositionMove) {
    sysMsg(p, '此地图禁止使用此命令！！！', COLOR_RED);
    return;
  }
  const x = toInt(sx);
  const y = toInt(sy);
  if (p.envir.objectsAt(x, y).some((o) => !o.ghost && !o.death)) {
    sysMsg(p, `无法移动到地图: ${p.envir.name} X:${sx} Y:${sy}`, COLOR_GREEN);
    return;
  }
  const elapsed = now - p.teleportTick;
  if (elapsed <= USER_MOVE_MS) {
    sysMsg(p, `${USER_MOVE_MS / 1000 - Math.trunc(elapsed / 1000)}秒之后才可以再使用此功能！！！`, COLOR_RED);
    return;
  }
  p.teleportTick = now;
  host.spaceMove(p, p.envir.name, x, y, now, 'ring');
}
