import { describe, expect, it } from 'vitest';
import {
  decodeFlyAxe, decodeGuildHome, decodeGuildMemberList, encodeFlyAxe, encodeGuildHome, encodeGuildMemberList,
  type FlyAxeBody, type GuildHomeBody, type GuildRankEntry,
} from './bodies';
import { ProtocolError } from './codec';

describe('M6 bodies', () => {
  it('round-trips SM_FLYAXE / SM_LIGHTING bodies', () => {
    const body: FlyAxeBody = { targetX: 300, targetY: 615, targetId: 42, magicNum: 3 };
    expect(decodeFlyAxe(encodeFlyAxe(body))).toEqual(body);
  });

  it('round-trips SM_OPENGUILDDLG guild home bodies', () => {
    const home: GuildHomeBody = {
      guildName: '沙巴克霸主',
      isMaster: true,
      notices: ['今晚8点攻城', '集合比奇'],
      warGuilds: ['敌对甲'],
      allyGuilds: ['盟友乙'],
    };
    expect(decodeGuildHome(encodeGuildHome(home))).toEqual(home);
    expect(decodeGuildHome(encodeGuildHome({ guildName: 'G', isMaster: false, notices: [], warGuilds: [], allyGuilds: [] })))
      .toEqual({ guildName: 'G', isMaster: false, notices: [], warGuilds: [], allyGuilds: [] });
  });

  it('round-trips SM_SENDGUILDMEMBERLIST bodies and rejects trailing bytes', () => {
    const ranks: GuildRankEntry[] = [
      { rankNo: 1, rankName: '行会掌门人', members: ['Chief'] },
      { rankNo: 99, rankName: '行会成员', members: ['MemA', 'MemB'] },
    ];
    const encoded = encodeGuildMemberList(ranks);
    expect(decodeGuildMemberList(encoded)).toEqual(ranks);

    const longer = new Uint8Array(encoded.length + 1);
    longer.set(encoded);
    expect(() => decodeGuildMemberList(longer)).toThrow(ProtocolError);
  });
});
