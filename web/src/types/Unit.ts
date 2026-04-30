export interface UnitStats {
    [key: string]: number;
}

export interface Unit {
    id: string;
    name: string;
    class_type: string;
    stats: UnitStats;
    level: number;
    exp: number;
    equipment: string[];
    position: [number, number]; // Tuple [x, y]
    owner: 'player' | 'enemy';
    has_acted?: boolean;
}

export interface General extends Unit {
    loyalty: number;
    skills: string[];
}
