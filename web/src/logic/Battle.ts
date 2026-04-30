import type { Unit } from '../types/Unit';
import type { MapData } from '../types/Map';
import type { GameState } from '../types/Game';

export class Battle {
    private static UNIT_TYPE_ADVANTAGES: Record<string, Record<string, number>> = {
        "Cavalry": { "Infantry": 1.2, "Archer": 0.8 },
        "Infantry": { "Cavalry": 0.8, "Archer": 1.2 },
        "Archer": { "Cavalry": 1.2, "Infantry": 0.8 }
    };

    static calculateDamage(attacker: Unit, defender: Unit): number {
        const attackerAttack = attacker.stats.attack || 0;
        const defenderDefense = defender.stats.defense || 0;
        const attackerLevel = attacker.level;

        let baseDamage = attackerAttack - defenderDefense;
        const levelMultiplier = 1 + (attackerLevel * 0.05);
        let finalDamage = baseDamage * levelMultiplier;

        // Type advantage
        let typeMultiplier = 1.0;
        if (this.UNIT_TYPE_ADVANTAGES[attacker.class_type] &&
            this.UNIT_TYPE_ADVANTAGES[attacker.class_type][defender.class_type]) {
            typeMultiplier = this.UNIT_TYPE_ADVANTAGES[attacker.class_type][defender.class_type];
        }
        finalDamage *= typeMultiplier;

        // Critical hit (simple random check for now, can be improved with seeded random)
        if (Math.random() < 0.10) {
            finalDamage *= 1.5;
            console.log("Critical Hit!");
        }

        return Math.max(1, Math.floor(finalDamage));
    }

    static getAttackRange(unit: Unit, map: MapData): [number, number][] {
        const attackRange = unit.stats.attack_range || 1;
        const [x, y] = unit.position;
        const possibleAttacks: [number, number][] = [];

        for (let i = -attackRange; i <= attackRange; i++) {
            for (let j = -attackRange; j <= attackRange; j++) {
                if (Math.abs(i) + Math.abs(j) <= attackRange) {
                    const targetX = x + i;
                    const targetY = y + j;
                    if (targetX >= 0 && targetX < map.width && targetY >= 0 && targetY < map.height && (targetX !== x || targetY !== y)) {
                        possibleAttacks.push([targetX, targetY]);
                    }
                }
            }
        }
        return possibleAttacks;
    }

    static calculateMovementRange(unit: Unit, map: MapData, gameState: GameState): [number, number][] {
        const range = unit.stats.move || 1;
        const [x, y] = unit.position;
        const possibleMoves: [number, number][] = [];

        const occupiedPositions = new Set<string>();
        [...gameState.player_units, ...gameState.enemy_units].forEach(u => {
            if (u.id !== unit.id) {
                occupiedPositions.add(`${u.position[0]},${u.position[1]}`);
            }
        });

        for (let i = -range; i <= range; i++) {
            for (let j = -range; j <= range; j++) {
                if (Math.abs(i) + Math.abs(j) <= range) {
                    const newX = x + i;
                    const newY = y + j;
                    if (newX >= 0 && newX < map.width && newY >= 0 && newY < map.height && !occupiedPositions.has(`${newX},${newY}`)) {
                        possibleMoves.push([newX, newY]);
                    }
                }
            }
        }
        return possibleMoves;
    }

    static getAttackableUnits(unit: Unit, gameState: GameState): Unit[] {
        const attackableUnits: Unit[] = [];
        const attackRange = unit.stats.attack_range || 1;
        const [x, y] = unit.position;

        // Determine targets based on owner
        const targets = unit.owner === 'player' ? gameState.enemy_units : gameState.player_units;

        targets.forEach(target => {
            const [ex, ey] = target.position;
            if (Math.abs(x - ex) + Math.abs(y - ey) <= attackRange) {
                attackableUnits.push(target);
            }
        });
        return attackableUnits;
    }

    // A* Pathfinding
    static findPath(start: [number, number], end: [number, number], map: MapData): [number, number][] {
        const openSet: { pos: [number, number], f: number }[] = [{ pos: start, f: 0 }];
        const cameFrom = new Map<string, [number, number]>();

        const gScore = new Map<string, number>();
        gScore.set(`${start[0]},${start[1]}`, 0);

        const fScore = new Map<string, number>();
        fScore.set(`${start[0]},${start[1]}`, this.heuristic(start, end));

        while (openSet.length > 0) {
            // Sort by f score (lowest first)
            openSet.sort((a, b) => a.f - b.f);
            const current = openSet.shift()!.pos;
            const currentKey = `${current[0]},${current[1]}`;

            if (current[0] === end[0] && current[1] === end[1]) {
                return this.reconstructPath(cameFrom, current);
            }

            const neighbors = [
                [0, 1], [0, -1], [1, 0], [-1, 0]
            ];

            for (const [dx, dy] of neighbors) {
                const neighbor: [number, number] = [current[0] + dx, current[1] + dy];
                const neighborKey = `${neighbor[0]},${neighbor[1]}`;

                if (neighbor[0] < 0 || neighbor[0] >= map.width || neighbor[1] < 0 || neighbor[1] >= map.height) {
                    continue;
                }

                // Simple movement cost for now (can be enhanced with terrain data)
                const moveCost = 1;
                const tentativeGScore = (gScore.get(currentKey) || Infinity) + moveCost;

                if (tentativeGScore < (gScore.get(neighborKey) || Infinity)) {
                    cameFrom.set(neighborKey, current);
                    gScore.set(neighborKey, tentativeGScore);
                    const f = tentativeGScore + this.heuristic(neighbor, end);
                    fScore.set(neighborKey, f);

                    if (!openSet.some(item => item.pos[0] === neighbor[0] && item.pos[1] === neighbor[1])) {
                        openSet.push({ pos: neighbor, f });
                    }
                }
            }
        }

        return []; // No path found
    }

    private static heuristic(a: [number, number], b: [number, number]): number {
        return Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]);
    }

    private static reconstructPath(cameFrom: Map<string, [number, number]>, current: [number, number]): [number, number][] {
        const totalPath: [number, number][] = [current];
        let currentKey = `${current[0]},${current[1]}`;

        while (cameFrom.has(currentKey)) {
            current = cameFrom.get(currentKey)!;
            currentKey = `${current[0]},${current[1]}`;
            totalPath.unshift(current);
        }
        return totalPath;
    }
}
