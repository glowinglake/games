import type { Chapter } from '../../types/Game';
import { chapterTwo } from './chapter2';
import { prologueChapter } from './prologue';

export const CHAPTERS: Chapter[] = [
    prologueChapter,
    chapterTwo,
];
