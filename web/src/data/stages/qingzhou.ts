import type { StageDef } from '../../core/types';

/**
 * 第五关：青州黄巾讨伐战
 *
 * Original retelling: the map, the unit roster and every line of dialogue below
 * are our own writing (see README「内容与版权」). The strategic situation follows
 * the 1998 game: 曹操 pursues the Yellow Turban remnants into 青州, 管亥 holds a
 * village behind a screen of woods, and woods on both flanks hide an ambush that
 * springs while the player is committed to the centre.
 *
 * Design notes:
 * - 4 deployment slots on the south edge (y = 12); 曹操 must be deployed.
 * - 黄巾兵 stand in / next to forest so their bandit terrain bonus matters.
 * - Turn-3 ambush spawns two 黄巾兵 in the south-west / south-east woods,
 *   i.e. behind the player's line, to punish an all-in central push.
 * - Victory is boss-only (管亥); the remaining rabble routs afterwards, which
 *   keeps the stage from turning into a tedious mop-up.
 */
export const STAGE_QINGZHOU: StageDef = {
  id: 'qingzhou',
  name: '青州黄巾讨伐战',
  chapter: '第一章·霸王诞生',
  weather: 'sunny',
  map: [
    'fmm...ccccccc..mmf',
    'fm..cchhcccc..mm..',
    'f...ccpcccvcc.m...',
    '....ff.....ff.....',
    '..,,ff...,ff,,....',
    '.,,,.......,,,,,..',
    '..,,....w....,,...',
    '...w...www....w...',
    '..................',
    'ff,,..........,,ff',
    '.f,,..........,,f.',
    '..,,..........,,..',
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
    { unitId: 'cao-cao', cell: { x: 5, y: 12 } },
    { unitId: 'xiahou-dun', cell: { x: 6, y: 12 } },
    { unitId: 'li-dian', cell: { x: 7, y: 12 } },
    { unitId: 'yue-jin', cell: { x: 8, y: 12 } },
  ],
  enemies: [
    // 管亥 holds the village camp — a healing tile, so he is meant to be dug out.
    { unitId: 'guan-hai', cell: { x: 8, y: 2 }, level: 6, ai: 'boss' },
    { unitId: 'huangjin-soldier', cell: { x: 7, y: 3 }, level: 4, ai: 'aggressive' },
    { unitId: 'huangjin-soldier', cell: { x: 9, y: 3 }, level: 4, ai: 'aggressive' },
    { unitId: 'huangjin-soldier', cell: { x: 6, y: 4 }, level: 5, ai: 'aggressive' },
    // standing in forest: 贼兵 gets the ★ terrain bonus here.
    { unitId: 'huangjin-soldier', cell: { x: 10, y: 4 }, level: 4, ai: 'guard' },
    { unitId: 'huangjin-soldier', cell: { x: 8, y: 5 }, level: 5, ai: 'aggressive' },
    { unitId: 'huangjin-soldier', cell: { x: 11, y: 6 }, level: 4, ai: 'aggressive' },
  ],
  intro: [
    {
      speaker: '旁白',
      text: '初平年间，青州黄巾余众复起，聚于村落之间，号称十万。',
    },
    {
      speaker: '荀彧',
      speakerUnit: 'xun-yu',
      text: '管亥据村而守，四面皆林。贼众虽多，多半是被裹挟的百姓。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '胁从者不必尽杀。先破其首，余众自散。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '林间恐有伏兵。末将愿率一军先探。',
    },
    {
      speaker: '荀彧',
      speakerUnit: 'xun-yu',
      text: '主公若得青州，徐州便在我军侧背。此战不只为平乱。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '传令：整队而进，遇伏不乱。',
    },
  ],
  victory: { kind: 'defeatBosses', unitIds: ['guan-hai'] },
  defeat: { kind: 'commanderDies' },
  events: [
    {
      id: 'qingzhou-battle-start',
      trigger: { kind: 'battleStart' },
      dialogue: [
        {
          speaker: '管亥',
          speakerUnit: 'guan-hai',
          text: '曹孟德！我众十万，你区区数千人，也敢来犯青州？',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '十万人若不能耕田安家，便只是十万张要吃饭的嘴。降者免死。',
        },
      ],
      once: true,
    },
    {
      // 黄巾伏兵：third turn, two warbands come out of the southern woods.
      id: 'qingzhou-ambush-turn-3',
      trigger: { kind: 'turnStart', turn: 3 },
      dialogue: [
        {
          speaker: '旁白',
          text: '两侧林中忽然鼓噪，黄巾伏兵自背后杀出。',
        },
        {
          speaker: '夏侯惇',
          speakerUnit: 'xiahou-dun',
          text: '果然有伏！后队转身，护住中军！',
        },
        {
          speaker: '荀彧',
          speakerUnit: 'xun-yu',
          text: '林中不利于骑，请以步兵结阵当之。',
        },
      ],
      spawn: [
        { unitId: 'huangjin-soldier', cell: { x: 1, y: 9 }, level: 4, ai: 'aggressive' },
        { unitId: 'huangjin-soldier', cell: { x: 16, y: 9 }, level: 4, ai: 'aggressive' },
      ],
      once: true,
    },
    {
      id: 'guan-hai-wounded',
      trigger: { kind: 'hpBelow', unitId: 'guan-hai', hpFraction: 0.4 },
      dialogue: [
        {
          speaker: '管亥',
          speakerUnit: 'guan-hai',
          text: '好一个曹孟德……兄弟们，随我再冲一阵！',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '他已成困兽。围住，莫要追散。',
        },
      ],
      once: true,
    },
    {
      id: 'guan-hai-dies',
      trigger: { kind: 'unitDeath', unitId: 'guan-hai' },
      dialogue: [
        {
          speaker: '管亥',
          speakerUnit: 'guan-hai',
          text: '我本欲救这一方百姓……到头来，还是败了。',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '放下兵刃者，皆是我治下之民。',
        },
      ],
      once: true,
    },
  ],
  loot: ['yin-shou', 'restore-bean', 'restore-bean'],
  recruits: ['guo-jia', 'cheng-yu'],
  rewardGold: 300,
  outro: [
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '管亥已破，青州黄巾或降或散。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '降众编入屯田，老弱遣归乡里。我要的是青州的粮，不是青州的白骨。',
    },
    {
      speaker: '荀彧',
      speakerUnit: 'xun-yu',
      text: '主公，郭嘉与程昱前来投效，已在帐外候命。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '请。青州既平，下一步便该轮到徐州了。',
    },
    {
      speaker: '旁白',
      text: '郭嘉、程昱加入。获得「印绶」与「恢复用豆」×2。',
    },
  ],
  next: 'xuzhou',
};
