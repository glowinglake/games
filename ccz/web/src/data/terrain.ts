/**
 * 地形表 —— 1998《三國志曹操傳》复刻数据包。
 *
 * 数据来源：../sosoden-research/01-gameplay.md §2.2（地形移动消耗/攻防倍率/职业特化）
 * 与 docs/DATA-CONTRACT.md §1.5（14 地形、字符、恢复地形、水地形）。
 *
 * 1:1 文档数值：
 * - 倍率档位：★=1.2、◎=1.1、○=1.0、△=0.9、×=0.8（研究 §2.2 表）。
 * - 移动消耗：平原/草原/桥梁全 1；树林 骑马系2其余1；荒地 骑马系2其余1；
 *   山地 贼兵1/骑马系3/其余2；浅滩 武术家·舞娘1其余2；大河 步兵·弓兵·炮车·武术家·舞娘1其余2；
 *   城内 全1；民居 骑马系3其余2。
 * - 职业特化按研究表逐项写入 atkMulByFamily / defMulByFamily。
 * - 浅滩/大河 water=true；城墙 blocked。
 *
 * 近似值（研究未给出确切数字，文件头统一说明；TerrainDef 无 desc 字段）：
 * - 兵营/关隘/宝物库的攻防倍率（研究只说「全职业加成相同」而未给档位，此处取 defMul 1.1）。
 * - 恢复地形的回复量（研究只说每回合回复 HP/MP，未给数值，此处 healHp=10 / healMp=5）。
 * - 关隘：研究列出的恢复地形为「兵营/鹿砦/宝物库」，本作 14 地形表以「关隘」对应，
 *   按 contract §1.5 也设为恢复地形。
 * 另：研究中的雪原/沼泽/鹿砦/城池/树木等图块不在本作 14 地形包内，相关特化（如雪原、
 * 沼泽）未收录，火/水策略的地形限制中相应地形也一并略去。
 */
import type { TerrainDef } from '../core/types';

/** 骑马系（研究 §2.2 将「群雄」也归入骑马系）。 */
const MOUNTED = {
  lord: 2,
  cavalry: 2,
  horseArcher: 2,
  horseStrategist: 2,
} as const;

const MOUNTED_PLAIN = {
  lord: 1.1,
  cavalry: 1.1,
  horseArcher: 1.1,
  horseStrategist: 1.1,
} as const;

export const TERRAINS: TerrainDef[] = [
  {
    id: 'plain',
    name: '平原',
    char: '.',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.0,
    atkMulByFamily: MOUNTED_PLAIN,
    defMulByFamily: MOUNTED_PLAIN,
  },
  {
    id: 'grass',
    name: '草原',
    char: ',',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.0,
    atkMulByFamily: MOUNTED_PLAIN,
    defMulByFamily: MOUNTED_PLAIN,
  },
  {
    id: 'forest',
    name: '树林',
    char: 'f',
    moveCost: 1,
    moveCostByFamily: MOUNTED,
    atkMul: 1.0,
    defMul: 1.0,
    atkMulByFamily: {
      bandit: 1.2,
      taoist: 1.2,
      lord: 0.9,
      cavalry: 0.9,
      horseArcher: 0.9,
      horseStrategist: 0.9,
      siege: 0.9,
    },
    defMulByFamily: {
      bandit: 1.2,
      taoist: 1.2,
      lord: 0.9,
      cavalry: 0.9,
      horseArcher: 0.9,
      horseStrategist: 0.9,
      siege: 0.9,
    },
  },
  {
    id: 'mountain',
    name: '山地',
    char: 'm',
    moveCost: 2,
    moveCostByFamily: { bandit: 1, lord: 3, cavalry: 3, horseArcher: 3, horseStrategist: 3 },
    atkMul: 0.8,
    defMul: 0.8,
    atkMulByFamily: {
      bandit: 1.2,
      taoist: 1.2,
      infantry: 1.0,
      archer: 1.0,
      martial: 0.9,
      dancer: 0.9,
    },
    defMulByFamily: {
      bandit: 1.2,
      taoist: 1.2,
      infantry: 1.0,
      archer: 1.0,
      martial: 0.9,
      dancer: 0.9,
    },
  },
  {
    id: 'wasteland',
    name: '荒地',
    char: 'w',
    moveCost: 1,
    moveCostByFamily: MOUNTED,
    atkMul: 0.9,
    defMul: 0.9,
    atkMulByFamily: { bandit: 1.2, taoist: 1.2, infantry: 1.0, archer: 1.0, martial: 1.0 },
    defMulByFamily: { bandit: 1.2, taoist: 1.2, infantry: 1.0, archer: 1.0, martial: 1.0 },
  },
  {
    id: 'shallow',
    name: '浅滩',
    char: 's',
    moveCost: 2,
    moveCostByFamily: { martial: 1, dancer: 1 },
    atkMul: 1.0,
    defMul: 1.0,
    atkMulByFamily: {
      dancer: 1.2,
      lord: 0.9,
      cavalry: 0.9,
      horseArcher: 0.9,
      horseStrategist: 0.9,
      taoist: 0.9,
      siege: 0.8,
      bandit: 0.8,
    },
    defMulByFamily: {
      dancer: 1.2,
      lord: 0.9,
      cavalry: 0.9,
      horseArcher: 0.9,
      horseStrategist: 0.9,
      taoist: 0.9,
      siege: 0.8,
      bandit: 0.8,
    },
    water: true,
  },
  {
    id: 'river',
    name: '大河',
    char: 'r',
    moveCost: 2,
    moveCostByFamily: { infantry: 1, archer: 1, siege: 1, martial: 1, dancer: 1 },
    atkMul: 0.8,
    defMul: 0.8,
    atkMulByFamily: {
      martial: 1.2,
      dancer: 1.2,
      lord: 0.9,
      infantry: 1.0,
      archer: 1.0,
      siege: 1.0,
      fengshui: 1.0,
    },
    defMulByFamily: {
      martial: 1.2,
      dancer: 1.2,
      lord: 0.9,
      infantry: 1.0,
      archer: 1.0,
      siege: 1.0,
      fengshui: 1.0,
    },
    water: true,
  },
  {
    id: 'bridge',
    name: '桥梁',
    char: 'b',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.0,
    atkMulByFamily: {
      lord: 1.1,
      cavalry: 1.1,
      horseArcher: 1.1,
      horseStrategist: 1.1,
      siege: 1.1,
    },
    defMulByFamily: {
      lord: 1.1,
      cavalry: 1.1,
      horseArcher: 1.1,
      horseStrategist: 1.1,
      siege: 1.1,
    },
  },
  {
    id: 'city',
    name: '城内',
    char: 'c',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.0,
    atkMulByFamily: { infantry: 1.1, archer: 1.1, siege: 1.1 },
    defMulByFamily: { infantry: 1.1, archer: 1.1, siege: 1.1 },
  },
  {
    id: 'house',
    name: '民居',
    char: 'h',
    moveCost: 2,
    moveCostByFamily: { lord: 3, cavalry: 3, horseArcher: 3, horseStrategist: 3 },
    atkMul: 1.1,
    defMul: 1.1,
    atkMulByFamily: { lord: 1.0, siege: 1.0, cavalry: 0.9, horseArcher: 0.9, horseStrategist: 0.9 },
    defMulByFamily: { lord: 1.0, siege: 1.0, cavalry: 0.9, horseArcher: 0.9, horseStrategist: 0.9 },
  },
  {
    id: 'camp',
    name: '兵营',
    char: 'p',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.1,
    healHp: 10,
    healMp: 5,
  },
  {
    id: 'tower',
    name: '关隘',
    char: 't',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.1,
    healHp: 10,
    healMp: 5,
  },
  {
    id: 'treasure',
    name: '宝物库',
    char: 'v',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.1,
    healHp: 10,
    healMp: 5,
  },
  {
    id: 'wall',
    name: '城墙',
    char: '#',
    moveCost: 1,
    atkMul: 1.0,
    defMul: 1.0,
    blocked: true,
  },
];
