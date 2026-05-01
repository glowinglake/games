import type { SerializableGameState } from '../src/types/Game';
import type { MapData, Tile } from '../src/types/Map';
import type { Unit } from '../src/types/Unit';

class MemoryStorage {
    private readonly data = new Map<string, string>();

    get length() {
        return this.data.size;
    }

    clear() {
        this.data.clear();
    }

    getItem(key: string) {
        return this.data.get(key) ?? null;
    }

    key(index: number) {
        return [...this.data.keys()][index] ?? null;
    }

    removeItem(key: string) {
        this.data.delete(key);
    }

    setItem(key: string, value: string) {
        this.data.set(key, value);
    }
}

export const installMockWindow = () => {
    const localStorage = new MemoryStorage() as Storage;
    Object.defineProperty(globalThis, 'window', {
        configurable: true,
        value: { localStorage },
        writable: true,
    });
    return localStorage;
};

export const makeTiles = (width: number, height: number): Tile[][] =>
    Array.from({ length: height }, () =>
        Array.from({ length: width }, () => ({
            terrainType: 'plain',
            movementCost: 1,
            defenseBonus: 0,
        })),
    );

export const makeMap = (width = 8, height = 8): MapData => ({
    id: `test-${width}x${height}`,
    width,
    height,
    tiles: makeTiles(width, height),
});

export const makeUnit = (overrides: Partial<Unit> = {}): Unit => ({
    id: 'unit',
    name: 'Unit',
    classType: 'Infantry',
    stats: { hp: 20, maxHp: 20, mp: 5, maxMp: 5, attack: 7, defense: 2, move: 3, spirit: 1 },
    level: 1,
    exp: 0,
    equipment: [],
    position: [0, 0],
    owner: 'player',
    actionState: 'not_yet',
    ...overrides,
});

export const baseSaveState = (): SerializableGameState => ({
    currentChapterId: 'demo-1',
    visitedChapters: [],
    unlockedChapters: ['demo-1'],
    coins: 0,
    playerUnits: [makeUnit({ id: 'hero1', name: 'Cao Cao', position: [2, 2] })],
    enemyUnits: [makeUnit({ id: 'enemy1', name: 'Rebel', owner: 'enemy', position: [6, 6] })],
    turnPhase: 'player',
    gridCurrentTurn: 1,
    message: 'Saved test state.',
});

export const hasTile = (tiles: [number, number][], x: number, y: number) =>
    tiles.some(([tileX, tileY]) => tileX === x && tileY === y);
