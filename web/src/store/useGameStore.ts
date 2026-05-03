import { create } from 'zustand';
import { cloneChapterUnits, DEMO_CHAPTERS, getChapterById } from '../data/demoGame';
import { Battle, isInsideMap, tileKey } from '../logic/Battle';
import { listSaveSlots, loadSaveSlot, saveToSlot } from '../logic/saves';
import { cloneUnit } from '../logic/units';
import type { EventAction } from '../types/Event';
import type {
    AttackAnimation,
    BattleOutcome,
    Chapter,
    ContextMenuState,
    GameMode,
    MovementAnimation,
    SaveSlot,
    SerializableGameState,
    TurnPhase,
    UnitCommand,
} from '../types/Game';
import type { MapData } from '../types/Map';
import type { Unit } from '../types/Unit';

const DEFAULT_CHAPTER_ID = 'demo-1';
const ENEMY_ATTACK_DELAY_PER_PATH_TILE_MS = 95;
const PLAYER_ATTACK_RESOLVE_MS = 560;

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
    animationId: number;
    movementAnimation: MovementAnimation | null;
    attackAnimation: AttackAnimation | null;
    isResolvingAction: boolean;
    battleOutcome: BattleOutcome | null;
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
    confirmBattleOutcome: () => void;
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

const manhattanDistance = (from: [number, number], to: [number, number]): number =>
    Math.abs(from[0] - to[0]) + Math.abs(from[1] - to[1]);

const isSameTile = (first: [number, number], second: [number, number]): boolean =>
    first[0] === second[0] && first[1] === second[1];

const adjacentTarget = (attacker: Unit, targets: Unit[], map: MapData): Unit | undefined => {
    const adjacentKeys = new Set(
        Battle.adjacentTiles(attacker)
            .filter((tile) =>
                tile[0] >= 0 &&
                tile[0] < map.width &&
                tile[1] >= 0 &&
                tile[1] < map.height,
            )
            .map(tileKey),
    );

    return targets
        .filter((target) => adjacentKeys.has(tileKey(target.position)))
        .sort((a, b) => a.stats.hp - b.stats.hp)[0];
};

const canCounterattack = (defender: Unit, attacker: Unit, map: MapData): boolean =>
    Battle.attackableTiles(defender, [defender, attacker], map)
        .some((tile) => isSameTile(tile, attacker.position));

const chooseEnemyMove = (
    enemy: Unit,
    playerUnits: Unit[],
    enemyUnits: Unit[],
    map: MapData,
): { destination: [number, number]; path: [number, number][] } => {
    const units = [...playerUnits, ...enemyUnits];
    const candidates = [enemy.position, ...Battle.calculateReachableTiles(enemy, map, units)];
    const ranked = candidates
        .map((destination) => {
            const path = isSameTile(destination, enemy.position)
                ? [enemy.position]
                : Battle.findMovementPath(enemy, destination, map, units);
            if (!path) return null;

            return {
                destination,
                path,
                distance: Math.min(...playerUnits.map((player) => manhattanDistance(destination, player.position))),
            };
        })
        .filter((candidate): candidate is { destination: [number, number]; path: [number, number][]; distance: number } =>
            Boolean(candidate),
        )
        .sort((a, b) => a.distance - b.distance || a.path.length - b.path.length);

    return ranked[0] ?? { destination: enemy.position, path: [enemy.position] };
};

type StoreSet = (partial: Partial<GameStore> | ((state: GameStore) => Partial<GameStore>)) => void;
type StoreGet = () => GameStore;

const finishEnemyPhase = (set: StoreSet, get: StoreGet, messages: string[], nextTurn: number) => {
    const state = get();
    const outcome = createBattleOutcomeIfNeeded(state);
    set({
        mode: 'grid',
        playerUnits: resetUnitsForPhase(state.playerUnits, 'player'),
        turnPhase: 'player',
        gridCurrentTurn: nextTurn,
        selectedUnitId: null,
        selectedUnitSnapshot: null,
        reachableTiles: [],
        attackableTiles: [],
        attackPreviewTiles: [],
        hoveredTile: null,
        contextMenu: emptyContextMenu(),
        isResolvingAction: false,
        battleOutcome: outcome,
        message: outcome
            ? outcome.message
            : messages.length > 0
                ? `Enemy phase: ${messages.join(' ')} New Player Turn (Turn ${nextTurn}).`
                : `Enemy phase ended. New Player Turn (Turn ${nextTurn}).`,
    });
};

const resolveEnemyPhaseAttack = (
    set: StoreSet,
    get: StoreGet,
    enemyIds: string[],
    enemyIndex: number,
    messages: string[],
    nextTurn: number,
) => {
    const state = get();
    const attacker = state.enemyUnits.find((unit) => unit.id === enemyIds[enemyIndex]);
    if (!attacker || state.playerUnits.length === 0) {
        runEnemyPhaseStep(set, get, enemyIds, enemyIndex + 1, messages, nextTurn);
        return;
    }

    const defender = adjacentTarget(attacker, state.playerUnits, state.currentMap);
    if (!defender) {
        set({
            enemyUnits: state.enemyUnits.map((unit) => (unit.id === attacker.id ? { ...unit, actionState: 'done' } : unit)),
        });
        runEnemyPhaseStep(set, get, enemyIds, enemyIndex + 1, messages, nextTurn);
        return;
    }

    const primaryAnimationId = state.animationId + 1;
    set({
        animationId: primaryAnimationId,
        attackAnimation: {
            id: primaryAnimationId,
            attackerId: attacker.id,
            defenderId: defender.id,
            from: attacker.position,
            to: defender.position,
        },
        message: `Enemy phase: ${attacker.name} attacks ${defender.name}.`,
    });

    globalThis.setTimeout(() => {
        const current = get();
        if (!current.isResolvingAction || current.animationId !== primaryAnimationId) return;

        const currentAttacker = current.enemyUnits.find((unit) => unit.id === attacker.id);
        const currentDefender = current.playerUnits.find((unit) => unit.id === defender.id);
        if (!currentAttacker || !currentDefender) {
            finishEnemyPhase(set, get, messages, nextTurn);
            return;
        }

        const damagedDefender = Battle.applySimpleDamage(currentDefender, currentAttacker);
        const nextPlayers = damagedDefender
            ? current.playerUnits.map((unit) => (unit.id === currentDefender.id ? damagedDefender : unit))
            : current.playerUnits.filter((unit) => unit.id !== currentDefender.id);
        const primaryMessage = damagedDefender
            ? `${currentAttacker.name} attacked ${currentDefender.name}.`
            : `${currentAttacker.name} defeated ${currentDefender.name}.`;
        const shouldCounter = Boolean(
            damagedDefender && canCounterattack(damagedDefender, currentAttacker, current.currentMap),
        );

        set({ playerUnits: nextPlayers });

        if (!damagedDefender || !shouldCounter) {
            messages.push(primaryMessage);
            set({
                enemyUnits: current.enemyUnits.map((unit) =>
                    unit.id === currentAttacker.id ? { ...unit, actionState: 'done' } : unit,
                ),
                message: `Enemy phase: ${messages.join(' ')}`,
            });
            runEnemyPhaseStep(set, get, enemyIds, enemyIndex + 1, messages, nextTurn);
            return;
        }

        const counterAnimationId = current.animationId + 1;
        set({
            animationId: counterAnimationId,
            attackAnimation: {
                id: counterAnimationId,
                attackerId: damagedDefender.id,
                defenderId: currentAttacker.id,
                from: damagedDefender.position,
                to: currentAttacker.position,
            },
            message: `Enemy phase: ${primaryMessage} ${damagedDefender.name} counterattacks.`,
        });

        globalThis.setTimeout(() => {
            const counterState = get();
            if (!counterState.isResolvingAction || counterState.animationId !== counterAnimationId) return;

            const counterAttacker = counterState.playerUnits.find((unit) => unit.id === damagedDefender.id);
            const counterDefender = counterState.enemyUnits.find((unit) => unit.id === currentAttacker.id);
            if (!counterAttacker || !counterDefender) {
                finishEnemyPhase(set, get, messages, nextTurn);
                return;
            }

            const counterDamage = Battle.counterattackDamage(counterAttacker);
            const damagedEnemy = Battle.applyDamage(counterDefender, counterDamage);
            const nextEnemies = damagedEnemy
                ? counterState.enemyUnits.map((unit) =>
                    unit.id === counterDefender.id ? { ...damagedEnemy, actionState: 'done' as const } : unit,
                )
                : counterState.enemyUnits.filter((unit) => unit.id !== counterDefender.id);
            messages.push(
                damagedEnemy
                    ? `${primaryMessage} ${counterAttacker.name} counterattacked.`
                    : `${primaryMessage} ${counterAttacker.name} counterattacked and defeated ${counterDefender.name}.`,
            );

            set({
                enemyUnits: nextEnemies,
                message: `Enemy phase: ${messages.join(' ')}`,
            });
            runEnemyPhaseStep(set, get, enemyIds, enemyIndex + 1, messages, nextTurn);
        }, PLAYER_ATTACK_RESOLVE_MS);
    }, PLAYER_ATTACK_RESOLVE_MS);
};

function runEnemyPhaseStep(
    set: StoreSet,
    get: StoreGet,
    enemyIds: string[],
    enemyIndex: number,
    messages: string[],
    nextTurn: number,
) {
    const state = get();
    if (!state.isResolvingAction || state.battleOutcome || enemyIndex >= enemyIds.length || state.playerUnits.length === 0) {
        finishEnemyPhase(set, get, messages, nextTurn);
        return;
    }

    let actingEnemy = state.enemyUnits.find((unit) => unit.id === enemyIds[enemyIndex]);
    if (!actingEnemy) {
        runEnemyPhaseStep(set, get, enemyIds, enemyIndex + 1, messages, nextTurn);
        return;
    }

    let target = adjacentTarget(actingEnemy, state.playerUnits, state.currentMap);
    let actionDelayMs = 0;
    if (!target) {
        const move = chooseEnemyMove(actingEnemy, state.playerUnits, state.enemyUnits, state.currentMap);
        if (!isSameTile(move.destination, actingEnemy.position)) {
            actingEnemy = {
                ...actingEnemy,
                position: move.destination,
                actionState: 'moved_pending',
            };
            const movementAnimationId = state.animationId + 1;
            set({
                enemyUnits: state.enemyUnits.map((unit) => (unit.id === actingEnemy?.id ? actingEnemy as Unit : unit)),
                animationId: movementAnimationId,
                movementAnimation: {
                    id: movementAnimationId,
                    unitId: actingEnemy.id,
                    path: move.path,
                },
                attackAnimation: null,
                message: `Enemy phase: ${actingEnemy.name} advanced.`,
            });
            messages.push(`${actingEnemy.name} advanced.`);
            actionDelayMs = move.path.length * ENEMY_ATTACK_DELAY_PER_PATH_TILE_MS;
        }
    }

    target = adjacentTarget(actingEnemy, get().playerUnits, get().currentMap);
    if (!target) {
        set({
            enemyUnits: get().enemyUnits.map((unit) => (unit.id === actingEnemy?.id ? { ...unit, actionState: 'done' } : unit)),
        });
        globalThis.setTimeout(() => runEnemyPhaseStep(set, get, enemyIds, enemyIndex + 1, messages, nextTurn), actionDelayMs);
        return;
    }

    globalThis.setTimeout(() => {
        resolveEnemyPhaseAttack(set, get, enemyIds, enemyIndex, messages, nextTurn);
    }, actionDelayMs);
}

const startEnemyPhase = (set: StoreSet, get: StoreGet, state: GameStore) => {
    const enemyUnits = resetUnitsForPhase(state.enemyUnits, 'enemy').map(cloneUnit);
    const nextTurn = state.gridCurrentTurn + 1;
    const enemyIds = enemyUnits.map((unit) => unit.id);

    set({
        turnPhase: 'enemy',
        enemyUnits,
        selectedUnitId: null,
        selectedUnitSnapshot: null,
        reachableTiles: [],
        attackableTiles: [],
        attackPreviewTiles: [],
        hoveredTile: null,
        contextMenu: emptyContextMenu(),
        isResolvingAction: true,
        message: 'Enemy phase begins.',
    });
    runEnemyPhaseStep(set, get, enemyIds, 0, [], nextTurn);
};

const restorePendingSelection = (
    state: Pick<GameStore, 'selectedUnitSnapshot' | 'playerUnits' | 'enemyUnits'>,
): Pick<GameStore, 'playerUnits' | 'enemyUnits'> => {
    if (!state.selectedUnitSnapshot) {
        return clearTransientSelection(state);
    }

    const restoredUnit: Unit = {
        ...cloneUnit(state.selectedUnitSnapshot),
    };
    const restoreUnit = (unit: Unit) => (unit.id === restoredUnit.id ? restoredUnit : unit);

    return {
        playerUnits: state.playerUnits.map(restoreUnit),
        enemyUnits: state.enemyUnits.map(restoreUnit),
    };
};

const previewVictoryProgression = (state: Pick<GameStore, 'coins' | 'unlockedChapters' | 'currentChapterId'>) => {
    const chapter = getChapterById(state.currentChapterId);
    if (!chapter) {
        return null;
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

    return {
        chapter,
        eventResult,
        nextChapter: getChapterById(nextChapterId) ?? chapter,
    };
};

const createVictoryOutcome = (state: GameStore): BattleOutcome => {
    const progression = previewVictoryProgression(state);
    if (!progression) {
        return {
            result: 'victory',
            chapterId: state.currentChapterId,
            title: 'Victory',
            message: 'Victory, but the current chapter could not be found.',
            nextChapterId: state.currentChapterId,
            nextChapterTitle: state.currentChapterId,
        };
    }

    return {
        result: 'victory',
        chapterId: progression.chapter.id,
        title: 'Victory',
        message: `Victory in ${progression.chapter.title}!`,
        nextChapterId: progression.nextChapter.id,
        nextChapterTitle: progression.nextChapter.title,
    };
};

const createDefeatOutcome = (state: GameStore): BattleOutcome => {
    const chapter = getChapterById(state.currentChapterId);
    const chapterTitle = chapter?.title ?? state.currentChapterId;

    return {
        result: 'defeat',
        chapterId: state.currentChapterId,
        title: 'Defeat',
        message: `Defeat in ${chapterTitle}. All player units were defeated.`,
        nextChapterId: state.currentChapterId,
        nextChapterTitle: chapterTitle,
    };
};

const createBattleOutcomeIfNeeded = (state: GameStore): BattleOutcome | null => {
    if (state.enemyUnits.every((unit) => unit.stats.hp <= 0) || state.enemyUnits.length === 0) {
        return createVictoryOutcome(state);
    }

    if (state.playerUnits.every((unit) => unit.stats.hp <= 0) || state.playerUnits.length === 0) {
        return createDefeatOutcome(state);
    }

    return null;
};

const battleOutcomeUpdate = (outcome: BattleOutcome): Partial<GameStore> => ({
    battleOutcome: outcome,
    selectedUnitId: null,
    selectedUnitSnapshot: null,
    reachableTiles: [],
    attackableTiles: [],
    attackPreviewTiles: [],
    hoveredTile: null,
    contextMenu: emptyContextMenu(),
    message: outcome.message,
});

const completeVictory = (state: GameStore): Partial<GameStore> => {
    const progression = previewVictoryProgression(state);
    if (!progression) {
        return {
            mode: 'play',
            battleOutcome: null,
            message: 'Victory, but the current chapter could not be found.',
        };
    }

    const { chapter, eventResult, nextChapter } = progression;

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
        movementAnimation: null,
        attackAnimation: null,
        isResolvingAction: false,
        battleOutcome: null,
        message: `Victory in ${chapter.title}! Continuing to ${nextChapter.title}.`,
    };
};

const completeDefeat = (state: GameStore): Partial<GameStore> => {
    const chapterId = state.battleOutcome?.chapterId ?? state.currentChapterId;
    const chapter = getChapterById(chapterId) ?? initialChapter;

    return {
        ...hydrateChapterState(chapter.id),
        mode: 'play',
        turnPhase: 'player',
        gridCurrentTurn: 1,
        selectedUnitId: null,
        selectedUnitSnapshot: null,
        reachableTiles: [],
        attackableTiles: [],
        attackPreviewTiles: [],
        hoveredTile: null,
        contextMenu: emptyContextMenu(),
        movementAnimation: null,
        attackAnimation: null,
        isResolvingAction: false,
        battleOutcome: null,
        message: `Defeat in ${chapter.title}. Regroup before trying again.`,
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
    animationId: 0,
    movementAnimation: null,
    attackAnimation: null,
    isResolvingAction: false,
    battleOutcome: null,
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
            animationId: 0,
            movementAnimation: null,
            attackAnimation: null,
            isResolvingAction: false,
            battleOutcome: null,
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
            animationId: 0,
            movementAnimation: null,
            attackAnimation: null,
            isResolvingAction: false,
            battleOutcome: null,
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
            movementAnimation: null,
            attackAnimation: null,
            isResolvingAction: false,
            battleOutcome: null,
            message: `Entered grid mode for ${getChapterById(state.currentChapterId)?.title ?? state.currentChapterId}.`,
        }));
    },

    exitGrid: () => {
        const state = get();
        if (state.battleOutcome) return;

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
            movementAnimation: null,
            attackAnimation: null,
            isResolvingAction: false,
            battleOutcome: null,
            message: 'Returned to chapter status.',
        });
    },

    selectUnit: (id) => {
        const state = get();
        if (state.mode !== 'grid' || state.contextMenu.visible || state.battleOutcome || state.isResolvingAction) return;
        if (state.turnPhase !== 'player') {
            set({ message: 'Units can only be selected during Player Turn.' });
            return;
        }

        const unit = allUnits(state).find((candidate) => candidate.id === id);
        if (unit && unit.id === state.selectedUnitId && unit.actionState === 'selected') {
            if (unit.owner !== state.turnPhase) {
                set({ message: `Inspecting enemy ${unit.name}.` });
                return;
            }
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

        if (state.turnPhase === 'player' && unit?.owner === 'enemy') {
            const clearedUnits = clearTransientSelection(state);
            const reachableTiles = Battle.calculateReachableTiles(unit, state.currentMap, allUnits(state));
            const attackPreviewTiles = Battle.adjacentTiles(unit).filter((tile) => isInsideMap(tile, state.currentMap));
            set({
                playerUnits: clearedUnits.playerUnits,
                enemyUnits: setSelectedUnit(clearedUnits.enemyUnits, unit.id, (selected) => ({
                    ...selected,
                    actionState: 'selected',
                })),
                selectedUnitId: unit.id,
                selectedUnitSnapshot: cloneUnit(unit),
                reachableTiles,
                attackableTiles: [],
                attackPreviewTiles,
                contextMenu: emptyContextMenu(),
                movementAnimation: null,
                attackAnimation: null,
                message: `Inspecting enemy ${unit.name}.`,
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
        if (!state.selectedUnitId || state.turnPhase !== 'player' || state.battleOutcome || state.isResolvingAction) return;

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
        const path = Battle.findMovementPath(selectedUnit, destination, state.currentMap, allUnits(state));
        if (!path) {
            set({ message: 'No valid movement path found.' });
            return;
        }
        const animationId = state.animationId + 1;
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
            animationId,
            movementAnimation: {
                id: animationId,
                unitId: movedUnit.id,
                path,
            },
            attackAnimation: null,
            message: `${movedUnit.name} moved to (${x}, ${y}).`,
        });
    },

    chooseAction: (action) => {
        const state = get();
        if (!state.selectedUnitId || state.battleOutcome || state.isResolvingAction) return;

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
        if (state.battleOutcome || state.isResolvingAction) return;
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
        const primaryAnimationId = state.animationId + 1;
        const nextPlayers = setSelectedUnit(state.playerUnits, attacker.id, (unit) => ({
            ...unit,
            actionState: 'done',
        }));

        set({
            playerUnits: nextPlayers,
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            animationId: primaryAnimationId,
            attackAnimation: {
                id: primaryAnimationId,
                attackerId: attacker.id,
                defenderId: defender.id,
                from: attacker.position,
                to: defender.position,
            },
            isResolvingAction: true,
            message: `${attacker.name} attacks ${defender.name}.`,
        });

        globalThis.setTimeout(() => {
            const current = get();
            if (!current.isResolvingAction || current.animationId !== primaryAnimationId) return;

            const currentAttacker = current.playerUnits.find((unit) => unit.id === attacker.id);
            const currentDefender = current.enemyUnits.find((unit) => unit.id === defender.id);
            if (!currentAttacker || !currentDefender) {
                set({ isResolvingAction: false });
                return;
            }

            const damagedDefender = Battle.applySimpleDamage(currentDefender, currentAttacker);
            const nextEnemies = damagedDefender
                ? current.enemyUnits.map((unit) => (unit.id === currentDefender.id ? damagedDefender : unit))
                : current.enemyUnits.filter((unit) => unit.id !== currentDefender.id);
            const primaryMessage = damagedDefender
                ? `${currentAttacker.name} attacked ${currentDefender.name}.`
                : `${currentAttacker.name} attacked ${currentDefender.name}. ${currentDefender.name} is defeated.`;
            const shouldCounter = Boolean(
                damagedDefender && canCounterattack(damagedDefender, currentAttacker, current.currentMap),
            );

            if (!damagedDefender || !shouldCounter) {
                const resolvedUpdate: Partial<GameStore> = {
                    enemyUnits: nextEnemies,
                    isResolvingAction: false,
                    message: primaryMessage,
                };
                const outcome = createBattleOutcomeIfNeeded({ ...current, ...resolvedUpdate } as GameStore);
                set(outcome ? { ...resolvedUpdate, ...battleOutcomeUpdate(outcome), isResolvingAction: false } : resolvedUpdate);
                return;
            }

            const counterAnimationId = current.animationId + 1;
            set({
                enemyUnits: nextEnemies,
                animationId: counterAnimationId,
                attackAnimation: {
                    id: counterAnimationId,
                    attackerId: damagedDefender.id,
                    defenderId: currentAttacker.id,
                    from: damagedDefender.position,
                    to: currentAttacker.position,
                },
                message: `${primaryMessage} ${damagedDefender.name} counterattacks.`,
            });

            globalThis.setTimeout(() => {
                const counterState = get();
                if (!counterState.isResolvingAction || counterState.animationId !== counterAnimationId) return;

                const counterDefender = counterState.playerUnits.find((unit) => unit.id === currentAttacker.id);
                const counterAttacker = counterState.enemyUnits.find((unit) => unit.id === damagedDefender.id);
                if (!counterDefender || !counterAttacker) {
                    set({ isResolvingAction: false });
                    return;
                }

                const counterDamage = Battle.counterattackDamage(counterAttacker);
                const damagedAttacker = Battle.applyDamage(counterDefender, counterDamage);
                const finalPlayers = damagedAttacker
                    ? counterState.playerUnits.map((unit) => (unit.id === counterDefender.id ? damagedAttacker : unit))
                    : counterState.playerUnits.filter((unit) => unit.id !== counterDefender.id);
                const counterMessage = damagedAttacker
                    ? `${currentAttacker.name} attacked ${currentDefender.name}. ${counterAttacker.name} counterattacked.`
                    : `${currentAttacker.name} attacked ${currentDefender.name}. ${counterAttacker.name} counterattacked and defeated ${counterDefender.name}.`;
                const counterUpdate: Partial<GameStore> = {
                    playerUnits: finalPlayers,
                    isResolvingAction: false,
                    message: counterMessage,
                };
                const outcome = createBattleOutcomeIfNeeded({ ...counterState, ...counterUpdate } as GameStore);
                set(outcome ? { ...counterUpdate, ...battleOutcomeUpdate(outcome), isResolvingAction: false } : counterUpdate);
            }, PLAYER_ATTACK_RESOLVE_MS);
        }, PLAYER_ATTACK_RESOLVE_MS);
    },

    cancelAction: () => {
        const state = get();
        if (!state.selectedUnitId || state.battleOutcome || state.isResolvingAction) return;

        set({
            ...restorePendingSelection(state),
            selectedUnitId: null,
            selectedUnitSnapshot: null,
            reachableTiles: [],
            attackableTiles: [],
            attackPreviewTiles: [],
            hoveredTile: null,
            contextMenu: emptyContextMenu(),
            movementAnimation: null,
            attackAnimation: null,
            isResolvingAction: false,
            message: 'Action cancelled.',
        });
    },

    endTurn: () => {
        const state = get();
        if (state.mode !== 'grid' || state.battleOutcome || state.isResolvingAction) return;
        if (hasPendingAction(state)) {
            set({ message: 'Finish or cancel the current action before ending the turn.' });
            return;
        }

        if (state.turnPhase === 'player') {
            startEnemyPhase(set, get, state);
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
            movementAnimation: null,
            attackAnimation: null,
            isResolvingAction: false,
            message: `New Player Turn (Turn ${state.gridCurrentTurn + 1}).`,
        });
    },

    confirmBattleOutcome: () => {
        const state = get();
        if (!state.battleOutcome) return;

        set(state.battleOutcome.result === 'victory' ? completeVictory(state) : completeDefeat(state));
    },

    handleHoverTile: (x, y) => {
        const state = get();
        if (state.battleOutcome) return;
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
