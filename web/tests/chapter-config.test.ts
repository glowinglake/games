import assert from 'node:assert/strict';
import { test } from 'vitest';
import { DEMO_CHAPTERS, cloneChapterUnits, getChapterById } from '../src/data/demoGame';
import { defaultUnitTraitsById } from '../src/data/unitRoster';

test('chapter configs define placements while unit traits live in the roster json', () => {
    const prologue = getChapterById('demo-1');
    assert.ok(prologue);

    assert.deepEqual(prologue.grid.friendUnits, [
        { unitId: 'hero1', position: [2, 2] },
        { unitId: 'hero2', position: [3, 2] },
    ]);
    assert.deepEqual(prologue.grid.enemyUnits, [
        { unitId: 'enemy1', position: [6, 6] },
    ]);
    assert.equal('stats' in prologue.grid.friendUnits[0], false);
    assert.equal(defaultUnitTraitsById.hero1.name, 'Cao Cao');
    assert.equal(defaultUnitTraitsById.hero2.stats.move, 3);
});

test('chapter hydration merges placement config with saved-progress unit traits', () => {
    const chapterTwo = getChapterById('demo-2');
    assert.ok(chapterTwo);

    const units = cloneChapterUnits(chapterTwo);

    assert.equal(units.playerUnits[0]?.id, 'hero1');
    assert.equal(units.playerUnits[0]?.name, 'Cao Cao');
    assert.deepEqual(units.playerUnits[0]?.position, [1, 1]);
    assert.equal(units.playerUnits[0]?.owner, 'player');
    assert.equal(units.enemyUnits[0]?.id, 'gateGuard');
    assert.equal(units.enemyUnits[0]?.name, 'Gate Guard');
    assert.deepEqual(units.enemyUnits[0]?.position, [6, 6]);
    assert.equal(units.enemyUnits[0]?.owner, 'enemy');
});

test('all configured chapters are exported from the chapter assets index', () => {
    assert.deepEqual(DEMO_CHAPTERS.map((chapter) => chapter.id), ['demo-1', 'demo-2']);
});
