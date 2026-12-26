import { describe, expect, it } from 'vitest';
import { defaultMapFlags, type MapFlags } from '@mir2/shared/game/mapInfo';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { SHOUT_COOLDOWN_MS, SHOUT_RANGE } from '@mir2/shared/game/shop';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import { SM_HEAR, SM_SYSMESSAGE, SM_WHISPER } from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { makeWord } from '@mir2/shared/util/delphi';
import { getChatState, processSayMsg, type ChatHost } from './chat';
import type { Creature } from './creature';
import { Envir } from './envir';
import { Player } from './player';

function setup(flagsByMap: Record<string, Partial<MapFlags>> = {}) {
  const grid = walkGridFromMap(parseMap(buildMapBytes(120, 120)));
  const map0 = new Envir<Creature>('0', grid);
  const map1 = new Envir<Creature>('0137', grid);
  const players: Player[] = [];
  const sent = new Map<string, GameMessage[]>();
  const refs: { from: Creature; m: GameMessage; includeSelf: boolean }[] = [];
  const groupMsgs: { p: Player; text: string }[] = [];
  const guildMsgs: { p: Player; text: string }[] = [];
  const actions: string[] = [];

  const addPlayer = (name: string, envir: Envir<Creature> = map0, x = 10, y = 10, level = 10) => {
    const inbox: GameMessage[] = [];
    sent.set(name, inbox);
    const p = new Player(players.length + 1, { name, account: name, job: 0, sex: 0, hair: 1, level }, envir, x, y, 0, (m) => inbox.push(m));
    envir.add(p);
    players.push(p);
    return p;
  };

  const host: ChatHost = {
    players,
    findPlayer: (name) => players.find((p) => p.name.toLowerCase() === name.toLowerCase()) ?? null,
    sendRef: (from, m, includeSelf = false) => refs.push({ from, m, includeSelf }),
    mapFlags: (name) => (flagsByMap[name] ? { ...defaultMapFlags(), ...flagsByMap[name] } : undefined),
    groupChat: (p, text) => groupMsgs.push({ p, text }),
    guildChat: (p, text) => guildMsgs.push({ p, text }),
    toggleGuildAuthAlly: (p) => actions.push(`authAlly:${p.name}`),
    guildAddMember: (p, who) => actions.push(`add:${p.name}->${who}`),
    guildDelMember: (p, who) => actions.push(`del:${p.name}->${who}`),
    guildMakeAlly: (p) => actions.push(`ally:${p.name}`),
  };

  return { map0, map1, players, sent, refs, groupMsgs, guildMsgs, actions, addPlayer, host };
}

describe('processSayMsg (ObjBase.pas:7188-7700, 8601-8740)', () => {
  it('truncates to 80 GBK bytes, ignores empty messages, and sends normal SM_HEAR via sendRef', () => {
    const { addPlayer, host, refs } = setup();
    const ann = addPlayer('Ann');
    processSayMsg(host, ann, '', 0);
    expect(refs).toEqual([]);

    const longMsg = '中'.repeat(45);
    processSayMsg(host, ann, longMsg, 0);
    expect(refs).toHaveLength(1);
    expect(refs[0].includeSelf).toBe(true);
    expect([refs[0].m.ident, refs[0].m.recog, refs[0].m.param, decodeString(refs[0].m.body)]).toEqual([
      SM_HEAR, ann.id, makeWord(0, 255), `Ann:${'中'.repeat(40)}`,
    ]);
  });

  it('blocks speech on noChat maps and applies 3s / 60s anti-flood muting', () => {
    const { map1, addPlayer, host, sent, refs } = setup({ '0137': { noChat: true } });
    const ann = addPlayer('Ann', map1);
    processSayMsg(host, ann, 'hi', 100);
    expect(refs).toEqual([]);
    expect(sent.get('Ann')!.map((m) => [m.ident, m.param, decodeString(m.body)])).toEqual([
      [SM_SYSMESSAGE, makeWord(255, 56), '禁止聊天'],
    ]);

    const bob = addPlayer('Bob');
    processSayMsg(host, bob, '1', 1000);
    processSayMsg(host, bob, '2', 2000);
    expect(refs).toHaveLength(2);
    // 3rd message within 3000 ms mutes for 60s
    processSayMsg(host, bob, '3', 2500);
    expect(refs).toHaveLength(2);
    expect(decodeString(sent.get('Bob')!.at(-1)!.body)).toBe('1分钟内你将被禁止发言');
    // Still muted
    processSayMsg(host, bob, '4', 60_000);
    expect(decodeString(sent.get('Bob')!.at(-1)!.body)).toBe('禁止聊天');
    // Mute expires at 2500 + 60_000 = 62_500
    processSayMsg(host, bob, '5', 62_500);
    expect(refs).toHaveLength(3);
  });

  it('handles @AllowMsg, @LetShout, @PrvMsg and @Date commands', () => {
    const { addPlayer, host, sent } = setup();
    const ann = addPlayer('Ann');

    processSayMsg(host, ann, '@AllowMsg', 0);
    expect(getChatState(ann).hearWhisper).toBe(false);
    processSayMsg(host, ann, '@AllowMsg', 10);
    expect(getChatState(ann).hearWhisper).toBe(true);

    processSayMsg(host, ann, '@LetShout', 20);
    expect(getChatState(ann).hearShout).toBe(false);

    processSayMsg(host, ann, '@PrvMsg Bob', 30);
    expect(getChatState(ann).whisperBlockList.has('Bob')).toBe(true);
    processSayMsg(host, ann, '@PrvMsg bob', 40);
    expect(getChatState(ann).whisperBlockList.size).toBe(0);

    processSayMsg(host, ann, '@Date', 50);
    const msgs = sent.get('Ann')!;
    expect(msgs.every((m) => m.ident === SM_SYSMESSAGE && m.param === makeWord(219, 255))).toBe(true);
    expect(decodeString(msgs.at(-1)!.body)).toContain('当前日期时间:');
  });

  it('delivers whispers (/target msg) only to target and enforces offline / allow / blocklist', () => {
    const { addPlayer, host, sent } = setup();
    const ann = addPlayer('Ann');
    const bob = addPlayer('Bob');

    processSayMsg(host, ann, '/Missing hi', 0);
    expect(decodeString(sent.get('Ann')!.at(-1)!.body)).toContain('没有在线');

    processSayMsg(host, ann, '/Bob secret', 5000);
    expect(sent.get('Ann')).toHaveLength(1);
    expect(sent.get('Bob')!.map((m) => [m.ident, m.recog, m.param, decodeString(m.body)])).toEqual([
      [SM_WHISPER, ann.id, makeWord(252, 255), 'Ann=> secret'],
    ]);

    processSayMsg(host, bob, '@AllowMsg', 6000);
    processSayMsg(host, ann, '/Bob blocked', 10_000);
    expect(decodeString(sent.get('Ann')!.at(-1)!.body)).toContain('拒绝私聊');

    processSayMsg(host, bob, '@AllowMsg', 11_000);
    processSayMsg(host, bob, '@PrvMsg Ann', 12_000);
    processSayMsg(host, ann, '/Bob blocked2', 15_000);
    expect(decodeString(sent.get('Ann')!.at(-1)!.body)).toContain('拒绝私聊');
  });

  it('dispatches !! group chat, !~ guild chat and M6 @-commands', () => {
    const { addPlayer, host, groupMsgs, guildMsgs, actions, refs } = setup();
    const ann = addPlayer('Ann');

    processSayMsg(host, ann, '!!party time', 0);
    expect(groupMsgs).toEqual([{ p: ann, text: 'party time' }]);

    processSayMsg(host, ann, '!~guild msg', 5000);
    expect(guildMsgs).toEqual([{ p: ann, text: 'guild msg' }]);
    expect(refs).toEqual([]);

    processSayMsg(host, ann, '@AttackMode', 6000);
    expect(ann.attackMode).toBe(1);
    // @Rest (Ctrl+A) switches the slaves between rest and attack, only with slaves.
    processSayMsg(host, ann, '@Rest', 6010);
    expect(ann.slaveRelax).toBe(false);
    ann.slaves.push(ann);
    processSayMsg(host, ann, '@Rest', 6020);
    expect(ann.slaveRelax).toBe(true);
    processSayMsg(host, ann, '@rest', 6030);
    expect(ann.slaveRelax).toBe(false);
    ann.slaves.length = 0;
    processSayMsg(host, ann, '@允许交易', 6100);
    expect(ann.allowDeal).toBe(false);
    processSayMsg(host, ann, '@允许加入门派', 6200);
    expect(ann.allowGuild).toBe(true);
    processSayMsg(host, ann, '@拒绝行会聊天', 6300);
    expect(ann.banGuildChat).toBe(false);
    processSayMsg(host, ann, '@允许行会聊天', 6400);
    expect(ann.banGuildChat).toBe(true);
    processSayMsg(host, ann, '@允许联盟', 6500);
    processSayMsg(host, ann, '@加入门派 Bob', 6600);
    processSayMsg(host, ann, '@退出门派', 6700);
    processSayMsg(host, ann, '@联盟', 6800);
    expect(actions).toEqual(['authAlly:Ann', 'add:Ann->Bob', 'del:Ann->Ann', 'ally:Ann']);
  });

  it('handles ! shout: quiz map, min level 8, 10s cooldown, range 50 and hearShout filter', () => {
    const { map0, map1, addPlayer, host, sent } = setup({ '0137': { quiz: true } });
    const low = addPlayer('Low', map0, 10, 10, 7);
    const ann = addPlayer('Ann', map0, 10, 10, 8);
    const near = addPlayer('Near', map0, 10 + SHOUT_RANGE - 1, 10, 1);
    const edge = addPlayer('Edge', map0, 10 + SHOUT_RANGE, 10, 1);
    const muted = addPlayer('Muted', map0, 12, 10, 1);
    const quizPlayer = addPlayer('Quiz', map1, 10, 10, 10);

    processSayMsg(host, muted, '@LetShout', 0);
    processSayMsg(host, quizPlayer, '!test', 0);
    expect(sent.get('Quiz')!.some((m) => m.ident === SM_HEAR)).toBe(false);

    processSayMsg(host, low, '!too low', 0);
    expect(sent.get('Near')).toEqual([]);
    expect(decodeString(sent.get('Low')![0].body)).toContain('8级以上');

    processSayMsg(host, ann, '!sell sword', 1000);
    expect(sent.get('Ann')!.map((m) => [m.ident, m.recog, m.param, decodeString(m.body)])).toEqual([
      [SM_HEAR, 0, makeWord(0, 151), '(!)Ann: sell sword'],
    ]);
    expect(sent.get('Near')).toHaveLength(1);
    expect(sent.get('Edge')).toEqual([]);
    expect(sent.get('Muted')!.some((m) => m.ident === SM_HEAR)).toBe(false);
    expect(sent.get('Quiz')!.some((m) => m.ident === SM_HEAR)).toBe(false);

    // Cooldown (< 10_000 ms)
    processSayMsg(host, ann, '!again', 1000 + SHOUT_COOLDOWN_MS - 1);
    expect(sent.get('Ann')!.at(-1)!.ident).toBe(SM_SYSMESSAGE);
    processSayMsg(host, ann, '!ok', 1000 + SHOUT_COOLDOWN_MS);
    expect(decodeString(sent.get('Ann')!.at(-1)!.body)).toBe('(!)Ann: ok');
  });
});
