// Party / group management: TPlayObject group handlers (M2Server/ObjBase.pas:17522-17660, 18936-18975,
// 20494-20508, 21042-21045, 21636-21679, 24048-24053, GPL-3.0).
import { GROUP_MAX } from '@mir2/shared/game/shop';
import { makeMessage } from '@mir2/shared/protocol/codec';
import {
  SM_CREATEGROUP_FAIL, SM_CREATEGROUP_OK, SM_GROUPADDMEM_FAIL, SM_GROUPADDMEM_OK, SM_GROUPCANCEL, SM_GROUPDELMEM_FAIL,
  SM_GROUPDELMEM_OK, SM_GROUPMEMBERS, SM_GROUPMODECHANGED, SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { encodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import type { Player } from './player';

/** M2Share.pas:1846-1855 default palette color pairs (fg, bg). */
const COLOR_GREEN = makeWord(219, 255);
const COLOR_RED = makeWord(255, 56);
const COLOR_GROUP = makeWord(196, 255);

export interface Group {
  readonly owner: Player;
  readonly members: readonly Player[];
}

interface MutableGroup {
  owner: Player;
  members: Player[];
}

export type FindPlayer = (name: string) => Player | null;

const allowGroupMap = new WeakMap<Player, boolean>();
const groupMap = new WeakMap<Player, MutableGroup>();

export function setAllowGroup(p: Player, allow: boolean): void {
  allowGroupMap.set(p, allow);
}

/** Delphi m_boAllowGroup defaults to False (ObjBase.pas:1270). */
export function getAllowGroup(p: Player): boolean {
  return allowGroupMap.get(p) ?? false;
}

export function groupOf(p: Player): Group | null {
  return groupMap.get(p) ?? null;
}

export function areGroupMates(a: Player, b: Player): boolean {
  const ga = groupMap.get(a);
  return ga !== undefined && ga === groupMap.get(b);
}

/** Silent teardown for tests/cleanup without emitting group messages. */
export function resetGroupState(p: Player): void {
  allowGroupMap.delete(p);
  const g = groupMap.get(p);
  if (!g) return;
  groupMap.delete(p);
  if (g.owner === p) {
    for (const m of g.members) groupMap.delete(m);
    g.members.length = 0;
  } else {
    const idx = g.members.indexOf(p);
    if (idx >= 0) g.members.splice(idx, 1);
    if (g.members.length <= 1) {
      for (const m of g.members) groupMap.delete(m);
      g.members.length = 0;
    }
  }
}

function sendSys(p: Player, text: string, color: number): void {
  p.send(makeMessage(SM_SYSMESSAGE, { recog: p.id, param: color }, encodeString(text)));
}

function broadcastSys(members: readonly Player[], text: string, color: number): void {
  for (const m of members) sendSys(m, text, color);
}

/** ObjBase.pas:21662-21679 TPlayObject.SendGroupMembers. */
function broadcastGroupMembers(g: MutableGroup): void {
  const body = encodeString(g.members.map((m) => m.name).join('/'));
  const msg = makeMessage(SM_GROUPMEMBERS, {}, body);
  for (const m of g.members) m.send(msg);
}

/** ObjBase.pas:21647-21660 TPlayObject.CancelGroup (dissolve when <= 1 remain or owner leaves). */
function dissolveGroup(g: MutableGroup): void {
  broadcastSys(g.members, '你的小组已解散', COLOR_GREEN);
  const cancel = makeMessage(SM_GROUPCANCEL);
  for (const m of g.members) {
    groupMap.delete(m);
    m.send(cancel);
  }
  g.members.length = 0;
}

/** ObjBase.pas:18936-18965 TBaseObject.DelMember / 21636-21644 LeaveGroup. */
function removeMember(g: MutableGroup, target: Player): void {
  if (target === g.owner) {
    dissolveGroup(g);
    return;
  }
  broadcastSys(g.members, `${target.name} 已退出小组`, COLOR_GREEN);
  groupMap.delete(target);
  const idx = g.members.indexOf(target);
  if (idx >= 0) g.members.splice(idx, 1);
  target.send(makeMessage(SM_GROUPCANCEL));
  if (g.members.length <= 1) dissolveGroup(g);
  else broadcastGroupMembers(g);
}

/** ObjBase.pas:4777-4783 CM_GROUPMODE + 17522-17540 ClientGroupClose. */
export function clientGroupMode(p: Player, allow: boolean): void {
  if (allow) {
    setAllowGroup(p, true);
  } else {
    const g = groupMap.get(p);
    if (!g) {
      setAllowGroup(p, false);
    } else if (g.owner !== p) {
      removeMember(g, p);
      setAllowGroup(p, false);
    } else {
      sendSys(p, '小组组长不能直接关闭组队。', COLOR_RED);
    }
  }
  p.send(makeMessage(SM_GROUPMODECHANGED, { param: getAllowGroup(p) ? 1 : 0 }));
}

/** ObjBase.pas:17542-17577 TPlayObject.ClientCreateGroup. */
export function clientCreateGroup(findPlayer: FindPlayer, p: Player, targetName: string): void {
  if (groupMap.has(p)) {
    p.send(makeMessage(SM_CREATEGROUP_FAIL, { recog: -1 }));
    return;
  }
  const target = findPlayer(targetName.trim());
  if (!target || target === p || target.death || target.ghost) {
    p.send(makeMessage(SM_CREATEGROUP_FAIL, { recog: -2 }));
    return;
  }
  if (groupMap.has(target)) {
    p.send(makeMessage(SM_CREATEGROUP_FAIL, { recog: -3 }));
    return;
  }
  if (!getAllowGroup(target)) {
    p.send(makeMessage(SM_CREATEGROUP_FAIL, { recog: -4 }));
    return;
  }
  const g: MutableGroup = { owner: p, members: [p, target] };
  groupMap.set(p, g);
  groupMap.set(target, g);
  setAllowGroup(p, true);
  p.send(makeMessage(SM_CREATEGROUP_OK));
  broadcastGroupMembers(g);
  broadcastSys(g.members, `${target.name} 已加入小组`, COLOR_GREEN);
}

/** ObjBase.pas:17579-17618 TPlayObject.ClientAddGroupMember. */
export function clientAddGroupMember(findPlayer: FindPlayer, p: Player, targetName: string): void {
  const g = groupMap.get(p);
  if (!g || g.owner !== p) {
    p.send(makeMessage(SM_GROUPADDMEM_FAIL, { recog: -1 }));
    return;
  }
  if (g.members.length >= GROUP_MAX) {
    p.send(makeMessage(SM_GROUPADDMEM_FAIL, { recog: -5 }));
    return;
  }
  const target = findPlayer(targetName.trim());
  if (!target || target === p || target.death || target.ghost) {
    p.send(makeMessage(SM_GROUPADDMEM_FAIL, { recog: -2 }));
    return;
  }
  if (groupMap.has(target)) {
    p.send(makeMessage(SM_GROUPADDMEM_FAIL, { recog: -3 }));
    return;
  }
  if (!getAllowGroup(target)) {
    p.send(makeMessage(SM_GROUPADDMEM_FAIL, { recog: -4 }));
    return;
  }
  g.members.push(target);
  groupMap.set(target, g);
  p.send(makeMessage(SM_GROUPADDMEM_OK));
  broadcastGroupMembers(g);
  broadcastSys(g.members, `${target.name} 已加入小组`, COLOR_GREEN);
}

/** ObjBase.pas:17620-17645 TPlayObject.ClientDelGroupMember. */
export function clientDelGroupMember(findPlayer: FindPlayer, p: Player, targetName: string): void {
  const g = groupMap.get(p);
  if (!g || g.owner !== p) {
    p.send(makeMessage(SM_GROUPDELMEM_FAIL, { recog: -1 }));
    return;
  }
  const target = findPlayer(targetName.trim());
  if (!target) {
    p.send(makeMessage(SM_GROUPDELMEM_FAIL, { recog: -2 }));
    return;
  }
  if (!g.members.includes(target)) {
    p.send(makeMessage(SM_GROUPDELMEM_FAIL, { recog: -3 }));
    return;
  }
  removeMember(g, target);
  p.send(makeMessage(SM_GROUPDELMEM_OK, {}, encodeString(target.name)));
}

/** ObjBase.pas:15470, 21042 leave group on death or logout. */
export function leaveGroup(p: Player): void {
  const g = groupMap.get(p);
  if (!g) return;
  removeMember(g, p);
}

/** ObjBase.pas:20494-20508 TBaseObject.SendGroupText. */
export function sendGroupText(p: Player, text: string): void {
  const g = groupMap.get(p);
  if (!g) return;
  const msg = makeMessage(SM_SYSMESSAGE, { recog: p.id, param: COLOR_GROUP }, encodeString(`#${p.name}: ${text}`));
  for (const m of g.members) m.send(msg);
}
