import type { StageDef } from '../../core/types';

/**
 * 第三关：虎牢关之战
 *
 * 原创改写：地图、单位配置与全部台词均为本作自写（见 README「内容与版权」），
 * 战略情境沿用 1998 年原版——董卓以吕布镇虎牢关，刘备、关羽、张飞作为友军参战，
 * 战后由玩家决定是否追击西走的董卓。
 *
 * 设计要点：
 * - 5 个出阵位在南缘（y = 12）；关城（c）与城墙（#）在上方，玩家须自南向北仰攻。
 *   吕布亲自扼守关门（t），四名步兵在其身前结横阵，两翼各一名西凉骑兵。
 *   敌军全部在 y ≤ 5：第一回合谁也够不到南缘，接战节奏由玩家掌握。
 * - 刘、关、张为友军 AI（faction 由 stage.allies 决定，故使用 liu-bei /
 *   guan-yu-enemy / zhang-fei 三个定义）；他们很强，会替玩家缠住吕布，
 *   但「击破吕布」的胜利条件仍要玩家自己补上最后一刀。
 * - 第 3 回合触发「三英战吕布」对话；吕布血量过半时触发气衰对话，提示总攻。
 * - 战后结句给出选择：追击董卓（旗标 chase-dongzhuo，野心 +5）／按兵不动（野心 -5）。
 *   branch 依该旗标决定下一关是董卓追击战还是直接进青州黄巾讨伐战。
 * - 典韦、荀彧、荀攸在此关后加入：两条分支都经过本关，放在这里可保证
 *   无论玩家追不追董卓，三人都能赶上下一关（青州）的剧情。
 */
export const STAGE_HULAO: StageDef = {
  id: 'hulao',
  name: '虎牢关之战',
  chapter: '第一章·霸王诞生',
  weather: 'sunny',
  map: [
    'mmmmccccccccccmmmm',
    'm..#ccccccccc#..mm',
    'm..#ccccccccc#..mm',
    'm..#####tt#####.mm',
    'm...............mm',
    'm...............mm',
    'm..w............mm',
    'm...ww............',
    'm.................',
    'm.fff.............',
    'm.fff,,,,.........',
    'm....,,,,.........',
    'm.................',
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
    { unitId: 'cao-cao', cell: { x: 8, y: 12 } },
    { unitId: 'xiahou-dun', cell: { x: 6, y: 12 } },
    { unitId: 'xiahou-yuan', cell: { x: 7, y: 12 } },
    { unitId: 'cao-ren', cell: { x: 9, y: 12 } },
    { unitId: 'yue-jin', cell: { x: 10, y: 12 } },
  ],
  allies: [
    { unitId: 'liu-bei', cell: { x: 1, y: 6 }, level: 8, ai: 'aggressive' },
    { unitId: 'guan-yu-enemy', cell: { x: 2, y: 7 }, level: 8, ai: 'aggressive' },
    { unitId: 'zhang-fei', cell: { x: 1, y: 8 }, level: 8, ai: 'aggressive' },
  ],
  enemies: [
    // 吕布扼守关门（关隘），四名步兵列于门前的横线，两翼各一名西凉骑兵。
    // 敌军全部在 y ≤ 5：第一回合谁也够不到南缘的曹操军，玩家可以自己决定接战节奏。
    { unitId: 'lv-bu', cell: { x: 8, y: 3 }, level: 8, ai: 'boss' },
    { unitId: 'dongzhuo-soldier', cell: { x: 7, y: 4 }, level: 5, ai: 'aggressive' },
    { unitId: 'dongzhuo-soldier', cell: { x: 9, y: 4 }, level: 5, ai: 'aggressive' },
    { unitId: 'dongzhuo-soldier', cell: { x: 7, y: 5 }, level: 4, ai: 'guard' },
    { unitId: 'dongzhuo-soldier', cell: { x: 9, y: 5 }, level: 4, ai: 'guard' },
    { unitId: 'xiliang-cavalry', cell: { x: 6, y: 4 }, level: 6, ai: 'aggressive' },
    { unitId: 'xiliang-cavalry', cell: { x: 10, y: 4 }, level: 6, ai: 'aggressive' },
  ],
  intro: [
    {
      speaker: '旁白',
      text: '虎牢关，洛阳东面的门户。董卓使吕布将兵三万，据关而守。',
    },
    {
      speaker: '夏侯渊',
      speakerUnit: 'xiahou-yuan',
      text: '孟德，关上那面赤旗——吕布亲自来了。',
    },
    {
      speaker: '刘备',
      speakerUnit: 'liu-bei',
      text: '曹将军，备与二弟愿为前驱。此关不破，天下便无人再敢言讨董。',
    },
    {
      speaker: '关羽',
      speakerUnit: 'guan-yu-enemy',
      text: '关某只求一会吕布。',
    },
    {
      speaker: '张飞',
      speakerUnit: 'zhang-fei',
      text: '哥哥们少啰嗦！俺先上去捅他几个窟窿！',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '三将军且慢。吕布非一人可敌——列阵，三军齐进。',
    },
  ],
  victory: { kind: 'defeatBosses', unitIds: ['lv-bu'] },
  defeat: { kind: 'commanderDies' },
  events: [
    {
      id: 'hulao-battle-start',
      trigger: { kind: 'battleStart' },
      dialogue: [
        {
          speaker: '吕布',
          speakerUnit: 'lv-bu',
          text: '天下英雄，不过如此。谁敢先来送死？',
        },
        {
          speaker: '张飞',
          speakerUnit: 'zhang-fei',
          text: '燕人张飞在此！三姓家奴，看矛！',
        },
      ],
      once: true,
    },
    {
      id: 'hulao-three-heroes-turn-3',
      trigger: { kind: 'turnStart', turn: 3 },
      dialogue: [
        {
          speaker: '刘备',
          speakerUnit: 'liu-bei',
          text: '二弟、三弟，随我上！',
        },
        {
          speaker: '关羽',
          speakerUnit: 'guan-yu-enemy',
          text: '三人敌一人，也不算辱没了他。',
        },
        {
          speaker: '吕布',
          speakerUnit: 'lv-bu',
          text: '好。这才有点意思。',
        },
      ],
      once: true,
    },
    {
      id: 'hulao-lv-bu-wounded',
      trigger: { kind: 'hpBelow', unitId: 'lv-bu', hpFraction: 0.5 },
      dialogue: [
        {
          speaker: '吕布',
          speakerUnit: 'lv-bu',
          text: '……有点本事。',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '吕布气衰，诸军并进，莫要放他回关！',
        },
      ],
      once: true,
    },
  ],
  loot: ['yin-shou', 'restore-rice'],
  recruits: ['dian-wei', 'xun-yu', 'xun-you'],
  rewardGold: 300,
  branch: { flag: 'chase-dongzhuo', ifSet: 'dongzhuo-chase', ifUnset: 'qingzhou' },
  outro: [
    {
      speaker: '旁白',
      text: '吕布败走，虎牢关破。董卓尽焚洛阳宫室，挟天子西入长安。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '洛阳大火三日不熄。能带走的都带走了，带不走的都烧了。',
    },
    {
      speaker: '旁白',
      text: '是夜，典韦、荀彧、荀攸来投。',
    },
    {
      speaker: '刘备',
      speakerUnit: 'liu-bei',
      text: '曹将军，董卓西去。若追，备愿同行。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '追，还是不追——传令。',
      choice: {
        prompt: '要追击董卓吗？',
        options: [
          { text: '轻骑追击，斩草除根', ambition: 5, flag: 'chase-dongzhuo' },
          { text: '按兵不动，先收人心', ambition: -5 },
        ],
      },
    },
    {
      speaker: '旁白',
      text: '号令既下，全军拔营。',
    },
  ],
};
