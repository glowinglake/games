import { CHAPTERS } from '../assets/chapters';
import { createUnitsFromPlacements } from './unitRoster';
import type { Chapter } from '../types/Game';
import type { Unit } from '../types/Unit';

export const DEMO_CHAPTERS: Chapter[] = CHAPTERS;

export const getChapterById = (chapterId: string): Chapter | undefined =>
    DEMO_CHAPTERS.find((chapter) => chapter.id === chapterId);

export const cloneChapterUnits = (chapter: Chapter): { playerUnits: Unit[]; enemyUnits: Unit[] } => ({
    playerUnits: createUnitsFromPlacements(chapter.grid.friendUnits, 'player'),
    enemyUnits: createUnitsFromPlacements(chapter.grid.enemyUnits, 'enemy'),
});
