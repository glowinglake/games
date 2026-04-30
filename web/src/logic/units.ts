import type { Unit } from '../types/Unit';

export const cloneUnit = (unit: Unit): Unit => ({
    ...unit,
    stats: { ...unit.stats },
    equipment: [...unit.equipment],
    position: [unit.position[0], unit.position[1]],
    skills: unit.skills ? [...unit.skills] : undefined,
});
