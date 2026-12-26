import { describe, expect, it } from 'vitest';
import { parseMapInfo } from '@mir2/shared/game/mapInfo';
import { loadGameData } from '../data/gameData';
import { DEFAULT_DATA_DIR } from '../config';
import { collectNpcTeleports } from './teleports';

describe('collectNpcTeleports', () => {
  it('follows #ELSEACT GOTO and extracts gold/level-only MAPMOVE edges while skipping item/instance teleports', () => {
    const data = {
      mapInfo: parseMapInfo('[0 比奇省 0]\n[5 苍月岛 0]\n[D2081 雷炎一层 0]\n'),
      npcs: [
        { name: '传送员', type: 0, map: '0', x: 300, y: 300, flag: 0, appr: 0 },
        { name: '魔龙之脑', type: 0, map: '0', x: 100, y: 100, flag: 0, appr: 0 },
      ],
      npcScripts: new Map<string, string>(),
      merchants: [],
      marketScripts: new Map<string, string>(),
    };
    data.npcScripts.set('传送员-0', [
      '[@main]',
      '#IF',
      'checkpkpoint 2',
      '#SAY',
      '红名不传送',
      '#ELSEACT',
      'goto @main-1',
      '[@main-1]',
      '<苍月岛/@go5>\\<副本/@inst>',
      '[@go5]',
      '#IF',
      'checkgold 2000',
      '#ACT',
      'take 金币 2000',
      'mapmove 5 110 360',
      '[@inst]',
      '#ACT',
      'mapmove <$USERNAME>E602 12 12',
    ].join('\n'));
    data.npcScripts.set('魔龙之脑-0', [
      '[@main]',
      '<进入/@go>',
      '[@go]',
      '#IF',
      'checkitem 龙鳞 1',
      '#ACT',
      'mapmove D2081 30 40',
    ].join('\n'));

    const edges = collectNpcTeleports(data);
    expect(edges).toEqual([
      { srcMap: '0', sx: 300, sy: 300, dstMap: '5', dx: 110, dy: 360, npcTeleport: true, minLevel: 0, goldCost: 2000 },
    ]);
  });

  it('discovers 苍月岛, 封魔谷, 魔龙城, 幻境使者, and 幻境向导 teleports from real game data', () => {
    const data = loadGameData(DEFAULT_DATA_DIR);
    const edges = collectNpcTeleports(data);
    const has = (src: string, dst: string) => edges.some((e) => e.srcMap === src && e.dstMap === dst);
    expect(has('0', '4')).toBe(true);
    expect(has('0', '5')).toBe(true);
    expect(has('0', '6')).toBe(true);
    expect(has('3', 'H001')).toBe(true);
    expect(has('H003', 'H004')).toBe(true);
    expect(has('5', '0')).toBe(true);
    expect(has('6', '5')).toBe(true);
    // Single-argument `MAP 3` exit via 神秘老人 on R001 桃源之门
    expect(has('R001', '3')).toBe(true);
    // Item-gated 雷炎洞穴 must not be included
    expect(has('66', 'D2081')).toBe(false);
  });

  it('extracts single-argument MAP <dst> teleports to town safe zones (e.g. R001 神秘老人 -> map 3) while ignoring indoor rooms', () => {
    const data = {
      mapInfo: parseMapInfo('[R001 桃源之门 0]\n[3 盟重省 0]\n[0149 布料店 0]\n'),
      npcs: [],
      npcScripts: new Map<string, string>(),
      merchants: [
        { script: '9rsender', map: 'R001', x: 21, y: 83, name: '神秘老人', flag: 0, appr: 9, isCastle: false },
        { script: '9mld', map: '3', x: 325, y: 325, name: '盟重老兵', flag: 0, appr: 0, isCastle: false },
      ],
      marketScripts: new Map<string, string>([
        ['9rsender-r001', '[@main]\n<回到盟重/@back>\n[@back]\n#act\nmap 3\n'],
        ['9mld-3', '[@main]\n<布料店/@shop>\n[@shop]\n#act\nmap 0149\n'],
      ]),
    };
    const edges = collectNpcTeleports(data);
    expect(edges).toEqual([
      { srcMap: 'R001', sx: 21, sy: 83, dstMap: '3', dx: 330, dy: 330, npcTeleport: true, minLevel: 0, goldCost: 0 },
    ]);
  });
});
