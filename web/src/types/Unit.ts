export type UnitOwner = 'player' | 'enemy';

export type UnitActionState =
    | 'not_yet'
    | 'selected'
    | 'moved_pending'
    | 'attack_pending'
    | 'done';

export interface UnitStats {
    hp: number;
    mp: number;
    attack: number;
    defense: number;
    move: number;
    spirit?: number;
}

export interface Unit {
    id: string;
    name: string;
    classType: string;
    stats: UnitStats;
    level: number;
    exp: number;
    equipment: string[];
    position: [number, number];
    owner: UnitOwner;
    actionState: UnitActionState;
    loyalty?: number;
    skills?: string[];
}
