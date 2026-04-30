import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { listSaveSlots, loadSaveSlot, saveToSlot } from '../src/logic/saves';
import { baseSaveState, installMockWindow } from './helpers';

let localStorage: Storage;

beforeEach(() => {
    localStorage = installMockWindow();
});

test('saveToSlot trims slot names and loadSaveSlot returns the serialized state', () => {
    const state = baseSaveState();

    const slot = saveToSlot('  campaign  ', state);
    const loaded = loadSaveSlot('campaign');

    assert.equal(slot.name, 'campaign');
    assert.equal(localStorage.getItem('ccz-save:campaign') !== null, true);
    assert.deepEqual(loaded, state);
});

test('listSaveSlots returns valid saves sorted newest first', () => {
    const state = baseSaveState();
    localStorage.setItem('ccz-save:old', JSON.stringify({ savedAt: '2024-01-01T00:00:00.000Z', state }));
    localStorage.setItem('ccz-save:new', JSON.stringify({ savedAt: '2025-01-01T00:00:00.000Z', state }));
    localStorage.setItem('unrelated', 'ignored');

    assert.deepEqual(listSaveSlots(), [
        { name: 'new', savedAt: '2025-01-01T00:00:00.000Z' },
        { name: 'old', savedAt: '2024-01-01T00:00:00.000Z' },
    ]);
});

test('invalid save entries are rejected and removed', () => {
    localStorage.setItem('ccz-save:broken-json', '{nope');
    localStorage.setItem('ccz-save:bad-shape', JSON.stringify({ savedAt: '2025-01-01T00:00:00.000Z', state: { coins: 3 } }));

    assert.deepEqual(listSaveSlots(), []);
    assert.equal(localStorage.getItem('ccz-save:broken-json'), null);
    assert.equal(localStorage.getItem('ccz-save:bad-shape'), null);
});

test('loadSaveSlot removes corrupt or malformed slots and returns null', () => {
    localStorage.setItem('ccz-save:bad-json', '{');
    localStorage.setItem('ccz-save:bad-state', JSON.stringify({ savedAt: '2025-01-01T00:00:00.000Z', state: { currentChapterId: 1 } }));

    assert.equal(loadSaveSlot('bad-json'), null);
    assert.equal(loadSaveSlot('bad-state'), null);
    assert.equal(localStorage.getItem('ccz-save:bad-json'), null);
    assert.equal(localStorage.getItem('ccz-save:bad-state'), null);
});

test('saveToSlot is a no-op for blank names', () => {
    const slot = saveToSlot('   ', baseSaveState());

    assert.equal(slot.name, '');
    assert.equal(localStorage.length, 0);
});
