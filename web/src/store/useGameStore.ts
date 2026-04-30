import { create } from 'zustand';
import { cloneChapterUnits, DEMO_CHAPTERS, getChapterById } from '../data/demoGame';
import { Battle, tileKey } from '../logic/Battle';
import { listSaveSlots, loadSaveSlot, saveToSlot } from '../logic/saves';
import { cloneUnit } from '../logic/units';
import type { EventAction } from '../types/Event';
import type {
    Chapter,
    ContextMenuState,
    GameMode,
    SaveSlot,
    SerializableGameState,
    TurnPhase,
    UnitCommand,
} from '../types/Game';
import type { MapData } from '../types/Map';
import type { Unit } from '../types/Unit';

const DEFAULT_CHAPTER_ID = 'demo-1';

interface GameStore {
    mode: GameMode;
    chapters: Chapter[];
    currentChapterId: string;
    currentMap: MapData;
    coins: number;
    visitedChapters: string[];
    unlockedChapters: string[];
    playerUnits: Unit[];
    enemyUnits: Unit[];
    turnPhase: TurnPhase;
    gridCurrentTurn: number;
    gridMaxTurns: number;
    selectedUnitId: string | null;
    selectedUnitSnapshot: Unit | null;
    reachableTiles: [number, number][];
    attackableTiles: [number, number][];
    attackPreviewTiles: [number, number][];
    hoveredTile: [number, number] | null;
    contextMenu: ContextMenuState;
    message: string;
    saveSlots: SaveSlot[];

    startNewGame: () => void;
    loadSave: (slotName: string) => void;
    saveGame: (slotName: string) => void;
    refreshSaveSlots: () => void;
    enterGrid: () => void;
    exitGrid: () => void;
    selectUnit: (id: string) => void;
    moveSelectedUnit: (x: number, y: number) => void;
    chooseAction: (action: UnitCommand) => void;
    confirmAttackAt: (x: number, y: number) => void;
    cancelAction: () => void;
    endTurn: () => void;
    handleHoverTile: (x: number, y: number) => void;
    clearHover: () => void;
}

const allUnits = (state: Pick<GameStore, 'playerUnits' | 'enemyUnits'>): Unit[] => [
    ...state.playerUnits,
    ...state.enemyUnits,
];

const activeUnitsKey = (phase: TurnPhase): 'playerUnits' | 'enemyUnits' =>
    phase === 'player' ? 'playerUnits' : 'enemyUnits';

const resetUnitsForPhase = (units: Unit[], phase: TurnPhase): Unit[] =>
    units.map((unit) =>
        unit.owner === phase
            ? { ...unit, actionState: 'not_yet' }
            : unit,
    );

const emptyContextMenu = (): ContextMenuState => ({
    visible: false,
    tile: null,
    canAttack: false,
});

const initialChapter = getChapterById(DEFAULT_CHAPTER_ID) ?? DEMO_CHAPTERS[0];

const serializeState = (state: GameStore): SerializableGameState => ({
    currentChapterId: state.currentChapterId,
    visitedChapters: state.visitedChapters,
    unlockedChapters: state.unlockedChapters,
    coins: state.coins,
    playerUnits: state.playerUnits,
    enemyUnits: state.enemyUnits,
    turnPhase: state.turnPhase,
    gridCurrentTurn: state.gridCurrentTurn,
    message: state.message,
});

const applyEventActions = (
    state: Pick<GameStore, 'coins' | 'unlockedChapters' | 'currentChapterId'>,
    actions: EventAction[],
): Pick<GameStore, 'coins' | 'unlockedChapters' | 'currentChapterId'> => {
    let coins = state.coins;
    let unlockedChapters = [...state.unlockedChapters];
    let currentChapterId = state.currentChapterId;

    actions.forEach((action) => {
        if (action.type === 'addCoins') {
            coins += action.amount;
        } else if (action.type === 'unlockChapter') {
            if (!unlockedChapters.includes(action.chapterId)) {
                unlockedChapters = [...unlockedChapters, action.chapterId];
            }
        } else if (action.type === 'jumpToChapter') {
            currentChapterId = action.chapterId;
        }
    });

    return { coins, unlockedChapters, currentChapterId };
};

const hydrateChapterState = (chapterId: string) => {
    const chapter = getChapterById(chapterId) ?? initialChapter;
    const units = cloneChapterUnits(chapter);
    return {
        currentChapterId: chapter.id,
        currentMap: chapter.grid.map,
        gridMaxTurns: chapter.grid.maxTurns,
        playerUnits: units.playerUnits,
        enemyUnits: units.enemyUnits,
    };
};

const setSelectedUnit = (units: Unit[], unitId: string, updater: (unit: Unit) => Unit): Unit[] =>
    units.map((unit) => (unit.id === unitId ? updater(unit) : unit));

const clearTransientSelection = (state: Pick<GameStore, 'playerUnits' | 'enemyUnits'>): Pick<GameStore, 'playerUnits' | 'enemyUnits'> => ({
    playerUnits: state.playerUnits.map((unit) =>
        unit.actionState === 'selected'
            ? { ...unit, actionState: 'not_yet' }
            : unit,
    ),
    enemyUnits: state.enemyUnits.map((unit) =>
        unit.actionState === 'selected'
            ? { ...unit, actionState: 'not_yet' }
            : unit,
    ),
});

const isTileInList = (tile: [number, number], tiles: [number, number][]): boolean =>
    tiles.some((candidate) => tileKey(candidate) === tileKey(tile));

const hasPendingAction = (state: Pick<GameStore, 'selectedUnitId' | 'contextMenu' | 'playerUnits' | 'enemyUnits'>): boolean =>
    Boolean(state.selectedUnitId) ||
    state.contextMenu.visible ||
    allUnits(state).some((unit) =>
        unit.actionState === 'selected' ||
        unit.actionState === 'moved_pending' ||
        unit.actionState === 'attack_pending',
    );

const restorePendingSelection = (
    state: Pick<GameStore, 'selectedUnitSnapshot' | 'playerUnits' | 'enemyUnits'>,
): Pick<GameStore, 'playerUnits' | 'enemyUnits'> => {
    if (!state.selectedUnitSnapshot) {
        return clearTransientSelection(state);
    }

    const restoredUnit: Unit = {
        ...cloneUnit(state.selectedUnitSnapshot),
        actionState: 'not_yet',
    };
    const restoreUnit = (unit: Unit) => (unit.id === restoredUnit.id ? restoredUnit : unit);

    return {
        playerUnits: state.playerUnits.map(restoreUnit),
        enemyUnits: state.enemyUnits.map(restoreUnit),
    };
};

const completeVictoryIfNeeded = (state: GameStore): Partial<GameStore> | null => {
    if (state.enemyUnits.some((unit) => unit.stats.hp > 0)) {
        return null;
    }

    const chapter = getChapterById(state.currentChapterId);
    if (!chapter) {
        return {
            mode: 'play',
            message: 'Victory, but the current chapter could not be found.',
        };
    }

    const victoryEvents = chapter.events.filter((event) => event.triggerPoint === 'onVictory');
    const eventResult = victoryEvents.reduce(
        (result, event) => applyEventActions(result, event.actions),
        {
            coins: state.coins,
            unlockedChapters: state.unlockedChapters,
            currentChapterId: state.currentChapterId,
        },
    );

    const chapterChanged = eventResult.currentChapterId !== state.currentChapterId;
    const nextChapterId = chapterChanged
        ? eventResult.currentChapterId
        : chapter.defaultNextChapterId ?? state.currentChapterId;
    const nextChapter = getChapterById(nextChapterId) ?? chapter;

    return {
        ...hydrateChapterState(nextChapter.id),
        mode: 'play',
        coins: eventResult.coins,
        unlockedChapters: eventResult.unlockedChapters.includes(nextChapter.id)
            ? eventResult.unlockedChapters
            : [...eventResult.unlockedChapters, nextChapter.id],
        visitedChapters: state.visitedChapters.includes(chapter.id)
            ? state.visitedChapters
            : [...state.visitedChapters, chapter.id],
        turnPhase: 'player',
        gridCurrentTurn: 1,
        selectedUnitId: null,
        selectedUnitSnapshot: null,
        reachableTiles: [],
        attackableTiles: [],
        attackPreviewTiles: [],
        hoveredTile: null,
        contextMenu: emptyContextMenu(),
        message: `Victory in ${chapter.title}!`,
    };
};

export const useGameStore = create<GameStore>((set, get) => ({
    mode: 'menu',
    chapters: DEMO_CHAPTERS,
    ...hydrateChapterState(DEFAULT_CHAPTER_ID),
    coins: 0,
    visitedChapters: [],
    unlockedChapters: [DEFAULT_CHAPTER_ID],
    turnPhase: 'player',
    gridCurrentTurn: 1,
    selectedUnitId: null,
    selectedUnitSnapshot: null,
    reachableTiles: [],
    attackableTiles: [],
    attackPreviewTiles: [],
    hoveredTile: null,
    contextMenu: emptyContextMenu(),
    message: 'Choose a save or start a new game.',
    saveSlots: listSaveSlots(),

    startNewGame: () => {
        const chapterState = hydrateChapterState(DEFAULT_CHAPTER_ID);
        const chapter = getChapterById(chapterState.currentChapterId);
        const eventResult = chapter
            ? chapter.events
                .filter((event) => event.triggerPoint === 'onStart')
                .reduce(
                    (result, event) => applyEventActions(result, event.actions),
                    { coins: 0, unlockedChapters: [DEFAULT_CHAPTER_ID], currentChapterId: chapter.id },
                )
            : { coins: 0, unlockedChapters: [DEFAULT_CHAPTER_ID], currentChapterId: DEFAULT_CHAPTER_ID };

        set({
            ...hydrateChapterState(eventResult.currentChapterId),
            mode: 'play',
            coins: eventResult.coins,
            visitedChapters: [],
            unlockedChapters: eventResult.unlockedChapters,
            turnPhase: 'player',
            gridCurrentTurn: 1,
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            message: `Chapter started: ${getChapterById(eventResult.currentChapterId)?.title ?? 'Unknown'}`,
        });
    },

    loadSave: (slotName) => {
        const saved = loadSaveSlot(slotName);
        if (!saved) {
            set({ message: `Could not load save "${slotName}".`, saveSlots: listSaveSlots() });
            return;
        }

        const chapterState = hydrateChapterState(saved.currentChapterId);
        set({
            ...chapterState,
            mode: 'play',
            coins: saved.coins,
            visitedChapters: saved.visitedChapters,
            unlockedChapters: saved.unlockedChapters,
            playerUnits: saved.playerUnits,
            enemyUnits: saved.enemyUnits,
            turnPhase: saved.turnPhase,
            gridCurrentTurn: saved.gridCurrentTurn,
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            message: saved.message || `Loaded save "${slotName}".`,
            saveSlots: listSaveSlots(),
        });
    },

    saveGame: (slotName) => {
        const name = slotName.trim();
        if (!name) {
            set({ message: 'Enter a save name before saving.' });
            return;
        }

        saveToSlot(name, serializeState(get()));
        set({
            mode: 'play',
            message: `Saved "${name}".`,
            saveSlots: listSaveSlots(),
        });
    },

    refreshSaveSlots: () => {
        set({ saveSlots: listSaveSlots() });
    },

    enterGrid: () => {
        set((state) => ({
            mode: 'grid',
            turnPhase: 'player',
            playerUnits: resetUnitsForPhase(state.playerUnits, 'player'),
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            message: `Entered grid mode for ${getChapterById(state.currentChapterId)?.title ?? state.currentChapterId}.`,
        }));
    },

    exitGrid: () => {
        const state = get();
        set({
            ...restorePendingSelection(state),
            mode: 'play',
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            message: 'Returned to chapter status.',
        });
    },

    selectUnit: (id) => {
        const state = get();
        if (state.mode !== 'grid' || state.contextMenu.visible) return;
        if (state.turnPhase !== 'player') {
            set({ message: 'Units can only be selected during Player Turn.' });
            return;
        }

        const unit = allUnits(state).find((candidate) => candidate.id === id);
        if (unit && unit.id === state.selectedUnitId && unit.actionState === 'selected') {
            const attackableTiles = Battle.attackableTiles(unit, allUnits(state), state.currentMap);
            set({
                [activeUnitsKey(state.turnPhase)]: setSelectedUnit(state[activeUnitsKey(state.turnPhase)], unit.id, (selected) => ({
                    ...selected,
                    actionState: 'moved_pending',
                })),
                reachableTiles: [],
                attackableTiles,
                attackPreviewTiles: Battle.adjacentTiles(unit).filter(
                    (tile) =>
                        tile[0] >= 0 &&
                        tile[0] < state.currentMap.width &&
                        tile[1] >= 0 &&
                        tile[1] < state.currentMap.height,
                ),
                contextMenu: {
                    visible: true,
                    tile: unit.position,
                    canAttack: attackableTiles.length > 0,
                },
                message: `Showing actions for ${unit.name}.`,
            } satisfies Partial<GameStore>);
            return;
        }

        if (!unit || unit.owner !== state.turnPhase || unit.actionState !== 'not_yet') {
            set({
                ...clearTransientSelection(state),
                selectedUnitId: null,
                selectedUnitSnapshot: null,
                reachableTiles: [],
                attackableTiles: [],
                attackPreviewTiles: [],
                message: 'No valid unit selected.',
            });
            return;
        }

        const unitKey = activeUnitsKey(state.turnPhase);
        const clearedUnits = clearTransientSelection(state);
        const activeUnits = clearedUnits[unitKey];
        const reachableTiles = Battle.calculateReachableTiles(unit, state.currentMap, allUnits(state));
        set({
            playerUnits: clearedUnits.playerUnits,
            enemyUnits: clearedUnits.enemyUnits,
            [unitKey]: setSelectedUnit(activeUnits, unit.id, (selected) => ({
                ...selected,
                actionState: 'selected',
            })),
            selectedUnitId: unit.id,
            selectedUnitSnapshot: cloneUnit(unit),
            reachableTiles,
            attackableTiles: [],
            attackPreviewTiles: [],
            message: `Selected unit ${unit.name}.`,
        } satisfies Partial<GameStore>);
    },

    moveSelectedUnit: (x, y) => {
        const state = get();
        if (!state.selectedUnitId || state.turnPhase !== 'player') return;

        const destination: [number, number] = [x, y];
        if (!isTileInList(destination, state.reachableTiles)) {
            set({ message: 'Invalid move or cancelled selection.' });
            return;
        }

        const selectedUnit = state.playerUnits.find((unit) => unit.id === state.selectedUnitId);
        if (!selectedUnit) return;
        if (selectedUnit.actionState !== 'selected') {
            set({ message: 'Finish or cancel the current action first.' });
            return;
        }

        const movedUnit: Unit = {
            ...selectedUnit,
            position: destination,
            actionState: 'moved_pending',
        };
        const previewUnits = [
            ...state.playerUnits.map((unit) => (unit.id === movedUnit.id ? movedUnit : unit)),
            ...state.enemyUnits,
        ];
        const attackableTiles = Battle.attackableTiles(movedUnit, previewUnits, state.currentMap);

        set({
            playerUnits: state.playerUnits.map((unit) => (unit.id === movedUnit.id ? movedUnit : unit)),
            reachableTiles: [],
            attackableTiles,
            attackPreviewTiles: Battle.adjacentTiles(movedUnit).filter(
                (tile) =>
                    tile[0] >= 0 &&
                    tile[0] < state.currentMap.width &&
                    tile[1] >= 0 &&
                    tile[1] < state.currentMap.height,
            ),
            contextMenu: {
                visible: true,
                tile: destination,
                canAttack: attackableTiles.length > 0,
            },
            message: `${movedUnit.name} moved to (${x}, ${y}).`,
        });
    },

    chooseAction: (action) => {
        const state = get();
        if (!state.selectedUnitId) return;

        if (action === 'cancel') {
            get().cancelAction();
            return;
        }

        const selectedUnit = state.playerUnits.find((unit) => unit.id === state.selectedUnitId);
        if (!selectedUnit) return;

        if (action === 'stay') {
            set({
                playerUnits: setSelectedUnit(state.playerUnits, selectedUnit.id, (unit) => ({
                    ...unit,
                    actionState: 'done',
                })),
                selectedUnitId: null,
                selectedUnitSnapshot: null,
                reachableTiles: [],
                attackableTiles: [],
                attackPreviewTiles: [],
                contextMenu: emptyContextMenu(),
                message: `${selectedUnit.name} completed their action.`,
            });
            return;
        }

        if (action === 'cast') {
            set({ message: 'Cast action is not implemented yet.' });
            return;
        }

        if (state.attackableTiles.length === 0) {
            set({ message: 'Attack is disabled.' });
            return;
        }

        set({
            playerUnits: setSelectedUnit(state.playerUnits, selectedUnit.id, (unit) => ({
                ...unit,
                actionState: 'attack_pending',
            })),
            contextMenu: emptyContextMenu(),
            message: 'Choose an adjacent enemy to attack.',
        });
    },

    confirmAttackAt: (x, y) => {
        const state = get();
        if (!state.selectedUnitId || !isTileInList([x, y], state.attackableTiles)) {
            set({ message: 'Invalid attack target.' });
            return;
        }

        const attacker = state.playerUnits.find((unit) => unit.id === state.selectedUnitId);
        const defender = state.enemyUnits.find((unit) => unit.position[0] === x && unit.position[1] === y);
        if (!attacker || !defender) return;
        if (attacker.actionState !== 'attack_pending') {
            set({ message: 'Choose Attack before selecting a target.' });
            return;
        }

        const damagedDefender = Battle.applySimpleDamage(defender, attacker);
        const nextEnemies = damagedDefender
            ? state.enemyUnits.map((unit) => (unit.id === defender.id ? damagedDefender : unit))
            : state.enemyUnits.filter((unit) => unit.id !== defender.id);
        let nextPlayers = setSelectedUnit(state.playerUnits, attacker.id, (unit) => ({
            ...unit,
            actionState: 'done',
        }));
        let message = `${attacker.name} attacked ${defender.name}.`;

        if (damagedDefender) {
            const currentAttacker = nextPlayers.find((unit) => unit.id === attacker.id);
            if (currentAttacker) {
                const damagedAttacker = Battle.applySimpleDamage(currentAttacker, damagedDefender);
                nextPlayers = damagedAttacker
                    ? nextPlayers.map((unit) => (unit.id === currentAttacker.id ? damagedAttacker : unit))
                    : nextPlayers.filter((unit) => unit.id !== currentAttacker.id);
                message += ` ${defender.name} counterattacked.`;
            }
        } else {
            message += ` ${defender.name} is defeated.`;
        }

        const baseUpdate: Partial<GameStore> = {
            playerUnits: nextPlayers,
            enemyUnits: nextEnemies,
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            message,
        };

        const victoryUpdate = completeVictoryIfNeeded({ ...state, ...baseUpdate } as GameStore);
        set(victoryUpdate ? { ...baseUpdate, ...victoryUpdate } : baseUpdate);
    },

    cancelAction: () => {
        const state = get();
        if (!state.selectedUnitId) return;

        set({
            ...restorePendingSelection(state),
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            message: 'Action cancelled.',
        });
    },

    endTurn: () => {
        const state = get();
        if (state.mode !== 'grid') return;
        if (hasPendingAction(state)) {
            set({ message: 'Finish or cancel the current action before ending the turn.' });
            return;
        }

        if (state.turnPhase === 'player') {
            set({
                turnPhase: 'enemy',
                enemyUnits: resetUnitsForPhase(state.enemyUnits, 'enemy'),
                selectedUnitId: null,
                selectedUnitSnapshot: null,
                reachableTiles: [],
                attackableTiles: [],
                attackPreviewTiles: [],
                hoveredTile: null,
                contextMenu: emptyContextMenu(),
                message: 'Switched to Enemy Turn.',
            });
            return;
        }

        set({
            turnPhase: 'player',
            gridCurrentTurn: state.gridCurrentTurn + 1,
            playerUnits: resetUnitsForPhase(state.playerUnits, 'player'),
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            message: `New Player Turn (Turn ${state.gridCurrentTurn + 1}).`,
        });
    },

    handleHoverTile: (x, y) => {
        const state = get();
        if (state.hoveredTile?.[0] === x && state.hoveredTile[1] === y) {
            return;
        }

        set({
            hoveredTile: [x, y],
        });
    },

    clearHover: () => {
        if (!get().hoveredTile) return;
        set({ hoveredTile: null });
    },
}));
