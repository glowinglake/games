/**
 * Historical Three Kingdoms Officer Duels (武将单挑) for Chapter 1.
 * Triggered once per battle when iconic rivals engage in combat.
 */
export interface DuelDef {
  id: string;
  stageId: string;
  title: string;
  weiIds: string[];
  enemyId: string;
  weiLine: string;
  enemyLine: string;
  outcomeNote: string;
  bonusDamage: number;
  bonusExp: number;
}

export const CHAPTER_1_DUELS: DuelDef[] = [
  {
    id: 'yingchuan-zhangliang',
    stageId: 'yingchuan',
    title: '颍川斩渠帅',
    weiIds: ['cao-cao', 'xiahou-dun'],
    enemyId: 'zhang-liang',
    weiLine: '黄巾妖寇，祸乱中原，今日便拿你祭旗！',
    enemyLine: '苍天已死，黄天当立！休得狂言，吃我一刀！',
    outcomeNote: '阵前夺势！我军士气高涨，额外造成 22 点单挑伤害并获 +25 经验！',
    bonusDamage: 22,
    bonusExp: 25,
  },
  {
    id: 'sishui-huaxiong',
    stageId: 'sishui',
    title: '汜水破猛将',
    weiIds: ['xiahou-dun', 'cao-cao', 'cao-ren'],
    enemyId: 'hua-xiong',
    weiLine: '西凉悍将，也敢在联军阵前耀武扬威！',
    enemyLine: '哼，联军不过土鸡瓦狗，来一个斩一个！',
    outcomeNote: '猛将交锋！挫敌锐气，额外造成 26 点单挑伤害并获 +30 经验！',
    bonusDamage: 26,
    bonusExp: 30,
  },
  {
    id: 'hulao-lvbu',
    stageId: 'hulao',
    title: '虎牢战飞将',
    weiIds: ['cao-cao', 'xiahou-dun', 'xiahou-yuan'],
    enemyId: 'lv-bu',
    weiLine: '吕奉先！天下英雄齐聚于此，你纵有赤兔画戟，也难挡大势！',
    enemyLine: '人中吕布，马中赤兔！尔等鼠辈，一并上来受死！',
    outcomeNote: '死斗飞将！识破画戟破绽，额外造成 30 点单挑伤害并获 +35 经验！',
    bonusDamage: 30,
    bonusExp: 35,
  },
  {
    id: 'dongzhuo-xurong',
    stageId: 'dongzhuo-chase',
    title: '荥阳破伏兵',
    weiIds: ['cao-cao', 'xiahou-dun', 'cao-hong'],
    enemyId: 'xu-rong',
    weiLine: '徐荣老贼，休想凭区区伏兵挡我追击之路！',
    enemyLine: '孟德中计矣！荥阳山谷，便是你的葬身之地！',
    outcomeNote: '绝境突围！击溃伏兵阵脚，额外造成 24 点单挑伤害并获 +30 经验！',
    bonusDamage: 24,
    bonusExp: 30,
  },
  {
    id: 'qingzhou-guanhai',
    stageId: 'qingzhou',
    title: '青州恶来破敌',
    weiIds: ['dian-wei', 'xiahou-dun', 'cao-cao'],
    enemyId: 'guan-hai',
    weiLine: '好个魁梧贼酋！正合我双铁戟一战！',
    enemyLine: '青州百万黄巾，岂惧你区区曹军！',
    outcomeNote: '力压千钧！击碎贼首阵势，额外造成 28 点单挑伤害并获 +30 经验！',
    bonusDamage: 28,
    bonusExp: 30,
  },
  {
    id: 'xuzhou-taoqian',
    stageId: 'xuzhou',
    title: '徐州城下对峙',
    weiIds: ['cao-cao', 'dian-wei', 'xiahou-dun'],
    enemyId: 'tao-qian',
    weiLine: '陶恭祖，纵容部下害我尊父，今日必讨血债！',
    enemyLine: '孟德息怒，老夫实非本意……既兵临城下，唯有一战！',
    outcomeNote: '势如破竹！动摇守军军心，额外造成 25 点单挑伤害并获 +30 经验！',
    bonusDamage: 25,
    bonusExp: 30,
  },
];

export function findStageDuel(
  stageId: string,
  unitA: { defId: string; faction: string },
  unitB: { defId: string; faction: string },
): DuelDef | undefined {
  const wei = unitA.faction === 'cao' ? unitA : unitB.faction === 'cao' ? unitB : undefined;
  const enemy = unitA.faction === 'enemy' ? unitA : unitB.faction === 'enemy' ? unitB : undefined;
  if (!wei || !enemy) return undefined;
  return CHAPTER_1_DUELS.find(
    (d) => d.stageId === stageId && d.enemyId === enemy.defId && d.weiIds.includes(wei.defId),
  );
}
