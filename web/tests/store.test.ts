import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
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

test('moving a selected unit updates its position immediately and opens the action menu', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);

    assert.deepEqual(player('hero2').position, [5, 3]);
    assert.equal(player('hero2').actionState, 'moved_pending');
    assert.equal(getState().contextMenu.visible, true);
    assert.deepEqual(getState().contextMenu.tile, [5, 3]);
    assert.deepEqual(getState().reachableTiles, []);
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

test('endTurn is blocked until the current pending action is resolved', () => {
    resetToGrid();

    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);
    getState().endTurn();

    assert.equal(getState().turnPhase, 'player');
    assert.deepEqual(player('hero2').position, [5, 3]);
    assert.match(getState().message, /Finish or cancel/);

    getState().cancelAction();
    getState().endTurn();
    assert.equal(getState().turnPhase, 'enemy');
});

test('turn cycling increments the grid turn after enemy phase ends', () => {
    resetToGrid();

    getState().endTurn();
    assert.equal(getState().turnPhase, 'enemy');
    assert.equal(getState().gridCurrentTurn, 1);

    getState().endTurn();
    assert.equal(getState().turnPhase, 'player');
    assert.equal(getState().gridCurrentTurn, 2);
});

test('enemy units cannot be selected during enemy phase by the player UI actions', () => {
    resetToGrid();

    getState().endTurn();
    getState().selectUnit('enemy1');

    assert.equal(getState().turnPhase, 'enemy');
    assert.equal(getState().selectedUnitId, null);
    assert.deepEqual(getState().reachableTiles, []);
});

test('attack damages the defender and counterattack damages the attacker', () => {
    configureAdjacentBattle(15);

    openActionMenuForHero();
    assert.deepEqual(getState().attackableTiles, [[4, 2]]);
    getState().chooseAction('attack');
    getState().confirmAttackAt(4, 2);

    assert.equal(enemy('enemy1').stats.hp, 5);
    assert.equal(player('hero1').stats.hp, 25);
    assert.equal(player('hero1').actionState, 'done');
    assert.equal(getState().mode, 'grid');
});

test('defeating the last enemy triggers victory rewards and chapter progression', () => {
    configureAdjacentBattle(10);

    openActionMenuForHero();
    getState().chooseAction('attack');
    getState().confirmAttackAt(4, 2);

    const state = getState();
    assert.equal(state.mode, 'play');
    assert.equal(state.currentChapterId, 'demo-2');
    assert.equal(state.coins, 50);
    assert.equal(state.visitedChapters.includes('demo-1'), true);
    assert.equal(state.unlockedChapters.includes('demo-2'), true);
    assert.equal(state.gridCurrentTurn, 1);
    assert.equal(state.enemyUnits[0]?.name, 'Gate Guard');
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
