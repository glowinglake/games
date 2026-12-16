/**
 * 整备（军备）系统的纯逻辑：商店目录、价格、装备适配与结果类型。
 * 状态变更由 Campaign 的方法完成（见 core/campaign.ts）。
 *
 * 原版商店价格表未公开（研究 §8-11），这里的价格是按装备档位/加值推算的近似值；
 * 果子/印绶上架同样是为可玩性做的近似（原版果子主要由卖满级装备获得）。
 */
import { ITEMS_BY_ID } from '../data';
import type { ItemDef, Unit } from './types';
import { classOf } from './unit';

export interface ActionResult {
  ok: boolean;
  message: string;
}

export type EquipSlot = 'weapon' | 'armor' | 'accessory';

/** Ordinary gear available by chapter progression (tier 1 -> 2 -> 3). */
const GEAR_TIERS: Record<1 | 2 | 3, string[]> = {
  1: [
    'short-sword',
    'short-spear',
    'duan-gong',
    'mu-gun',
    'zhu-shan',
    'shi-zhi-bao-jian',
    'mu-zhi-tou-shi-che',
    'leather-armor',
    'bu-yi',
    'pi-dun',
    'pi-kui',
    'bu-shou-tao',
    'fang-jin',
    'pi-zhi-ma-kai',
  ],
  2: [
    'da-jian',
    'chang-qiang',
    'da-gong',
    'tong-gun',
    'jun-shan',
    'tong-zhi-bao-jian',
    'tong-zhi-tou-shi-che',
    'tong-kai',
    'pi-yi',
    'tong-dun',
    'tong-kui',
    'pi-shou-tao',
    'guan-jin',
    'tong-zhi-ma-kai',
  ],
  3: [
    'gang-jian',
    'gang-qiang',
    'tie-gong',
    'tie-gun',
    'tie-shan',
    'tie-zhi-bao-jian',
    'tie-zhi-tou-shi-che',
    'tie-kai',
    'zhan-dou-fu',
  ],
};

const SHOP_CONSUMABLES = [
  'restore-bean',
  'restore-rice',
  'restore-peach',
  'mystery-water',
  'mystery-wine',
  'antidote',
  'stimulant',
  'plaster',
  'cough-medicine',
  'panacea',
  'yin-shou',
  'wu-li-guo',
  'zhi-li-guo',
  'tong-shuai-guo',
  'min-jie-guo',
  'hao-yun-guo',
  'jing-yan-guo',
];

const CONSUMABLE_PRICE: Record<string, number> = {
  'restore-bean': 30,
  'restore-rice': 80,
  'restore-peach': 400,
  'mystery-water': 60,
  'mystery-wine': 160,
  antidote: 40,
  stimulant: 40,
  plaster: 40,
  'cough-medicine': 40,
  panacea: 250,
  'yin-shou': 1200,
  'wu-li-guo': 600,
  'zhi-li-guo': 600,
  'tong-shuai-guo': 600,
  'min-jie-guo': 700,
  'hao-yun-guo': 600,
  'jing-yan-guo': 800,
};

export function shopCatalog(stageIndex: number): string[] {
  const tier: 1 | 2 | 3 = stageIndex <= 1 ? 1 : stageIndex <= 3 ? 2 : 3;
  return [...GEAR_TIERS[tier], ...SHOP_CONSUMABLES];
}

/** Approximate shop price (research does not document original prices). */
export function itemPrice(item: ItemDef): number {
  if (item.price) return item.price;
  if (item.kind === 'promotion') return 1200;
  if (item.kind === 'consumable') return CONSUMABLE_PRICE[item.id] ?? 50;
  const values = Object.values(item.bonus ?? {}).filter(
    (value): value is number => typeof value === 'number',
  );
  const bonus = values.length ? Math.max(...values) : 0;
  if (item.kind === 'accessory') return bonus ? 120 + bonus * 10 : 200;
  return 100 + bonus * 8;
}

export function sellPrice(item: ItemDef): number {
  return Math.max(1, Math.floor(itemPrice(item) / 2));
}

export function equipmentSlotFor(item: ItemDef): EquipSlot | null {
  if (item.kind === 'weapon') return 'weapon';
  if (item.kind === 'armor') return 'armor';
  if (item.kind === 'accessory') return 'accessory';
  return null;
}

/** Weapon type must match the class; armour/accessories fit everyone. */
export function canEquip(unit: Unit, item: ItemDef): boolean {
  if (item.kind === 'weapon') {
    const weapon = classOf(unit).weapon;
    return weapon !== 'none' && weapon === item.weaponType;
  }
  return item.kind === 'armor' || item.kind === 'accessory';
}

export function shopItem(itemId: string): ItemDef | undefined {
  return ITEMS_BY_ID[itemId];
}
