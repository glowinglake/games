import type { Family, TerrainDef } from './types';

/** Terrain movement cost for a class family. */
export function moveCostFor(terrain: TerrainDef, family: Family): number {
  return terrain.moveCostByFamily?.[family] ?? terrain.moveCost;
}

/** Terrain attack / defence multipliers for a class family. */
export function terrainMods(
  terrain: TerrainDef,
  family: Family,
): { atkMul: number; defMul: number } {
  return {
    atkMul: terrain.atkMulByFamily?.[family] ?? terrain.atkMul,
    defMul: terrain.defMulByFamily?.[family] ?? terrain.defMul,
  };
}
