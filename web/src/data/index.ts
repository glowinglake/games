/**
 * 数据包入口 —— 1998《三國志曹操傳》复刻数据包。
 *
 * 统一 re-export 并提供按 id / 地形字符 的查找表（纯数据、无副作用、无 React/DOM）。
 * 约定见 docs/DATA-CONTRACT.md §1。
 */
import type { ClassDef, ItemDef, TacticDef, TerrainDef, UnitDef } from '../core/types';
import { CLASSES } from './classes';
import { ITEMS } from './items';
import { TACTICS } from './tactics';
import { TERRAINS } from './terrain';
import { UNITS } from './units';

export * from './classes';
export * from './units';
export * from './tactics';
export * from './items';
export * from './terrain';

function indexById<T extends { id: string }>(items: readonly T[]): Record<string, T> {
  const out: Record<string, T> = {};
  for (const item of items) {
    out[item.id] = item;
  }
  return out;
}

export const CLASSES_BY_ID: Record<string, ClassDef> = indexById(CLASSES);
export const UNITS_BY_ID: Record<string, UnitDef> = indexById(UNITS);
export const TACTICS_BY_ID: Record<string, TacticDef> = indexById(TACTICS);
export const ITEMS_BY_ID: Record<string, ItemDef> = indexById(ITEMS);
export const TERRAINS_BY_ID: Record<string, TerrainDef> = indexById(TERRAINS);

export const TERRAIN_BY_CHAR: Record<string, TerrainDef> = (() => {
  const out: Record<string, TerrainDef> = {};
  for (const terrain of TERRAINS) {
    out[terrain.char] = terrain;
  }
  return out;
})();
