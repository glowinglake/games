import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { tileClassName, unitPieceStyle } from '../src/components/gameBoardPresentation';
import { useGameStore } from '../src/store/useGameStore';
import { installMockWindow } from './helpers';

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
