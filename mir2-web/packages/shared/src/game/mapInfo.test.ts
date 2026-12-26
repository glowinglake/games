import { describe, expect, it } from 'vitest';
import {
  gateKey, parseMapInfo, parseMerchantTxt, parseMiniMapTxt, parseNpcsTxt, parseUnbindList,
} from './mapInfo';

describe('mapInfo parsers', () => {
  it('parses MapInfo headers, flags and gates', () => {
    const info = parseMapInfo([
      '; comment',
      '[0 比奇省 0]',
      '[0137 竞技之地 0] NODRUG QUIZ NOCHAT',
      '[01142|0114 高级武士之家 0] NORECALL NORECONNECT(0114)',
      '0 282,635 -> 0132 13,14 ; 边界书店',
      '0132 14,15 -> 0 283,634',
    ].join('\n'));

    expect(info.maps.get('0')?.flags.safe).toBe(false);
    expect(info.maps.get('0137')?.flags).toMatchObject({ noDrug: true, quiz: true, noChat: true });
    expect(info.maps.get('01142')).toMatchObject({
      fileId: '0114',
      flags: { noRecall: true, noReconnectMap: '0114' },
    });
    expect(info.gates.get(gateKey('0', 282, 635))).toEqual({
      srcMap: '0', sx: 282, sy: 635, dstMap: '0132', dx: 13, dy: 14,
    });
    expect(info.gates.get(gateKey('0132', 14, 15))).toEqual({
      srcMap: '0132', sx: 14, sy: 15, dstMap: '0', dx: 283, dy: 634,
    });
  });

  it('parses Merchant.txt (with quoted names or omitted isCastle) and Npcs.txt', () => {
    const merchants = parseMerchantTxt([
      '; script map x y name flag appr castle',
      '2Twe 0 297 612 "铁匠铺 老板" 0 0 0',
      '6Twh 0140 8 9 仓库保管员 0 9',
    ].join('\n'));
    expect(merchants).toEqual([
      { script: '2Twe', map: '0', x: 297, y: 612, name: '铁匠铺 老板', flag: 0, appr: 0, isCastle: false },
      { script: '6Twh', map: '0140', x: 8, y: 9, name: '仓库保管员', flag: 0, appr: 9, isCastle: false },
    ]);

    const npcs = parseNpcsTxt([
      '传送员 0 0 287 614 0 15',
      '国王 1 0122 29 32 0 8',
    ].join('\n'));
    expect(npcs).toEqual([
      { name: '传送员', type: 0, map: '0', x: 287, y: 614, flag: 0, appr: 15 },
      { name: '国王', type: 1, map: '0122', x: 29, y: 32, flag: 0, appr: 8 },
    ]);
  });

  it('parses UnbindList.txt', () => {
    const unbind = parseUnbindList('; comment\n102 金创药(小量)\n106 地牢逃脱卷\n');
    expect(unbind.get(102)).toBe('金创药(小量)');
    expect(unbind.get(106)).toBe('地牢逃脱卷');

    const minimap = parseMiniMapTxt('; comment\n0 301\n3 302\n');
    expect(minimap.get('0')).toBe(301);
    expect(minimap.get('3')).toBe(302);
  });
});
