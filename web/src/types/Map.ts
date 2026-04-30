export interface Tile {
    terrainType: string;
    movementCost: number;
    defenseBonus: number;
}

export interface MapData {
    id: string;
    width: number;
    height: number;
    tiles: Tile[][];
}
