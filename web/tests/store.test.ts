import assert from 'node:assert/strict';
import { beforeEach, test, vi } from 'vitest';
import { useGameStore } from '../src/store/useGameStore';
import { hasTile, installMockWindow, makeUnit } from './helpers';

const getState = () => useGameStore.getState();

const resetToGrid = () => {
    getState().startNewGame();
    getState().enterGrid();
};

const player = (id: string) => {
    const unit = getState().playerUnits.find((candidate) => candidate.id === id);
    assert.ok(unit, `Expected player unit ${id} to exist.`);
    return unit;
};

const enemy = (id: string) => {
    const unit = getState().enemyUnits.find((candidate) => candidate.id === id);
    assert.ok(unit, `Expected enemy unit ${id} to exist.`);
    return unit;
};

const configureAdjacentBattle = (enemyHp: number) => {
    resetToGrid();
    useGameStore.setState({
        playerUnits: [
            makeUnit({
                id: 'hero1',
                name: 'Cao Cao',
                classType: 'Cavalry',
                stats: { hp: 30, mp: 10, attack: 10, defense: 2, move: 5, spirit: 1 },
                position: [3, 2],
            }),
        ],
        enemyUnits: [
            makeUnit({
                id: 'enemy1',
                name: 'Rebel',
                owner: 'enemy',
                stats: { hp: enemyHp, mp: 0, attack: 5, defense: 2, move: 3, spirit: 1 },
                position: [4, 2],
            }),
        ],
        selectedUnitId: null,
        selectedUnitSnapshot: null,
        reachableTiles: [],
        attackableTiles: [],
        attackPreviewTiles: [],
        hoveredTile: null,
        contextMenu: { visible: false, tile: null, canAttack: false },
        movementAnimation: null,
        attackAnimation: null,
        battleOutcome: null,
        turnPhase: 'player',
    });
};

const openActionMenuForHero = () => {
    getState().selectUnit('hero1');
    getState().selectUnit('hero1');
};

beforeEach(() => {
    installMockWindow();
    getState().startNewGame();
});

test('startNewGame loads the default chapter into play mode', () => {
    const state = getState();

    assert.equal(state.mode, 'play');
    assert.equal(state.currentChapterId, 'demo-1');
    assert.equal(state.currentMap.width, 8);
    assert.equal(state.currentMap.height, 8);
    assert.deepEqual(state.unlockedChapters, ['demo-1']);
    assert.equal(state.playerUnits.length, 2);
    assert.equal(state.enemyUnits.length, 1);
    assert.equal(state.battleOutcome, null);
});

test('selecting a player unit computes reachable tiles and marks only that unit selected', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    const state = getState();

    assert.equal(state.selectedUnitId, 'hero2');
    assert.equal(player('hero2').actionState, 'selected');
    assert.equal(player('hero1').actionState, 'not_yet');
    assert.equal(hasTile(state.reachableTiles, 5, 3), true);
    assert.equal(hasTile(state.reachableTiles, 2, 2), false);
});

test('selecting an enemy during player turn inspects its reachable tiles', () => {
    resetToGrid();

    getState().selectUnit('enemy1');
    const state = getState();

    assert.equal(state.selectedUnitId, 'enemy1');
    assert.equal(enemy('enemy1').actionState, 'selected');
    assert.equal(hasTile(state.reachableTiles, 6, 3), true);
    assert.equal(hasTile(state.reachableTiles, 2, 2), false);
    assert.equal(hasTile(state.attackPreviewTiles, 6, 5), true);
    assert.deepEqual(state.attackableTiles, []);
    assert.equal(state.contextMenu.visible, false);
    assert.match(state.message, /Inspecting enemy Rebel/);

    getState().cancelAction();
    assert.equal(getState().selectedUnitId, null);
    assert.equal(enemy('enemy1').actionState, 'not_yet');
    assert.deepEqual(getState().reachableTiles, []);
    assert.deepEqual(getState().attackPreviewTiles, []);
});

test('moving a selected unit updates its position immediately and opens the action menu', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);

    assert.deepEqual(player('hero2').position, [5, 3]);
    assert.equal(player('hero2').actionState, 'moved_pending');
    assert.equal(getState().contextMenu.visible, true);
    assert.deepEqual(getState().contextMenu.tile, [5, 3]);
    assert.deepEqual(getState().reachableTiles, []);
    assert.deepEqual(getState().movementAnimation?.path, [[3, 2], [4, 2], [5, 2], [5, 3]]);
    assert.equal(getState().movementAnimation?.path.every((tile, index, path) => {
        if (index === 0) return true;
        const previous = path[index - 1];
        return Math.abs(tile[0] - previous[0]) + Math.abs(tile[1] - previous[1]) === 1;
    }), true);
});

test('cancel restores the pre-move snapshot and clears pending state', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);
    getState().cancelAction();

    assert.deepEqual(player('hero2').position, [3, 2]);
    assert.equal(player('hero2').actionState, 'not_yet');
    assert.equal(getState().selectedUnitId, null);
    assert.equal(getState().contextMenu.visible, false);
    assert.equal(getState().movementAnimation, null);
});

test('cancel action command uses the same pending move restore path', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);
    getState().chooseAction('cancel');

    assert.deepEqual(player('hero2').position, [3, 2]);
    assert.equal(getState().selectedUnitId, null);
    assert.equal(getState().contextMenu.visible, false);
});

test('exitGrid also restores an unconfirmed pending move', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);
    getState().exitGrid();

    assert.equal(getState().mode, 'play');
    assert.deepEqual(player('hero2').position, [3, 2]);
    assert.equal(player('hero2').actionState, 'not_yet');
});

test('stay confirms a pending move and marks the acting unit done', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);
    getState().chooseAction('stay');

    assert.deepEqual(player('hero2').position, [5, 3]);
    assert.equal(player('hero2').actionState, 'done');
    assert.equal(getState().selectedUnitId, null);
});

test('endTurn is blocked until the current pending action is resolved', async () => {
    vi.useFakeTimers();
    try {
        resetToGrid();

        getState().selectUnit('hero2');
        getState().moveSelectedUnit(5, 3);
        getState().endTurn();

        assert.equal(getState().turnPhase, 'player');
        assert.deepEqual(player('hero2').position, [5, 3]);
        assert.match(getState().message, /Finish or cancel/);

        getState().cancelAction();
        getState().endTurn();
        await vi.runAllTimersAsync();
        assert.equal(getState().turnPhase, 'player');
        assert.equal(getState().gridCurrentTurn, 2);
    } finally {
        vi.useRealTimers();
    }
});

test('endTurn resolves enemy phase and increments the grid turn', async () => {
    vi.useFakeTimers();
    try {
        resetToGrid();

        getState().endTurn();
        await vi.runAllTimersAsync();
        assert.equal(getState().turnPhase, 'player');
        assert.equal(getState().gridCurrentTurn, 2);
        assert.match(getState().message, /Enemy phase/);
    } finally {
        vi.useRealTimers();
    }
});

test('legacy enemy turn branch returns control to the player', () => {
    resetToGrid();
    useGameStore.setState({
        turnPhase: 'enemy',
        gridCurrentTurn: 4,
        playerUnits: getState().playerUnits.map((unit) => ({ ...unit, actionState: 'done' })),
    });

    getState().endTurn();

    assert.equal(getState().turnPhase, 'player');
    assert.equal(getState().gridCurrentTurn, 5);
    assert.equal(getState().playerUnits.every((unit) => unit.actionState === 'not_yet'), true);
});

test('enemy action moves, attacks, then receives a reduced player counterattack', async () => {
    vi.useFakeTimers();
    try {
        resetToGrid();
        useGameStore.setState({
            playerUnits: [
                makeUnit({
                    id: 'hero1',
                    name: 'Cao Cao',
                    stats: { hp: 20, maxHp: 20, mp: 10, maxMp: 10, attack: 10, defense: 2, move: 5 },
                    position: [0, 0],
                }),
            ],
            enemyUnits: [
                makeUnit({
                    id: 'enemy1',
                    name: 'Rebel',
                    owner: 'enemy',
                    stats: { hp: 15, maxHp: 15, mp: 0, maxMp: 0, attack: 5, defense: 2, move: 2 },
                    position: [0, 3],
                }),
            ],
        });

        getState().endTurn();

        assert.equal(getState().turnPhase, 'enemy');
        assert.deepEqual(enemy('enemy1').position, [0, 1]);
        assert.deepEqual(getState().movementAnimation?.path, [[0, 3], [0, 2], [0, 1]]);

        await vi.advanceTimersByTimeAsync(285);
        assert.deepEqual(getState().attackAnimation?.to, [0, 0]);
        assert.equal(player('hero1').stats.hp, 20);

        await vi.advanceTimersByTimeAsync(560);
        assert.equal(player('hero1').stats.hp, 15);
        assert.equal(getState().attackAnimation?.attackerId, 'hero1');
        assert.deepEqual(getState().attackAnimation?.to, [0, 1]);

        await vi.advanceTimersByTimeAsync(560);
        assert.equal(getState().turnPhase, 'player');
        assert.equal(getState().gridCurrentTurn, 2);
        assert.equal(enemy('enemy1').stats.hp, 8);
        assert.match(getState().message, /Cao Cao counterattacked/);
    } finally {
        vi.useRealTimers();
    }
});

test('enemy action defeats all player units when possible', async () => {
    vi.useFakeTimers();
    try {
        resetToGrid();
        useGameStore.setState({
            playerUnits: [
                makeUnit({
                    id: 'hero1',
                    name: 'Cao Cao',
                    stats: { hp: 5, maxHp: 20, mp: 10, maxMp: 10, attack: 10, defense: 2, move: 5 },
                    position: [0, 0],
                }),
            ],
            enemyUnits: [
                makeUnit({
                    id: 'enemy1',
                    name: 'Rebel',
                    owner: 'enemy',
                    stats: { hp: 15, maxHp: 15, mp: 0, maxMp: 0, attack: 5, defense: 2, move: 2 },
                    position: [0, 1],
                }),
            ],
        });

        getState().endTurn();
        await vi.runAllTimersAsync();

        assert.equal(getState().mode, 'grid');
        assert.equal(getState().battleOutcome?.result, 'defeat');
        assert.equal(getState().playerUnits.length, 0);
        assert.match(getState().message, /Defeat/);

        getState().confirmBattleOutcome();
        assert.equal(getState().mode, 'play');
        assert.equal(getState().currentChapterId, 'demo-1');
        assert.equal(getState().playerUnits.length, 2);
    } finally {
        vi.useRealTimers();
    }
});

test('attack resolves defender damage before a reduced counterattack damages the attacker', async () => {
    vi.useFakeTimers();
    try {
        configureAdjacentBattle(15);

        openActionMenuForHero();
        assert.deepEqual(getState().attackableTiles, [[4, 2]]);
        getState().chooseAction('attack');
        getState().confirmAttackAt(4, 2);

        assert.equal(enemy('enemy1').stats.hp, 15);
        assert.equal(player('hero1').stats.hp, 30);
        assert.equal(getState().isResolvingAction, true);
        assert.deepEqual(getState().attackAnimation?.to, [4, 2]);

        await vi.runOnlyPendingTimersAsync();
        assert.equal(enemy('enemy1').stats.hp, 5);
        assert.equal(player('hero1').stats.hp, 30);
        assert.equal(getState().attackAnimation?.attackerId, 'enemy1');
        assert.deepEqual(getState().attackAnimation?.to, [3, 2]);

        await vi.runOnlyPendingTimersAsync();
        assert.equal(enemy('enemy1').stats.hp, 5);
        assert.equal(player('hero1').stats.hp, 27);
        assert.equal(player('hero1').actionState, 'done');
        assert.equal(getState().isResolvingAction, false);
        assert.match(getState().message, /Rebel counterattacked/);
        assert.equal(getState().mode, 'grid');
    } finally {
        vi.useRealTimers();
    }
});

test('surviving defender does not counterattack when the attacker is outside its range', async () => {
    vi.useFakeTimers();
    try {
        configureAdjacentBattle(15);
        useGameStore.setState({
            playerUnits: [
                makeUnit({
                    id: 'hero1',
                    name: 'Cao Cao',
                    stats: { hp: 30, maxHp: 30, mp: 10, maxMp: 10, attack: 10, defense: 2, move: 5 },
                    position: [3, 2],
                    actionState: 'attack_pending',
                }),
            ],
            enemyUnits: [
                makeUnit({
                    id: 'enemy1',
                    name: 'Rebel',
                    owner: 'enemy',
                    stats: { hp: 15, maxHp: 15, mp: 0, maxMp: 0, attack: 5, defense: 2, move: 2 },
                    position: [4, 4],
                }),
            ],
            selectedUnitId: 'hero1',
            attackableTiles: [[4, 4]],
        });

        getState().confirmAttackAt(4, 4);
        await vi.runOnlyPendingTimersAsync();

        assert.equal(enemy('enemy1').stats.hp, 5);
        assert.equal(player('hero1').stats.hp, 30);
        assert.equal(getState().isResolvingAction, false);
        assert.doesNotMatch(getState().message, /counterattacked/);
    } finally {
        vi.useRealTimers();
    }
});

test('defeating the last enemy triggers victory rewards and chapter progression', async () => {
    vi.useFakeTimers();
    try {
        configureAdjacentBattle(10);

        openActionMenuForHero();
        getState().chooseAction('attack');
        getState().confirmAttackAt(4, 2);

        assert.equal(getState().battleOutcome, null);
        await vi.runOnlyPendingTimersAsync();

        const state = getState();
        assert.equal(state.mode, 'grid');
        assert.equal(state.currentChapterId, 'demo-1');
        assert.equal(state.battleOutcome?.result, 'victory');
        assert.equal(state.battleOutcome?.nextChapterId, 'demo-2');
        assert.equal(state.coins, 0);

        getState().confirmBattleOutcome();
        const confirmedState = getState();
        assert.equal(confirmedState.mode, 'play');
        assert.equal(confirmedState.battleOutcome, null);
        assert.equal(confirmedState.currentChapterId, 'demo-2');
        assert.equal(confirmedState.coins, 50);
        assert.equal(confirmedState.visitedChapters.includes('demo-1'), true);
        assert.equal(confirmedState.unlockedChapters.includes('demo-2'), true);
        assert.equal(confirmedState.gridCurrentTurn, 1);
        assert.equal(confirmedState.enemyUnits[0]?.name, 'Gate Guard');
    } finally {
        vi.useRealTimers();
    }
});

test('counterattack defeat also waits for outcome confirmation', async () => {
    vi.useFakeTimers();
    try {
        resetToGrid();
        useGameStore.setState({
            playerUnits: [
                makeUnit({
                    id: 'hero1',
                    name: 'Cao Cao',
                    stats: { hp: 3, maxHp: 20, mp: 10, maxMp: 10, attack: 1, defense: 2, move: 5 },
                    position: [3, 2],
                }),
            ],
            enemyUnits: [
                makeUnit({
                    id: 'enemy1',
                    name: 'Rebel',
                    owner: 'enemy',
                    stats: { hp: 15, maxHp: 15, mp: 0, maxMp: 0, attack: 5, defense: 2, move: 2 },
                    position: [4, 2],
                }),
            ],
        });

        openActionMenuForHero();
        getState().chooseAction('attack');
        getState().confirmAttackAt(4, 2);

        await vi.runOnlyPendingTimersAsync();
        assert.equal(getState().battleOutcome, null);
        await vi.runOnlyPendingTimersAsync();

        assert.equal(getState().mode, 'grid');
        assert.equal(getState().battleOutcome?.result, 'defeat');
        assert.equal(getState().playerUnits.length, 0);

        getState().selectUnit('enemy1');
        assert.equal(getState().selectedUnitId, null);

        getState().confirmBattleOutcome();
        assert.equal(getState().mode, 'play');
        assert.equal(getState().currentChapterId, 'demo-1');
        assert.equal(getState().playerUnits.length, 2);
    } finally {
        vi.useRealTimers();
    }
});

test('all player units are only done when every player unit has completed an action', () => {
    resetToGrid();

    getState().selectUnit('hero1');
    getState().selectUnit('hero1');
    getState().chooseAction('stay');
    assert.equal(getState().playerUnits.every((unit) => unit.actionState === 'done'), false);

    getState().selectUnit('hero2');
    getState().selectUnit('hero2');
    getState().chooseAction('stay');
    assert.equal(getState().playerUnits.every((unit) => unit.actionState === 'done'), true);
});

test('hovering tracks the tile without overwriting the durable battle message', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);
    const moveMessage = getState().message;

    getState().handleHoverTile(5, 3);

    assert.deepEqual(getState().hoveredTile, [5, 3]);
    assert.equal(getState().message, moveMessage);
});

test('saveGame and loadSave round-trip named browser slots', () => {
    getState().startNewGame();
    useGameStore.setState({ coins: 123, message: 'Before save.' });

    getState().saveGame(' slot-a ');
    useGameStore.setState({ coins: 0, message: 'Mutated after save.' });
    getState().loadSave('slot-a');

    assert.equal(getState().mode, 'play');
    assert.equal(getState().coins, 123);
    assert.equal(getState().message, 'Before save.');
});

test('store save and load actions report blank or missing slots', () => {
    getState().startNewGame();

    getState().saveGame('   ');
    assert.match(getState().message, /Enter a save name/);

    getState().loadSave('missing-slot');
    assert.match(getState().message, /Could not load save/);
});

test('invalid selection and movement intents clear or preserve state safely', () => {
    resetToGrid();

    getState().selectUnit('enemy1');
    assert.equal(getState().selectedUnitId, 'enemy1');
    assert.match(getState().message, /Inspecting enemy/);

    getState().cancelAction();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(7, 7);
    assert.equal(getState().selectedUnitId, 'hero2');
    assert.deepEqual(player('hero2').position, [3, 2]);
    assert.match(getState().message, /Invalid move/);

    useGameStore.setState({ turnPhase: 'enemy', selectedUnitId: null, reachableTiles: [] });
    getState().selectUnit('hero1');
    assert.match(getState().message, /Player Turn/);
});

test('unit actions report disabled attack, cast placeholder, and invalid targets', () => {
    resetToGrid();
    openActionMenuForHero();

    getState().chooseAction('cast');
    assert.match(getState().message, /not implemented/);

    getState().chooseAction('attack');
    assert.match(getState().message, /disabled/);

    configureAdjacentBattle(15);
    openActionMenuForHero();
    getState().chooseAction('attack');
    getState().confirmAttackAt(0, 0);
    assert.match(getState().message, /Invalid attack target/);
});

test('attack confirmation requires choosing Attack first', () => {
    configureAdjacentBattle(15);
    openActionMenuForHero();

    getState().confirmAttackAt(4, 2);

    assert.match(getState().message, /Choose Attack/);
    assert.equal(enemy('enemy1').stats.hp, 15);
});

test('battle outcome blocks grid intents until confirmation', () => {
    resetToGrid();
    useGameStore.setState({
        battleOutcome: {
            result: 'victory',
            chapterId: 'demo-1',
            title: 'Victory',
            message: 'Victory in Prologue!',
            nextChapterId: 'demo-2',
            nextChapterTitle: 'Chapter 2',
        },
        message: 'Victory in Prologue!',
    });

    getState().selectUnit('hero2');
    getState().handleHoverTile(3, 2);
    getState().endTurn();
    getState().exitGrid();

    assert.equal(getState().mode, 'grid');
    assert.equal(getState().selectedUnitId, null);
    assert.equal(getState().hoveredTile, null);
    assert.equal(getState().gridCurrentTurn, 1);
});

test('outcome confirmation is a no-op without an active outcome', () => {
    resetToGrid();

    getState().confirmBattleOutcome();

    assert.equal(getState().mode, 'grid');
    assert.equal(getState().currentChapterId, 'demo-1');
});

test('hover clearing is safe when no tile is hovered', () => {
    resetToGrid();

    getState().clearHover();
    assert.equal(getState().hoveredTile, null);

    getState().handleHoverTile(1, 1);
    getState().handleHoverTile(1, 1);
    assert.deepEqual(getState().hoveredTile, [1, 1]);

    getState().clearHover();
    assert.equal(getState().hoveredTile, null);
});
