import assert from 'node:assert/strict';
import { test } from 'vitest';
import { Battle, isInsideMap, tileKey } from '../src/logic/Battle';
import { hasTile, makeMap, makeUnit } from './helpers';

test('tile helpers identify map bounds and stable tile keys', () => {
    const map = makeMap(3, 3);

    assert.equal(tileKey([2, 1]), '2,1');
    assert.equal(isInsideMap([0, 0], map), true);
    assert.equal(isInsideMap([2, 2], map), true);
    assert.equal(isInsideMap([-1, 0], map), false);
    assert.equal(isInsideMap([3, 0], map), false);
});

test('reachable tiles use BFS range, map bounds, and enemy blocking', () => {
    const map = makeMap(5, 5);
    const unit = makeUnit({ id: 'hero', position: [1, 1], stats: { hp: 20, mp: 5, attack: 7, defense: 2, move: 2 } });
    const blocker = makeUnit({ id: 'ally', position: [2, 1] });
    const enemy = makeUnit({ id: 'enemy', owner: 'enemy', position: [1, 2] });

    const reachable = Battle.calculateReachableTiles(unit, map, [unit, blocker, enemy]);

    assert.equal(hasTile(reachable, 1, 1), false);
    assert.equal(hasTile(reachable, 2, 1), false);
    assert.equal(hasTile(reachable, 1, 2), false);
    assert.equal(hasTile(reachable, 3, 1), true);
    assert.equal(hasTile(reachable, 0, 1), true);
    assert.equal(hasTile(reachable, 1, 0), true);
    assert.equal(hasTile(reachable, 0, 0), true);
    assert.equal(reachable.every(([x, y]) => isInsideMap([x, y], map)), true);
});

test('movement paths pass through allies but do not allow landing on occupied tiles', () => {
    const map = makeMap(5, 5);
    const unit = makeUnit({ id: 'hero', position: [1, 1], stats: { hp: 20, mp: 5, attack: 7, defense: 2, move: 2 } });
    const ally = makeUnit({ id: 'ally', position: [2, 1] });
    const enemy = makeUnit({ id: 'enemy', owner: 'enemy', position: [1, 2] });

    const path = Battle.findMovementPath(unit, [3, 1], map, [unit, ally, enemy]);

    assert.deepEqual(path, [[1, 1], [2, 1], [3, 1]]);
    assert.equal(Battle.findMovementPath(unit, [2, 1], map, [unit, ally, enemy]), null);
    assert.equal(path?.every((tile, index) => {
        if (index === 0) return true;
        const previous = path[index - 1];
        return Math.abs(tile[0] - previous[0]) + Math.abs(tile[1] - previous[1]) === 1;
    }), true);
});

test('attackable tiles only include adjacent enemies inside the map', () => {
    const map = makeMap(4, 4);
    const hero = makeUnit({ id: 'hero', position: [1, 1] });
    const adjacentEnemy = makeUnit({ id: 'enemy-a', owner: 'enemy', position: [2, 1] });
    const diagonalEnemy = makeUnit({ id: 'enemy-b', owner: 'enemy', position: [2, 2] });
    const adjacentAlly = makeUnit({ id: 'ally', owner: 'player', position: [1, 2] });

    const attackable = Battle.attackableTiles(hero, [hero, adjacentEnemy, diagonalEnemy, adjacentAlly], map);

    assert.deepEqual(attackable, [[2, 1]]);
});

test('simple damage subtracts attack and removes defeated units without mutating the defender', () => {
    const defender = makeUnit({ id: 'defender', stats: { hp: 10, mp: 0, attack: 4, defense: 2, move: 2 } });
    const attacker = makeUnit({ id: 'attacker', stats: { hp: 30, mp: 0, attack: 7, defense: 2, move: 2 } });

    const damaged = Battle.applySimpleDamage(defender, attacker);
    assert.equal(damaged?.stats.hp, 3);
    assert.equal(defender.stats.hp, 10);

    const defeated = Battle.applySimpleDamage(defender, makeUnit({ stats: { hp: 30, mp: 0, attack: 10, defense: 2, move: 2 } }));
    assert.equal(defeated, null);
});

test('counterattack damage is seventy percent of attack rounded down with a minimum of one', () => {
    assert.equal(Battle.counterattackDamage(makeUnit({ stats: { hp: 10, mp: 0, attack: 10, defense: 2, move: 2 } })), 7);
    assert.equal(Battle.counterattackDamage(makeUnit({ stats: { hp: 10, mp: 0, attack: 5, defense: 2, move: 2 } })), 3);
    assert.equal(Battle.counterattackDamage(makeUnit({ stats: { hp: 10, mp: 0, attack: 1, defense: 2, move: 2 } })), 1);
});
