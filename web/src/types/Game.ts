import type { GameEvent } from './Event';
import type { MapData } from './Map';
import type { Unit } from './Unit';

export type GameMode = 'menu' | 'play' | 'save' | 'grid';
export type TurnPhase = 'player' | 'enemy';
export type UnitCommand = 'attack' | 'cast' | 'stay' | 'cancel';

export interface GridConfig {
    map: MapData;
    maxTurns: number;
    playerUnits: Unit[];
    enemyUnits: Unit[];
}

export interface Chapter {
    id: string;
    title: string;
    description: string;
    grid: GridConfig;
    events: GameEvent[];
    defaultNextChapterId?: string;
}

export interface ContextMenuState {
    visible: boolean;
    tile: [number, number] | null;
    canAttack: boolean;
}

export interface SaveSlot {
    name: string;
    savedAt: string;
}

export interface SerializableGameState {
    currentChapterId: string;
    visitedChapters: string[];
    unlockedChapters: string[];
    coins: number;
    playerUnits: Unit[];
    enemyUnits: Unit[];
    turnPhase: TurnPhase;
    gridCurrentTurn: number;
    message: string;
}
