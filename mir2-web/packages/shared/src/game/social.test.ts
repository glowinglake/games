import { describe, expect, it } from 'vitest';
import { recalcAbility, U_WEAPON, type StdItem } from './items';
import {
  castleDoorBlockedOffsets, computeCharNameColor, encodeRankEditText, formatShowName, isValidGuildName,
  NAME_COLOR_ALLY_GUILD, NAME_COLOR_FREEPK, NAME_COLOR_PK1, NAME_COLOR_PK2, NAME_COLOR_PK_FLAG, NAME_COLOR_WAR_GUILD,
  NAME_COLOR_WHITE, parseAndValidateRankEdit, pkLevel, splitShowName,
} from './social';

describe('guild name & rank edit rules', () => {
  it('validates guild names per M2Share limits and forbidden characters', () => {
    expect(isValidGuildName('沙巴克盟')).toBe(true);
    expect(isValidGuildName('Warriors01')).toBe(true);
    expect(isValidGuildName('')).toBe(false);
    expect(isValidGuildName('bad name')).toBe(false);
    expect(isValidGuildName('a/b')).toBe(false);
    expect(isValidGuildName('一二三四五六七八九')).toBe(false); // 18 GBK bytes > 16
  });

  it('parses & validates rank edits with exact Delphi error codes', () => {
    const oldRanks = [
      { rankNo: 1, rankName: '行会掌门人', members: ['Chief'] },
      { rankNo: 99, rankName: '行会成员', members: ['MemA', 'MemB'] },
    ];
    const online = () => true;

    expect(parseAndValidateRankEdit(encodeRankEditText(oldRanks), oldRanks, online)).toEqual({ ok: false, code: -1 });
    expect(parseAndValidateRankEdit('#2 <副掌门>\nChief MemA MemB', oldRanks, online)).toEqual({ ok: false, code: -2 });
    expect(parseAndValidateRankEdit('#1 <>\nChief MemA MemB', oldRanks, online)).toEqual({ ok: false, code: -3 });
    expect(parseAndValidateRankEdit('#1 <掌门>\nChief MemA MemB', oldRanks, online)).toEqual({ ok: false, code: -4 });
    expect(parseAndValidateRankEdit('#1 <掌门>\nChief', oldRanks, () => false)).toEqual({ ok: false, code: -5 });
    expect(parseAndValidateRankEdit('#1 <掌门>\nChief\n#99 <成员>\nMemA', oldRanks, online)).toEqual({ ok: false, code: -6 });
    expect(parseAndValidateRankEdit('#1 <掌门>\nChief\n#1 <重复>\nMemA MemB', oldRanks, online)).toEqual({ ok: false, code: -7 });

    const promoted = parseAndValidateRankEdit('#1 <掌门>\nChief\n#10 <堂主>\nMemA\n#99 <成员>\nMemB', oldRanks, online);
    expect(promoted).toEqual({
      ok: true,
      ranks: [
        { rankNo: 1, rankName: '掌门', members: ['Chief'] },
        { rankNo: 10, rankName: '堂主', members: ['MemA'] },
        { rankNo: 99, rankName: '成员', members: ['MemB'] },
      ],
    });
  });
});

describe('PK, name colour, show name and castle door offsets', () => {
  it('computes PK level and name colours matching GetCharColor', () => {
    expect([pkLevel(0), pkLevel(99), pkLevel(100), pkLevel(200)]).toEqual([0, 0, 1, 2]);
    expect(computeCharNameColor({ targetPkPoint: 200, targetPkFlag: false, viewerInFreePk: true, targetInFreePk: true, sameOrAllyGuild: true, warGuild: false })).toBe(NAME_COLOR_PK2);
    expect(computeCharNameColor({ targetPkPoint: 100, targetPkFlag: false, viewerInFreePk: false, targetInFreePk: false, sameOrAllyGuild: false, warGuild: false })).toBe(NAME_COLOR_PK1);
    expect(computeCharNameColor({ targetPkPoint: 0, targetPkFlag: true, viewerInFreePk: false, targetInFreePk: false, sameOrAllyGuild: false, warGuild: false })).toBe(NAME_COLOR_PK_FLAG);
    expect(computeCharNameColor({ targetPkPoint: 0, targetPkFlag: false, viewerInFreePk: false, targetInFreePk: false, sameOrAllyGuild: true, warGuild: false })).toBe(NAME_COLOR_ALLY_GUILD);
    expect(computeCharNameColor({ targetPkPoint: 0, targetPkFlag: false, viewerInFreePk: false, targetInFreePk: false, sameOrAllyGuild: false, warGuild: true })).toBe(NAME_COLOR_WAR_GUILD);
    expect(computeCharNameColor({ targetPkPoint: 0, targetPkFlag: false, viewerInFreePk: true, targetInFreePk: true, sameOrAllyGuild: false, warGuild: false })).toBe(NAME_COLOR_FREEPK);
    expect(computeCharNameColor({ targetPkPoint: 0, targetPkFlag: false, viewerInFreePk: false, targetInFreePk: false, sameOrAllyGuild: false, warGuild: false })).toBe(NAME_COLOR_WHITE);
  });

  it('formats and splits guild/castle overhead names', () => {
    const owned = formatShowName('Hero', 'KingGuild', '行会掌门人', '沙巴克', true);
    expect(owned).toBe('Hero\\(沙巴克)KingGuild[行会掌门人]');
    expect(splitShowName(owned)).toEqual({ name: 'Hero', desc: '(沙巴克)KingGuild[行会掌门人]' });
    expect(splitShowName('Solo')).toEqual({ name: 'Solo', desc: '' });
  });

  it('returns closed/open/broken castle door blocked cell footprints', () => {
    expect(castleDoorBlockedOffsets('closed').length).toBe(9);
    expect(castleDoorBlockedOffsets('open')).toEqual([[0, -2], [1, -1], [1, -2]]);
    expect(castleDoorBlockedOffsets('broken')).toEqual([]);
  });

  it('adds weapon luck[3] and curse[4] values inside recalcAbility', () => {
    const sword: StdItem = {
      index: 1, name: '裁决之杖', stdMode: 5, shape: 0, weight: 80, aniCount: 0,
      source: 0, reserved: 0, looks: 1, duraMax: 32000,
      ac: 0, ac2: 0, mac: 0, mac2: 0, dc: 0, dc2: 30, mc: 0, mc2: 0, sc: 0, sc2: 0,
      need: 0, needLevel: 30, price: 1000,
    };
    const worn = new Array(13).fill(null);
    const values = new Array(14).fill(0);
    values[3] = 5;
    values[4] = 2;
    worn[U_WEAPON] = { std: sword, dura: 10000, values };
    expect(recalcAbility(0, 30, worn, 0).luck).toBe(3);
  });
});
