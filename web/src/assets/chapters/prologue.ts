import type { Chapter } from '../../types/Game';
import { makePlainTiles } from './mapTiles';

export const prologueChapter: Chapter = {
    id: 'demo-1',
    title: 'Prologue',
    description: 'First tactical test chapter.',
    grid: {
        map: {
            id: 'demo-8x8',
            width: 8,
            height: 8,
            backgroundImage: '/assets/chapters/prologue/prologue-river-field.png',
            tiles: makePlainTiles(8, 8),
        },
        maxTurns: 10,
        friendUnits: [
            { unitId: 'hero1', position: [2, 2] },
            { unitId: 'hero2', position: [3, 2] },
        ],
        enemyUnits: [
            { unitId: 'enemy1', position: [6, 6] },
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
};
