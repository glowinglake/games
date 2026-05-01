import assert from 'node:assert/strict';
import { beforeEach, test } from 'vitest';
import { maxHpFor, maxMpFor, statPercent, tileClassName, unitClassName, unitPieceStyle } from '../src/components/gameBoardPresentation';
import { useGameStore } from '../src/store/useGameStore';
import { installMockWindow, makeUnit } from './helpers';

const getState = () => useGameStore.getState();

beforeEach(() => {
    installMockWindow();
    getState().startNewGame();
    getState().enterGrid();
});

test('grid UI renders reachable tile classes from store selection state', () => {
    getState().selectUnit('hero2');
    const selectedUnit = getState().playerUnits.find((unit) => unit.id === 'hero2');

    const className = tileClassName(5, 3, {
        reachableTiles: getState().reachableTiles,
        attackPreviewTiles: getState().attackPreviewTiles,
        attackableTiles: getState().attackableTiles,
        selectedUnit,
    });

    assert.match(className, /tile-reachable/);
});

test('grid UI renders unit pieces at pending move coordinates before action confirmation', () => {
    getState().selectUnit('hero2');
    getState().moveSelectedUnit(5, 3);
    const movedUnit = getState().playerUnits.find((unit) => unit.id === 'hero2');

    assert.ok(movedUnit);
    assert.deepEqual(unitPieceStyle(movedUnit), {
        left: '255px',
        top: '155px',
    });
});

test('unit presentation helpers expose HP and MP max values for bars and panels', () => {
    const unit = makeUnit({
        stats: { hp: 7, maxHp: 20, mp: 3, maxMp: 10, attack: 7, defense: 2, move: 3 },
    });

    assert.equal(maxHpFor(unit), 20);
    assert.equal(maxMpFor(unit), 10);
    assert.equal(statPercent(unit.stats.hp, maxHpFor(unit)), 35);
    assert.equal(statPercent(unit.stats.mp, maxMpFor(unit)), 30);
    assert.equal(maxMpFor(makeUnit({ stats: { hp: 7, maxHp: 20, mp: 0, maxMp: 0, attack: 7, defense: 2, move: 3 } })), 0);
});

test('unit class names include attack and ownership-neutral state hooks', () => {
    const unit = makeUnit({ id: 'hero2', actionState: 'done' });

    assert.match(unitClassName(unit, 'hero2'), /unit-player/);
    assert.match(unitClassName(unit, 'hero2'), /unit-done/);
    assert.match(unitClassName(unit, 'hero2'), /unit-active/);
});

test('grid UI marks the selected unit tile distinctly', () => {
    getState().selectUnit('hero2');
    const selectedUnit = getState().playerUnits.find((unit) => unit.id === 'hero2');

    const className = tileClassName(3, 2, {
        reachableTiles: getState().reachableTiles,
        attackPreviewTiles: getState().attackPreviewTiles,
        attackableTiles: getState().attackableTiles,
        selectedUnit,
    });

    assert.match(className, /tile-selected-unit/);
});

test('presentation helpers cover neutral, enemy, attack, and stat clamp branches', () => {
    const enemyUnit = makeUnit({ id: 'enemy', owner: 'enemy', actionState: 'not_yet' });

    assert.equal(unitClassName(enemyUnit, null), 'unit-piece unit-enemy');
    assert.equal(tileClassName(1, 1, {
        reachableTiles: [],
        attackPreviewTiles: [[1, 1]],
        attackableTiles: [[1, 1]],
    }), 'tile-button tile-attack-preview tile-attackable');

    assert.equal(maxHpFor(makeUnit({ stats: { hp: 25, maxHp: 20, mp: 1, maxMp: 1, attack: 1, defense: 1, move: 1 } })), 25);
    assert.equal(maxHpFor(makeUnit({ stats: { hp: 9, mp: 1, attack: 1, defense: 1, move: 1 } })), 9);
    assert.equal(maxMpFor(makeUnit({ stats: { hp: 9, maxHp: 9, mp: 4, attack: 1, defense: 1, move: 1 } })), 4);
    assert.equal(statPercent(-3, 10), 0);
    assert.equal(statPercent(15, 10), 100);
});
