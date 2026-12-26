import { describe, expect, it } from 'vitest';
import { GROUP_MAX } from '@mir2/shared/game/shop';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_CREATEGROUP_FAIL, SM_CREATEGROUP_OK, SM_GROUPADDMEM_FAIL, SM_GROUPADDMEM_OK, SM_GROUPCANCEL, SM_GROUPDELMEM_FAIL,
  SM_GROUPDELMEM_OK, SM_GROUPMEMBERS, SM_GROUPMODECHANGED, SM_SYSMESSAGE,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import type { Creature } from './creature';
import { Envir } from './envir';
import {
  areGroupMates, clientAddGroupMember, clientCreateGroup, clientDelGroupMember, clientGroupMode, getAllowGroup,
  groupOf, leaveGroup, resetGroupState, sendGroupText, setAllowGroup,
} from './group';
import { Player } from './player';

function makePlayers(names: string[]) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const inboxes = new Map<string, GameMessage[]>();
  const players = names.map((name, i) => {
    const sent: GameMessage[] = [];
    inboxes.set(name, sent);
    const p = new Player(i + 1, { name, account: name, job: 0, sex: 0, hair: 1, level: 1 }, envir, 10 + i, 10, 0, (m) => sent.push(m));
    envir.add(p);
    return p;
  });
  const find = (name: string): Player | null => players.find((p) => p.name.toLowerCase() === name.toLowerCase()) ?? null;
  return { envir, players, inboxes, find };
}

describe('group management (ObjBase.pas:17522-17645, 18936-18965, 21636-21679)', () => {
  it('toggles allowGroup mode, leaves when non-owner turns off, refuses owner turning off', () => {
    const { players: [ann, bob], inboxes, find } = makePlayers(['Ann', 'Bob']);
    expect(getAllowGroup(ann)).toBe(false);

    clientGroupMode(bob, true);
    expect(getAllowGroup(bob)).toBe(true);
    expect(inboxes.get('Bob')!.map((m) => [m.ident, m.param])).toEqual([[SM_GROUPMODECHANGED, 1]]);

    clientCreateGroup(find, ann, 'Bob');
    expect(getAllowGroup(ann)).toBe(true);
    inboxes.get('Ann')!.length = 0;
    inboxes.get('Bob')!.length = 0;

    // Owner cannot close directly.
    clientGroupMode(ann, false);
    expect(getAllowGroup(ann)).toBe(true);
    expect(groupOf(ann)).not.toBeNull();
    expect(inboxes.get('Ann')!.map((m) => m.ident)).toEqual([SM_SYSMESSAGE, SM_GROUPMODECHANGED]);
    expect(decodeString(inboxes.get('Ann')![0].body)).toBe('小组组长不能直接关闭组队。');
    expect(inboxes.get('Ann')![1].param).toBe(1);

    // Re-create with 3 members so non-owner Bob turning off leaves cleanly without dissolving.
    resetGroupState(ann);
    resetGroupState(bob);
    const { players: [a, b, c], inboxes: box3, find: find3 } = makePlayers(['Ann', 'Bob', 'Cat']);
    clientGroupMode(b, true);
    clientGroupMode(c, true);
    clientCreateGroup(find3, a, 'Bob');
    clientAddGroupMember(find3, a, 'Cat');
    box3.get('Ann')!.length = 0;
    box3.get('Bob')!.length = 0;
    box3.get('Cat')!.length = 0;

    clientGroupMode(b, false);
    expect(getAllowGroup(b)).toBe(false);
    expect(groupOf(b)).toBeNull();
    expect(groupOf(a)!.members).toEqual([a, c]);
    expect(box3.get('Bob')!.map((m) => m.ident)).toEqual([SM_SYSMESSAGE, SM_GROUPCANCEL, SM_GROUPMODECHANGED]);
    expect(box3.get('Bob')!.at(-1)!.param).toBe(0);
    expect(box3.get('Ann')!.filter((m) => m.ident === SM_GROUPMEMBERS).map((m) => decodeString(m.body))).toEqual(['Ann/Cat']);
  });

  it('validates createGroup error codes -1..-4 and broadcasts members + green sysmsg', () => {
    const { players: [ann, bob, cat, dave], inboxes, find } = makePlayers(['Ann', 'Bob', 'Cat', 'Dave']);

    // -2: offline, self, dead, ghost
    clientCreateGroup(find, ann, 'Ghost');
    clientCreateGroup(find, ann, 'Ann');
    bob.death = true;
    clientCreateGroup(find, ann, 'Bob');
    bob.death = false;
    bob.ghost = true;
    clientCreateGroup(find, ann, 'Bob');
    bob.ghost = false;
    expect(inboxes.get('Ann')!.map((m) => [m.ident, m.recog])).toEqual([
      [SM_CREATEGROUP_FAIL, -2], [SM_CREATEGROUP_FAIL, -2], [SM_CREATEGROUP_FAIL, -2], [SM_CREATEGROUP_FAIL, -2],
    ]);

    // -4: target !allowGroup
    inboxes.get('Ann')!.length = 0;
    clientCreateGroup(find, ann, 'Bob');
    expect(inboxes.get('Ann')!.map((m) => [m.ident, m.recog])).toEqual([[SM_CREATEGROUP_FAIL, -4]]);

    // Create ok
    inboxes.get('Ann')!.length = 0;
    setAllowGroup(bob, true);
    clientCreateGroup(find, ann, 'Bob');
    expect(areGroupMates(ann, bob)).toBe(true);
    expect(areGroupMates(ann, cat)).toBe(false);
    expect(groupOf(ann)?.owner).toBe(ann);
    expect(inboxes.get('Ann')!.map((m) => m.ident)).toEqual([SM_CREATEGROUP_OK, SM_GROUPMEMBERS, SM_SYSMESSAGE]);
    expect(decodeString(inboxes.get('Ann')![1].body)).toBe('Ann/Bob');
    expect(inboxes.get('Ann')![2].param).toBe(makeWord(219, 255));
    expect(decodeString(inboxes.get('Ann')![2].body)).toBe('Bob 已加入小组');
    expect(inboxes.get('Bob')!.map((m) => m.ident)).toEqual([SM_GROUPMEMBERS, SM_SYSMESSAGE]);

    // -1: caller already in group
    inboxes.get('Ann')!.length = 0;
    setAllowGroup(cat, true);
    clientCreateGroup(find, ann, 'Cat');
    expect(inboxes.get('Ann')!.map((m) => [m.ident, m.recog])).toEqual([[SM_CREATEGROUP_FAIL, -1]]);

    // -3: target already in group
    setAllowGroup(dave, true);
    clientCreateGroup(find, dave, 'Bob');
    expect(inboxes.get('Dave')!.map((m) => [m.ident, m.recog])).toEqual([[SM_CREATEGROUP_FAIL, -3]]);
  });

  it('handles addGroupMember (-1..-5) up to GROUP_MAX = 11', () => {
    const names = Array.from({ length: GROUP_MAX + 2 }, (_, i) => `P${i}`);
    const { players, inboxes, find } = makePlayers(names);
    for (const p of players) setAllowGroup(p, true);

    // Not in group -> -1
    clientAddGroupMember(find, players[0], 'P1');
    expect(inboxes.get('P0')!.map((m) => [m.ident, m.recog])).toEqual([[SM_GROUPADDMEM_FAIL, -1]]);

    clientCreateGroup(find, players[0], 'P1');
    // Non-owner add -> -1
    clientAddGroupMember(find, players[1], 'P2');
    expect(inboxes.get('P1')!.some((m) => m.ident === SM_GROUPADDMEM_FAIL && m.recog === -1)).toBe(true);

    // Bad target (-2), already in group (-3), disallow (-4)
    setAllowGroup(players[2], false);
    inboxes.get('P0')!.length = 0;
    clientAddGroupMember(find, players[0], 'Nobody');
    clientAddGroupMember(find, players[0], 'P1');
    clientAddGroupMember(find, players[0], 'P2');
    expect(inboxes.get('P0')!.map((m) => [m.ident, m.recog])).toEqual([
      [SM_GROUPADDMEM_FAIL, -2], [SM_GROUPADDMEM_FAIL, -3], [SM_GROUPADDMEM_FAIL, -4],
    ]);

    // Fill up to GROUP_MAX (11 total)
    setAllowGroup(players[2], true);
    for (let i = 2; i < GROUP_MAX; i++) {
      inboxes.get('P0')!.length = 0;
      clientAddGroupMember(find, players[0], `P${i}`);
      expect(inboxes.get('P0')![0].ident).toBe(SM_GROUPADDMEM_OK);
    }
    expect(groupOf(players[0])!.members).toHaveLength(GROUP_MAX);

    // 12th member rejected with -5
    inboxes.get('P0')!.length = 0;
    clientAddGroupMember(find, players[0], `P${GROUP_MAX}`);
    expect(inboxes.get('P0')!.map((m) => [m.ident, m.recog])).toEqual([[SM_GROUPADDMEM_FAIL, -5]]);
  });

  it('handles delGroupMember (-1..-3), dissolving when <= 1 remains or when owner is removed', () => {
    const { players: [ann, bob, cat, dave], inboxes, find } = makePlayers(['Ann', 'Bob', 'Cat', 'Dave']);
    for (const p of [bob, cat, dave]) setAllowGroup(p, true);
    clientCreateGroup(find, ann, 'Bob');
    clientAddGroupMember(find, ann, 'Cat');

    // Non-owner (-1), offline (-2), not in group (-3)
    clientDelGroupMember(find, bob, 'Cat');
    expect(inboxes.get('Bob')!.at(-1)).toMatchObject({ ident: SM_GROUPDELMEM_FAIL, recog: -1 });
    clientDelGroupMember(find, ann, 'Offline');
    clientDelGroupMember(find, ann, 'Dave');
    expect(inboxes.get('Ann')!.slice(-2).map((m) => [m.ident, m.recog])).toEqual([
      [SM_GROUPDELMEM_FAIL, -2], [SM_GROUPDELMEM_FAIL, -3],
    ]);

    // Remove Cat -> 2 remain (Ann, Bob)
    inboxes.get('Ann')!.length = 0;
    inboxes.get('Bob')!.length = 0;
    inboxes.get('Cat')!.length = 0;
    clientDelGroupMember(find, ann, 'Cat');
    expect(groupOf(cat)).toBeNull();
    expect(groupOf(ann)!.members).toEqual([ann, bob]);
    expect(inboxes.get('Cat')!.map((m) => m.ident)).toEqual([SM_SYSMESSAGE, SM_GROUPCANCEL]);
    expect(inboxes.get('Ann')!.some((m) => m.ident === SM_GROUPDELMEM_OK && decodeString(m.body) === 'Cat')).toBe(true);
    expect(inboxes.get('Bob')!.filter((m) => m.ident === SM_GROUPMEMBERS).map((m) => decodeString(m.body))).toEqual(['Ann/Bob']);

    // Remove Bob -> <= 1 remains, dissolves
    inboxes.get('Ann')!.length = 0;
    inboxes.get('Bob')!.length = 0;
    clientDelGroupMember(find, ann, 'Bob');
    expect(groupOf(ann)).toBeNull();
    expect(groupOf(bob)).toBeNull();
    expect(inboxes.get('Ann')!.some((m) => m.ident === SM_GROUPCANCEL)).toBe(true);
    expect(inboxes.get('Ann')!.some((m) => m.ident === SM_SYSMESSAGE && decodeString(m.body) === '你的小组已解散')).toBe(true);

    // Removing owner dissolves entire group
    clientCreateGroup(find, ann, 'Bob');
    clientAddGroupMember(find, ann, 'Cat');
    inboxes.get('Ann')!.length = 0;
    inboxes.get('Bob')!.length = 0;
    inboxes.get('Cat')!.length = 0;
    clientDelGroupMember(find, ann, 'Ann');
    expect([groupOf(ann), groupOf(bob), groupOf(cat)]).toEqual([null, null, null]);
    expect(inboxes.get('Bob')!.some((m) => m.ident === SM_GROUPCANCEL)).toBe(true);
    expect(inboxes.get('Cat')!.some((m) => m.ident === SM_GROUPCANCEL)).toBe(true);
  });

  it('leaveGroup removes member or dissolves on owner leave; sendGroupText sends #name: text with 196/255', () => {
    const { players: [ann, bob, cat], inboxes, find } = makePlayers(['Ann', 'Bob', 'Cat']);
    setAllowGroup(bob, true);
    setAllowGroup(cat, true);

    // Not in group -> sendGroupText does nothing
    sendGroupText(ann, 'nobody');
    expect(inboxes.get('Ann')).toEqual([]);

    clientCreateGroup(find, ann, 'Bob');
    clientAddGroupMember(find, ann, 'Cat');
    inboxes.get('Ann')!.length = 0;
    inboxes.get('Bob')!.length = 0;
    inboxes.get('Cat')!.length = 0;

    sendGroupText(bob, 'hi team');
    for (const name of ['Ann', 'Bob', 'Cat']) {
      const m = inboxes.get(name)![0];
      expect([m.ident, m.recog, m.param, decodeString(m.body)]).toEqual([
        SM_SYSMESSAGE, bob.id, makeWord(196, 255), '#Bob: hi team',
      ]);
    }

    leaveGroup(ann);
    expect([groupOf(ann), groupOf(bob), groupOf(cat)]).toEqual([null, null, null]);
  });
});
