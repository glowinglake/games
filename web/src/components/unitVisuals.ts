import type { CSSProperties } from 'react';
import type { Unit } from '../types/Unit';

export type UnitFacing = 'down' | 'up' | 'left' | 'right';

const GENERATED_ASSET_ROOT = '/assets/units/generated-sanguo';

type CharacterSlug =
    | 'cao-cao'
    | 'xiahou-dun'
    | 'zhang-liao'
    | 'liu-bei'
    | 'guan-yu'
    | 'zhao-yun'
    | 'zhuge-liang'
    | 'sun-quan'
    | 'zhou-yu'
    | 'lu-bu';

export const defaultFacingFor = (unit: Unit): UnitFacing => (unit.owner === 'enemy' ? 'left' : 'down');

export const movementFacing = (from: [number, number], to: [number, number]): UnitFacing => {
    const [fromX, fromY] = from;
    const [toX, toY] = to;
    if (toX > fromX) return 'right';
    if (toX < fromX) return 'left';
    if (toY < fromY) return 'up';
    return 'down';
};

export const facingToward = (
    from: [number, number],
    to: [number, number],
    fallback: UnitFacing,
): UnitFacing => (from[0] === to[0] && from[1] === to[1] ? fallback : movementFacing(from, to));

export const facingFromPath = (path: [number, number][], visualTile: [number, number], fallback: UnitFacing): UnitFacing => {
    const index = path.findIndex(([x, y]) => x === visualTile[0] && y === visualTile[1]);
    if (index >= 0 && path[index + 1]) return movementFacing(path[index], path[index + 1]);
    if (index > 0) return movementFacing(path[index - 1], path[index]);
    if (path.length >= 2) return movementFacing(path[0], path[1]);
    return fallback;
};

export const characterSlugForUnit = (unit: Unit): CharacterSlug => {
    const normalizedName = unit.name.toLowerCase().replaceAll(/[^a-z]+/g, ' ').trim();
    if (normalizedName.includes('cao')) return 'cao-cao';
    if (normalizedName.includes('xiahou')) return 'xiahou-dun';
    if (normalizedName.includes('zhang liao')) return 'zhang-liao';
    if (normalizedName.includes('liu bei')) return 'liu-bei';
    if (normalizedName.includes('guan')) return 'guan-yu';
    if (normalizedName.includes('zhao')) return 'zhao-yun';
    if (normalizedName.includes('zhuge')) return 'zhuge-liang';
    if (normalizedName.includes('sun')) return 'sun-quan';
    if (normalizedName.includes('zhou')) return 'zhou-yu';
    if (normalizedName.includes('lu bu')) return 'lu-bu';
    if (unit.owner === 'enemy') return unit.classType.toLowerCase().includes('cavalry') ? 'lu-bu' : 'zhang-liao';
    return 'liu-bei';
};

export const unitSpritePath = (unit: Unit, facing = defaultFacingFor(unit)): string =>
    `${GENERATED_ASSET_ROOT}/${characterSlugForUnit(unit)}/${facing}.png`;

export const unitVisualStyle = (unit: Unit, facing = defaultFacingFor(unit)): CSSProperties => ({
    '--unit-sprite-image': `url("${unitSpritePath(unit, facing)}")`,
    ...(unit.name.toLowerCase() === 'gate guard'
        ? {
            '--unit-sprite-scale': '1.55',
            '--unit-sprite-stretch-y': '1.35',
        }
        : {}),
}) as CSSProperties;
