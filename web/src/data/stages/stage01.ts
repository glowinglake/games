import type { StageDef } from '../../core/types';

/**
 * 第一关：颍川之战
 *
 * Original retelling: map layout, unit composition and script are our own
 * (see README "内容与版权"), while the strategic situation follows the 1998 game
 * (曹操初阵讨黄巾，张梁、张宝据村而守，战后夏侯渊等加入).
 */
export const STAGE_01: StageDef = {
  id: 'yingchuan',
  name: '颍川之战',
  chapter: '序章',
  weather: 'sunny',
  map: [
    'ffmm......cccc..mm',
    'ffm...,,..cchhc.mm',
    'f...,,,...cccccc..',
    '..,,,...........mm',
    '.,,ff..sss........',
    '..,ff..srs........',
    '......srs.........',
    '......srs.........',
    '......sbs.........',
    '......srs.........',
    '......srs.........',
    '......sss.........',
    '..................',
  ],
  legend: {
    '.': 'plain',
    ',': 'grass',
    f: 'forest',
    m: 'mountain',
    w: 'wasteland',
    s: 'shallow',
    r: 'river',
    b: 'bridge',
    c: 'city',
    h: 'house',
    p: 'camp',
    t: 'tower',
    v: 'treasure',
    '#': 'wall',
  },
  deploy: [
    { unitId: 'cao-cao', cell: { x: 2, y: 11 } },
    { unitId: 'xiahou-dun', cell: { x: 3, y: 11 } },
  ],
  allies: [
    { unitId: 'huangfu-song', cell: { x: 1, y: 11 }, ai: 'ally' },
    { unitId: 'zhu-jun', cell: { x: 4, y: 11 }, ai: 'ally' },
  ],
  enemies: [
    { unitId: 'zhang-liang', cell: { x: 12, y: 3 }, level: 5, ai: 'boss' },
    { unitId: 'zhang-bao', cell: { x: 13, y: 2 }, level: 5, ai: 'ranged' },
    { unitId: 'huangjin-soldier', cell: { x: 11, y: 4 }, level: 3, ai: 'aggressive' },
    { unitId: 'huangjin-soldier', cell: { x: 12, y: 4 }, level: 3, ai: 'aggressive' },
    { unitId: 'huangjin-soldier', cell: { x: 13, y: 5 }, level: 3, ai: 'aggressive' },
    { unitId: 'huangjin-soldier', cell: { x: 15, y: 4 }, level: 3, ai: 'aggressive' },
  ],
  intro: [
    {
      speaker: '旁白',
      text: '中平元年，黄巾蜂起，八州震动。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '孟德，颍川黄巾聚于村中，张梁、张宝皆在。皇甫嵩、朱儁二公已列阵相候。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '乱世之中，正该我辈建功。传令，进兵！',
    },
  ],
  victory: { kind: 'defeatBosses', unitIds: ['zhang-liang', 'zhang-bao'] },
  defeat: { kind: 'commanderDies' },
  events: [
    {
      id: 'battle-start',
      trigger: { kind: 'battleStart' },
      dialogue: [
        {
          speaker: '张梁',
          speakerUnit: 'zhang-liang',
          text: '曹阿瞒，你竟敢来送死！',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '黄巾祸乱天下，今日必破！',
        },
      ],
      once: true,
    },
    {
      id: 'reinforcement-turn-4',
      trigger: { kind: 'turnStart', turn: 4 },
      dialogue: [
        {
          speaker: '张梁',
          speakerUnit: 'zhang-liang',
          text: '援军已至，孩儿们，随我杀！',
        },
      ],
      spawn: [
        { unitId: 'huangjin-soldier', cell: { x: 16, y: 6 }, level: 3 },
        { unitId: 'huangjin-soldier', cell: { x: 16, y: 7 }, level: 3 },
      ],
      once: true,
    },
    {
      id: 'zhang-bao-dies',
      trigger: { kind: 'unitDeath', unitId: 'zhang-bao' },
      dialogue: [
        {
          speaker: '张宝',
          speakerUnit: 'zhang-bao',
          text: '我的妖术……怎会……',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '邪术终不能胜正道。',
        },
      ],
      loot: ['tai-ping-qing-ling-dao'],
      once: true,
    },
    {
      id: 'zhang-liang-dies',
      trigger: { kind: 'unitDeath', unitId: 'zhang-liang' },
      dialogue: [
        {
          speaker: '张梁',
          speakerUnit: 'zhang-liang',
          text: '大贤良师……我等先走一步……',
        },
      ],
      once: true,
    },
  ],
  recruits: ['xiahou-yuan', 'cao-ren', 'cao-hong', 'yue-jin', 'li-dian'],
  rewardGold: 200,
  outro: [
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '张梁、张宝已破，颍川平定。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '收编降卒，安抚百姓。此战之后，我军当有更多可用之才。',
    },
    {
      speaker: '夏侯渊',
      speakerUnit: 'xiahou-yuan',
      text: '孟德，我与曹仁、曹洪、乐进、李典愿随你征战天下。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '好。天下之大，正要我辈去闯。',
    },
    {
      speaker: '旁白',
      text: '夏侯渊、曹仁、曹洪、乐进、李典加入。获得「太平清领道」。',
    },
  ],
  next: 'sishui',
};
