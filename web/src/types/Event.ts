export type EventTriggerPoint = 'onStart' | 'onVictory';

export type EventAction =
    | { type: 'addCoins'; amount: number }
    | { type: 'unlockChapter'; chapterId: string }
    | { type: 'jumpToChapter'; chapterId: string }
    | { type: 'skipNextChapter' };

export interface GameEvent {
    id: string;
    triggerPoint: EventTriggerPoint;
    dialogue?: Array<{
        speaker: string;
        text: string;
    }>;
    actions: EventAction[];
}
