import type { StageDef } from '../../core/types';

/**
 * 第六关：徐州复仇战（第一章终盘）
 *
 * Original retelling: map, roster and all dialogue are our own writing
 * (see README「内容与版权」). The strategic situation follows the 1998 game:
 * 曹操 marches on 徐州 to avenge his father, 陶谦 shuts himself inside the walls,
 * and on the eighth turn 刘备、关羽、张飞 arrive to relieve the city — as enemies.
 *
 * Design notes:
 * - 5 deployment slots on the south bank (y = 12); the only way north is the
 *   bridge at x = 7..8, so the stage is a deliberate chokepoint siege.
 * - 陶谦 stands on the camp tile inside the city (healing terrain) — he must be
 *   dug out rather than sniped.
 * - Turn-8 relief force enters at the west edge, behind the player's line, which
 *   turns a clean siege into a two-front fight.
 * - This is the chapter-1 finale, so `next` is intentionally omitted.
 *
 * Data note: the content pack currently has no generic enemy archer unit
 * (`xuzhou-soldier` is 轻步兵). The two "archer" slots of the spec are therefore
 * represented by two additional 徐州兵 posted as static guard detachments south
 * of the moat, marked with ai:'guard'. Swap them to a real archer id once the data
 * pack gains one.
 */
export const STAGE_XUZHOU: StageDef = {
  id: 'xuzhou',
  name: '徐州复仇战',
  chapter: '第一章·霸王诞生',
  weather: 'cloudy',
  map: [
    '...############...',
    '...#cccccccccc#...',
    '...#cchhccpccc#...',
    '...#ccccvccccc#...',
    '...#cccccccccc#...',
    '...####cc######...',
    '.......cc.........',
    '.......cc.........',
    '..,,...cc...,,,...',
    'rrrrrrrbbrrrrrrrrr',
    '..,,..........,,..',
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
    { unitId: 'cao-ren', cell: { x: 7, y: 12 } },
    { unitId: 'dian-wei', cell: { x: 8, y: 12 } },
    { unitId: 'xun-yu', cell: { x: 9, y: 12 } },
  ],
  enemies: [
    // 陶谦 on the camp tile: healing terrain inside his own city.
    { unitId: 'tao-qian', cell: { x: 10, y: 2 }, level: 6, ai: 'boss' },
    // gate guard
    { unitId: 'xuzhou-soldier', cell: { x: 7, y: 6 }, level: 5, ai: 'guard' },
    { unitId: 'xuzhou-soldier', cell: { x: 8, y: 6 }, level: 5, ai: 'guard' },
    // inner city
    { unitId: 'xuzhou-soldier', cell: { x: 7, y: 3 }, level: 4, ai: 'aggressive' },
    { unitId: 'xuzhou-soldier', cell: { x: 12, y: 3 }, level: 4, ai: 'guard' },
    // forward detachment south of the moat (the two "archer" slots — see header)
    { unitId: 'xuzhou-soldier', cell: { x: 5, y: 8 }, level: 4, ai: 'aggressive' },
    { unitId: 'xuzhou-soldier', cell: { x: 6, y: 8 }, level: 4, ai: 'guard' },
    { unitId: 'xuzhou-soldier', cell: { x: 9, y: 8 }, level: 4, ai: 'guard' },
  ],
  intro: [
    {
      speaker: '旁白',
      text: '初平四年，曹嵩自琅琊避乱，途经徐州。陶谦遣人护送，护送者却起了贪念。',
    },
    {
      speaker: '旁白',
      text: '一夜之间，曹氏满门遇害。消息传到兖州，曹操三日不食。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '我父一生谨慎，未死于乱兵，却死于受托之人的刀下。',
    },
    {
      speaker: '荀彧',
      speakerUnit: 'xun-yu',
      text: '主公，徐州百姓未必参与此事。若大军一至，玉石俱焚，天下将如何议论？',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '天下如何议论，我不在乎。我只知道，为人子者，此仇不报，何以立于天地间。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '全军已集于泗水之南。只待主公一声令下。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '渡河，围城。我要陶谦自己走出来。',
    },
  ],
  victory: { kind: 'defeatBosses', unitIds: ['tao-qian'] },
  defeat: { kind: 'commanderDies' },
  events: [
    {
      id: 'xuzhou-battle-start',
      trigger: { kind: 'battleStart' },
      dialogue: [
        {
          speaker: '陶谦',
          speakerUnit: 'tao-qian',
          text: '曹孟德，老夫已老，死不足惜。可这城中数万百姓，何辜？',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '我父何辜？开门受死，或可少流些血。',
        },
        {
          speaker: '陶谦',
          speakerUnit: 'tao-qian',
          text: '……那便让老夫，替这徐州守到最后一刻。',
        },
      ],
      once: true,
    },
    {
      // 刘备军来援：turn 8, three sworn brothers enter from the west edge.
      id: 'xuzhou-liubei-relief-turn-8',
      trigger: { kind: 'turnStart', turn: 8 },
      dialogue: [
        {
          speaker: '旁白',
          text: '西面尘头大起，一支兵马自豫州方向急趋而至。',
        },
        {
          speaker: '刘备',
          speakerUnit: 'liu-bei',
          text: '陶恭祖仁厚长者，岂能坐视他死于兵祸！',
        },
        {
          speaker: '张飞',
          speakerUnit: 'zhang-fei',
          text: '哥哥，曹操那厮连百姓都不放过，还与他讲什么道理！',
        },
        {
          speaker: '关羽',
          speakerUnit: 'guan-yu-enemy',
          text: '三军听令：救徐州，退曹兵。',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '刘备……你也来了。好，省得我日后还要去找你。',
        },
      ],
      spawn: [
        { unitId: 'liu-bei', cell: { x: 0, y: 11 }, level: 7, ai: 'aggressive' },
        { unitId: 'guan-yu-enemy', cell: { x: 1, y: 11 }, level: 8, ai: 'aggressive' },
        { unitId: 'zhang-fei', cell: { x: 2, y: 11 }, level: 8, ai: 'aggressive' },
      ],
      once: true,
    },
    {
      id: 'tao-qian-wounded',
      trigger: { kind: 'hpBelow', unitId: 'tao-qian', hpFraction: 0.35 },
      dialogue: [
        {
          speaker: '陶谦',
          speakerUnit: 'tao-qian',
          text: '老夫死不足惜，只求……放过这城中的百姓。',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '你护得住他们一时，护不住他们一世。',
        },
      ],
      once: true,
    },
    {
      id: 'tao-qian-dies',
      trigger: { kind: 'unitDeath', unitId: 'tao-qian' },
      dialogue: [
        {
          speaker: '陶谦',
          speakerUnit: 'tao-qian',
          text: '徐州……就托付给……能护住它的人了……',
        },
        {
          speaker: '旁白',
          text: '陶谦倒在城头。徐州城的门，终于开了。',
        },
      ],
      once: true,
    },
  ],
  loot: ['bai-yin-kai', 'yin-shou'],
  rewardGold: 400,
  outro: [
    {
      speaker: '旁白',
      text: '城破之日，泗水为之不流。曹操得到了徐州，也失去了天下人的心。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '父亲，儿替你报了仇。',
    },
    {
      speaker: '荀彧',
      speakerUnit: 'xun-yu',
      text: '主公……这城里的血，许多年后也洗不干净。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '我知道。夜里闭上眼，我也听得见。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '刘备退往小沛，仍在外围游走。我军连战粮尽，不宜再追。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '刘备、关羽、张飞……从今日起，他们会是我最长久的心腹之患。',
    },
    {
      speaker: '旁白',
      text: '获得「白银铠」与「印绶」。第一章·霸王诞生 完。',
    },
  ],
};
