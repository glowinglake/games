import type { StageDef } from '../../core/types';

/**
 * 第二关：汜水关之战
 *
 * 原创改写：地图、单位配置与全部台词均为本作自写（见 README「内容与版权」），
 * 战略情境沿用 1998 年原版——讨董联军壁观，孙坚孤军深入、粮道被断，
 * 曹操渡汜水接应，阵斩华雄。
 *
 * 设计要点：
 * - 4 个出阵位在西南角（y = 11），建议曹操、夏侯惇必出；玩家须北上接应孙坚。
 * - 孙坚为友军（ai 'guard'）：扎在汜水北岸的残营，不归玩家指挥。
 *   他阵亡只触发剧情对话，不判负（败北条件仅曹操阵亡），对应原版「保住孙坚」
 *   属加成目标而非硬性条件的设计。
 * - 汜水（x = 11）纵贯全图，仅 (11, 7) 一处桥梁，形成正面瓶颈；
 *   华雄据关城（c）与两座关隘（t）而守，两名弓手扼守关隘。
 * - 胜利条件为击破华雄（斩首即溃），避免清扫残兵的拖沓。
 * - 注：units.ts 暂无「董卓军弓兵」id，两名关隘弓手以 dongzhuo-soldier
 *   配 ai 'ranged' 表示，等后续补弓兵单位后可直接替换。
 */
export const STAGE_SISHUI: StageDef = {
  id: 'sishui',
  name: '汜水关之战',
  chapter: '第一章·霸王诞生',
  weather: 'sunny',
  map: [
    'mmmmmmmmmmmmmmmmmm',
    'm..........r....mm',
    'm..ffff....r....mm',
    'm..ffff....r....mm',
    'm..ffff....r......',
    'm.,,.......r.ccc..',
    'm...pp.....r.ccc..',
    'm..........b.tct..',
    'm.ff.......rw.....',
    'm,,,.......rw.....',
    'm,,,,......r......',
    'm..........r......',
    'm.pp.......r......',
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
    { unitId: 'cao-cao', cell: { x: 1, y: 11 } },
    { unitId: 'xiahou-dun', cell: { x: 2, y: 11 } },
    { unitId: 'cao-ren', cell: { x: 3, y: 11 } },
    { unitId: 'xiahou-yuan', cell: { x: 4, y: 11 } },
  ],
  allies: [
    // 孙坚守残营，不主动远出；玩家若不接应，他会被华雄军吃掉。
    { unitId: 'sun-jian', cell: { x: 4, y: 7 }, level: 5, ai: 'guard' },
  ],
  enemies: [
    // 华雄坐镇关城中央，两翼是士兵，两座关隘上各放一名弓手。
    { unitId: 'hua-xiong', cell: { x: 14, y: 7 }, level: 7, ai: 'boss' },
    { unitId: 'dongzhuo-soldier', cell: { x: 13, y: 5 }, level: 5, ai: 'aggressive' },
    { unitId: 'dongzhuo-soldier', cell: { x: 15, y: 5 }, level: 5, ai: 'aggressive' },
    { unitId: 'dongzhuo-soldier', cell: { x: 13, y: 6 }, level: 4, ai: 'guard' },
    { unitId: 'dongzhuo-soldier', cell: { x: 15, y: 6 }, level: 4, ai: 'guard' },
    { unitId: 'dongzhuo-soldier', cell: { x: 13, y: 7 }, level: 4, ai: 'ranged' },
    { unitId: 'dongzhuo-soldier', cell: { x: 15, y: 7 }, level: 4, ai: 'ranged' },
  ],
  intro: [
    {
      speaker: '旁白',
      text: '初平元年，关东诸侯会盟讨董。董卓焚洛阳，退保荥阳、汜水一线。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '孟德，汜水关前，华雄连胜数阵，诸侯都站在壁上看。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '孙文台孤军深入，粮道又被截断。再不出手，江东这只猛虎就要折在这里。',
    },
    {
      speaker: '孙坚',
      speakerUnit: 'sun-jian',
      text: '曹孟德？你我并无深交，何必蹚这趟浑水。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '讨董是天下的事，不是你我私交。传令，渡河，直取关门。',
    },
  ],
  victory: { kind: 'defeatBosses', unitIds: ['hua-xiong'] },
  defeat: { kind: 'commanderDies' },
  events: [
    {
      id: 'sishui-battle-start',
      trigger: { kind: 'battleStart' },
      dialogue: [
        {
          speaker: '华雄',
          speakerUnit: 'hua-xiong',
          text: '又来一群送死的。汜水关下，埋的无名鬼已经够多了。',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '曹孟德。华雄，把关门让开，我可以少杀几个人。',
        },
      ],
      once: true,
    },
    {
      id: 'sishui-sun-jian-supply',
      trigger: { kind: 'turnStart', turn: 2 },
      dialogue: [
        {
          speaker: '孙坚',
          speakerUnit: 'sun-jian',
          text: '袁术断我粮草，将士一日未食……这一仗，本不该由我来打。',
        },
        {
          speaker: '夏侯惇',
          speakerUnit: 'xiahou-dun',
          text: '文台公，先守住桥头。粮草我们带了，够你吃三天。',
        },
      ],
      once: true,
    },
    {
      id: 'sishui-sun-jian-wounded',
      trigger: { kind: 'hpBelow', unitId: 'sun-jian', hpFraction: 0.4 },
      dialogue: [
        {
          speaker: '孙坚',
          speakerUnit: 'sun-jian',
          text: '无妨……我孙文台还没到要人扶的时候。',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '文台，退到阵后。你若死在这里，讨董就成了天下的笑话。',
        },
      ],
      once: true,
    },
    {
      id: 'sishui-sun-jian-dies',
      trigger: { kind: 'unitDeath', unitId: 'sun-jian' },
      dialogue: [
        {
          speaker: '孙坚',
          speakerUnit: 'sun-jian',
          text: '江东子弟……就托付给你们了……',
        },
        {
          speaker: '曹操',
          speakerUnit: 'cao-cao',
          text: '文台！……传令，厚葬孙将军。这笔账，我记在董卓头上。',
        },
      ],
      once: true,
    },
  ],
  loot: ['gu-ding-dao', 'pi-dun'],
  rewardGold: 250,
  outro: [
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '华雄授首，汜水关已破。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '清点战场。孙将军的旧部，愿意留下的编入军中，不愿的打发盘缠回乡。',
    },
    {
      speaker: '旁白',
      text: '清点缴获，得「古锭刀」一柄、「皮盾」一面。',
    },
    {
      speaker: '夏侯惇',
      speakerUnit: 'xiahou-dun',
      text: '关上守军已散。再往东，就是虎牢关，吕布在那里。',
    },
    {
      speaker: '曹操',
      speakerUnit: 'cao-cao',
      text: '明日拔营。董卓把天子带到哪里，我们就追到哪里。',
    },
  ],
  next: 'hulao',
};
