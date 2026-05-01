import type { Chapter } from '../types/Game';
import type { Tile } from '../types/Map';
import type { Unit } from '../types/Unit';
import { cloneUnit } from '../logic/units';

const makeTiles = (width: number, height: number): Tile[][] =>
    Array.from({ length: height }, () =>
        Array.from({ length: width }, () => ({
            terrainType: 'plain',
            movementCost: 1,
            defenseBonus: 0,
        })),
    );

const createUnit = (unit: Omit<Unit, 'actionState'>): Unit => ({
    ...unit,
    stats: {
        ...unit.stats,
        maxHp: unit.stats.maxHp ?? unit.stats.hp,
        maxMp: unit.stats.maxMp ?? unit.stats.mp,
    },
    actionState: 'not_yet',
});

export const DEMO_CHAPTERS: Chapter[] = [
    {
        id: 'demo-1',
        title: 'Prologue',
        description: 'First tactical test chapter.',
        grid: {
            map: {
                id: 'demo-8x8',
                width: 8,
                height: 8,
                tiles: makeTiles(8, 8),
            },
            maxTurns: 10,
            playerUnits: [
                createUnit({
                    id: 'hero1',
                    name: 'Cao Cao',
                    classType: 'Cavalry',
                    stats: { hp: 30, mp: 10, attack: 10, defense: 2, move: 5, spirit: 1 },
                    level: 1,
                    exp: 0,
                    equipment: [],
                    position: [2, 2],
                    owner: 'player',
                    loyalty: 100,
                    skills: [],
                }),
                createUnit({
                    id: 'hero2',
                    name: 'Xiahou',
                    classType: 'Infantry',
                    stats: { hp: 24, mp: 8, attack: 8, defense: 3, move: 3, spirit: 1 },
                    level: 1,
                    exp: 0,
                    equipment: [],
                    position: [3, 2],
                    owner: 'player',
                    loyalty: 90,
                    skills: [],
                }),
            ],
            enemyUnits: [
                createUnit({
                    id: 'enemy1',
                    name: 'Rebel',
                    classType: 'Infantry',
                    stats: { hp: 15, mp: 0, attack: 5, defense: 2, move: 3, spirit: 1 },
                    level: 1,
                    exp: 0,
                    equipment: [],
                    position: [6, 6],
                    owner: 'enemy',
                }),
            ],
        },
        events: [
            {
                id: 'startIntro',
                triggerPoint: 'onStart',
                dialogue: [{ speaker: 'Narrator', text: 'This is the beginning...' }],
                actions: [],
            },
            {
                id: 'winDemo',
                triggerPoint: 'onVictory',
                actions: [
                    { type: 'addCoins', amount: 50 },
                    { type: 'unlockChapter', chapterId: 'demo-2' },
                ],
            },
        ],
        defaultNextChapterId: 'demo-2',
    },
    {
        id: 'demo-2',
        title: 'Chapter 2',
        description: 'A placeholder chapter unlocked after the demo victory.',
        grid: {
            map: {
                id: 'demo-2-8x8',
                width: 8,
                height: 8,
                tiles: makeTiles(8, 8),
            },
            maxTurns: 12,
            playerUnits: [
                createUnit({
                    id: 'hero1',
                    name: 'Cao Cao',
                    classType: 'Cavalry',
                    stats: { hp: 30, mp: 10, attack: 10, defense: 2, move: 5, spirit: 1 },
                    level: 1,
                    exp: 0,
                    equipment: [],
                    position: [1, 1],
                    owner: 'player',
                    loyalty: 100,
                    skills: [],
                }),
            ],
            enemyUnits: [
                createUnit({
                    id: 'enemy1',
                    name: 'Gate Guard',
                    classType: 'Infantry',
                    stats: { hp: 20, mp: 0, attack: 6, defense: 3, move: 3, spirit: 1 },
                    level: 2,
                    exp: 0,
                    equipment: [],
                    position: [6, 6],
                    owner: 'enemy',
                }),
            ],
        },
        events: [],
        defaultNextChapterId: 'demo-2',
    },
];

export const getChapterById = (chapterId: string): Chapter | undefined =>
    DEMO_CHAPTERS.find((chapter) => chapter.id === chapterId);

export const cloneChapterUnits = (chapter: Chapter): Pick<Chapter['grid'], 'playerUnits' | 'enemyUnits'> => ({
    playerUnits: chapter.grid.playerUnits.map(cloneUnit),
    enemyUnits: chapter.grid.enemyUnits.map(cloneUnit),
});
