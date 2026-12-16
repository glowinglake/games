import type { Chapter } from '../../types/Game';
import { makePlainTiles } from './mapTiles';

export const chapterTwo: Chapter = {
    id: 'demo-2',
    title: 'Chapter 2',
    description: 'A placeholder chapter unlocked after the demo victory.',
    grid: {
        map: {
            id: 'demo-2-8x8',
            width: 8,
            height: 8,
            tiles: makePlainTiles(8, 8),
        },
        maxTurns: 12,
        friendUnits: [
            { unitId: 'hero1', position: [1, 1] },
        ],
        enemyUnits: [
            { unitId: 'gateGuard', position: [6, 6] },
        ],
    },
    events: [],
    defaultNextChapterId: 'demo-2',
};
