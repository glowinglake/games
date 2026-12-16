import type { GameEvent } from './Event';
import type { MapData } from './Map';
import type { Unit } from './Unit';

export interface ChapterUnitPlacement {
    unitId: string;
    position: [number, number];
}

export type GameMode = 'menu' | 'play' | 'save' | 'grid';
export type TurnPhase = 'player' | 'enemy';
export type UnitCommand = 'attack' | 'cast' | 'stay' | 'cancel';

export interface GridConfig {
    map: MapData;
    maxTurns: number;
    friendUnits: ChapterUnitPlacement[];
    enemyUnits: ChapterUnitPlacement[];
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

export interface MovementAnimation {
    id: number;
    unitId: string;
    path: [number, number][];
}

export interface AttackAnimation {
    id: number;
    attackerId: string;
    defenderId: string;
    from: [number, number];
    to: [number, number];
    delayMs?: number;
}

export type BattleResult = 'victory' | 'defeat';

export interface BattleOutcome {
    result: BattleResult;
    chapterId: string;
    title: string;
    message: string;
    nextChapterId: string;
    nextChapterTitle: string;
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
