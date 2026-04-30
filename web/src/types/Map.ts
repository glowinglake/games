export interface Tile {
    terrain_type: string;
    movement_cost: number;
    defense_bonus: number;
}

export interface MapData {
    id: string;
    width: number;
    height: number;
    tiles: Tile[][];
    initial_units: any[]; // Using any[] for now, mirroring Python's List[Dict[str, Any]]
}
