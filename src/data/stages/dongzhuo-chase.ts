import type { StageDef } from '../../core/types';

/**
 * 第四关：董卓追击战
 *
 * 原创改写：地图、单位配置与全部台词均为本作自写（见 README「内容与版权」），
 * 战略情境沿用 1998 年原版——董卓挟天子西走长安，曹操衔尾追击，
 * 在荥阳以东遭徐荣伏兵，最终只能收兵。
 *
 * 设计要点：
 * - 5 个出阵位在西侧（x = 1~2），玩家自西向东推进；汜水支流（x = 9）
 *   纵贯全图，仅 (9, 6)~(9, 7) 两格桥梁，正面成瓶颈。
 * - 董卓（主帅，Lv8）在河东的车队与营帐之间；吕布（Lv7）在后队压阵，
 *   李儒（策士）、徐荣、李傕、郭汜各领一队，另有三名杂兵。
 *   吕布与董卓用 'guard'：他们以护着车队西行为先，玩家若守住西岸桥头，
 *   只有徐荣、李傕、郭汜与杂兵会冲过来——这是本关唯一的以少胜多打法。
 * - 第 3 回合徐荣伏兵自玩家背后杀出（西南角两骑西凉骑兵），
 *   惩罚一味东进、不留后队的打法。
 * - 击破李儒触发对话，点出「绝影」归宿；胜利结算时连同印绶一并入库。
 * - 胜利条件为击破董卓（主帅退走即视为追击得手），而非全灭。
 */
export const STAGE_DONGZHUO_CHASE: StageDef = {
  id: 'dongzhuo-chase',
  name: '董卓追击战',
  chapter: '第一章·霸王诞生',
  weather: 'cloudy',
  map: [
    'mmmmmffffrffffffmm',
    'mff......r.www....',
    'm..fff...r.www....',
    '...fff...r....ppp.',
    '.........r....ppp.',
    '.........r........',
    '.........b........',
    '.........b......v.',
    '.........r.......v',
    '.........r........',
    '..wwww...r..,,,...',
    '..wwww...r..,,,...',
    '......fffr........',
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
    { unitId: 'cao-cao', cell: { x: 1, y: 6 } },
    { unitId: 'xiahou-dun', cell: { x: 1, y: 7 } },
    { unitId: 'dian-wei', cell: { x: 1, y: 8 } },
    { unitId: 'cao-ren', cell: { x: 2, y: 6 } },
    { unitId: 'xun-yu', cell: { x: 2, y: 7 } },
  ],
  enemies: [
    // 车队与营帐在东岸：吕布在后队压阵、董卓居中，李儒与徐荣分列两翼。
    // 吕布、董卓用 'guard'：他们以护着车队西行为先，不会一路冲过桥来找曹操。
    { unitId: 'dong-zhuo', cell: { x: 16, y: 6 }, level: 8, ai: 'guard' },
    { unitId: 'lv-bu', cell: { x: 14, y: 5 }, level: 7, ai: 'guard' },
    { unitId: 'li-ru', cell: { x: 16, y: 5 }, level: 6, ai: 'ranged' },
    { unitId: 'xu-rong', cell: { x: 13, y: 7 }, level: 6, ai: 'aggressive' },
    { unitId: 'li-jue', cell: { x: 12, y: 5 }, level: 6, ai: 'aggressive' },
    { unitId: 'guo-si', cell: { x: 12, y: 8 }, level: 6, ai: 'aggressive' },
    { unitId: 'dongzhuo-soldier', cell: { x: 14, y: 8 }, level: 5, ai: 'aggressive' },
    { unitId: 'dongzhuo-soldier', cell: { x: 13, y: 4 }, level: 4, ai: 'guard' },
    { unitId: 'dongzhuo-soldier', cell: { x: 15, y: 9 }, level: 4, ai: 'guard' },
  ],
  intro: [
    {
      speaker: '旁白',
      text: '董卓挟天子西行，辎重千乘，日行不过三十里。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '孟德，追上了。董贼的车队就在前面，尾巴拖出去十几里。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '吕布断后，李儒、徐荣分列两翼。这一仗，不能只凭血气。',
    },
    {
      speaker: '荀彧',
      speakerUnit: 'xun-yu',
      text: '我军轻骑先行，粮道未稳。若被截断，追兵就成了孤军。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '所以只追一程。救不回天子，也要让董卓知道——东边还有人。',
    },
    {
      speaker: '旁白',
      text: '曹操军衔尾而进，进入荥阳以东的旷野。',
    },
  ],
  victory: { kind: 'defeatBosses', unitIds: ['dong-zhuo'] },
  defeat: { kind: 'commanderDies' },
  events: [
    {
      id: 'dongzhuo-chase-battle-start',
      trigger: { kind: 'battleStart' },
      dialogue: [
        {
          speaker: '李儒',
          speakerUnit: 'li-ru',
          text: '曹阿瞒果然追来了。吕布，看你的了。',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '李儒，你的计，我一条都记得。',
        },
      ],
      once: true,
    },
    {
      // 徐荣伏兵：第三回合自玩家背后（西南角）杀出。
      id: 'dongzhuo-chase-ambush-turn-3',
      trigger: { kind: 'turnStart', turn: 3 },
      dialogue: [
        {
          speaker: '徐荣',
          speakerUnit: 'xu-rong',
          text: '伏兵起！曹军后队已断，休要放他走了！',
        },
        {
          speaker: '夏侯惇',
          speakerUnit: 'xiahou-dun',
          text: '背后有西凉骑兵！',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '后队转身结阵，前队不要回头！',
        },
      ],
      spawn: [
        { unitId: 'xiliang-cavalry', cell: { x: 0, y: 10 }, level: 5, ai: 'aggressive' },
        { unitId: 'xiliang-cavalry', cell: { x: 1, y: 10 }, level: 5, ai: 'aggressive' },
      ],
      once: true,
    },
    {
      id: 'dongzhuo-chase-li-ru-dies',
      trigger: { kind: 'unitDeath', unitId: 'li-ru' },
      dialogue: [
        {
          speaker: '李儒',
          speakerUnit: 'li-ru',
          text: '我的计……还没算完……',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '李儒伏诛。他的坐骑不错，收归军中。',
        },
      ],
      once: true,
    },
  ],
  loot: ['jue-ying', 'yin-shou'],
  rewardGold: 300,
  outro: [
    {
      speaker: '旁白',
      text: '董卓西入长安。曹操收兵，退回河内。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '追之不及……但今日之后，董卓夜里该睡不着了。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '孟德，兖州急报：青州黄巾复起，东郡告急。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '回师东向。这个天下，才刚开始乱。',
    },
    {
      speaker: '旁白',
      text: '清点缴获，得「绝影」「印绶」。',
    },
  ],
  next: 'qingzhou',
};
