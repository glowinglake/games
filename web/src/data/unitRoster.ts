import unitTraitsJson from '../assets/chapters/unit-traits.json';
import type { ChapterUnitPlacement } from '../types/Game';
import type { Unit, UnitOwner, UnitTraits } from '../types/Unit';

export const defaultUnitTraitsById = unitTraitsJson as Record<string, UnitTraits>;

export const createUnitFromPlacement = (
    placement: ChapterUnitPlacement,
    owner: UnitOwner,
    unitTraitsById: Record<string, UnitTraits> = defaultUnitTraitsById,
): Unit => {
    const traits = unitTraitsById[placement.unitId];
    if (!traits) {
        throw new Error(`Missing unit traits for "${placement.unitId}".`);
    }

    return {
        ...traits,
        stats: {
            ...traits.stats,
            maxHp: traits.stats.maxHp ?? traits.stats.hp,
            maxMp: traits.stats.maxMp ?? traits.stats.mp,
        },
        equipment: [...traits.equipment],
        skills: traits.skills ? [...traits.skills] : undefined,
        position: [placement.position[0], placement.position[1]],
        owner,
        actionState: 'not_yet',
    };
};

export const createUnitsFromPlacements = (
    placements: ChapterUnitPlacement[],
    owner: UnitOwner,
    unitTraitsById: Record<string, UnitTraits> = defaultUnitTraitsById,
): Unit[] => placements.map((placement) => createUnitFromPlacement(placement, owner, unitTraitsById));
