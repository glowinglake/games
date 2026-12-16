import type { Tile } from '../../types/Map';

export const makePlainTiles = (width: number, height: number): Tile[][] =>
    Array.from({ length: height }, () =>
        Array.from({ length: width }, () => ({
            terrainType: 'plain',
            movementCost: 1,
            defenseBonus: 0,
        })),
    );
