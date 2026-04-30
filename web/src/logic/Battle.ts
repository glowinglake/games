import type { MapData } from '../types/Map';
import type { Unit } from '../types/Unit';

export const tileKey = ([x, y]: [number, number]): string => `${x},${y}`;

export const isInsideMap = ([x, y]: [number, number], map: MapData): boolean =>
    x >= 0 && x < map.width && y >= 0 && y < map.height;

export class Battle {
    static calculateReachableTiles(unit: Unit, map: MapData, units: Unit[]): [number, number][] {
        const occupied = new Set(
            units
                .filter((candidate) => candidate.id !== unit.id)
                .map((candidate) => tileKey(candidate.position)),
        );
        const blocking = new Set(
            units
                .filter((candidate) => candidate.id !== unit.id && candidate.owner !== unit.owner)
                .map((candidate) => tileKey(candidate.position)),
        );
        const visited = new Set<string>([tileKey(unit.position)]);
        const queue: Array<{ tile: [number, number]; distance: number }> = [
            { tile: unit.position, distance: 0 },
        ];
        const reachable: [number, number][] = [];

        while (queue.length > 0) {
            const current = queue.shift();
            if (!current) break;

            const [x, y] = current.tile;
            if (current.distance > 0 && !occupied.has(tileKey(current.tile))) {
                reachable.push(current.tile);
            }

            if (current.distance >= unit.stats.move) {
                continue;
            }

            const neighbors: [number, number][] = [
                [x + 1, y],
                [x - 1, y],
                [x, y + 1],
                [x, y - 1],
            ];

            neighbors.forEach((neighbor) => {
                const key = tileKey(neighbor);
                if (!isInsideMap(neighbor, map) || visited.has(key) || blocking.has(key)) {
                    return;
                }
                visited.add(key);
                queue.push({ tile: neighbor, distance: current.distance + 1 });
            });
        }

        return reachable;
    }

    static adjacentTiles(unit: Unit): [number, number][] {
        const [x, y] = unit.position;
        return [
            [x + 1, y],
            [x - 1, y],
            [x, y + 1],
            [x, y - 1],
        ];
    }

    static attackableTiles(unit: Unit, units: Unit[], map: MapData): [number, number][] {
        return this.adjacentTiles(unit).filter((tile) => {
            if (!isInsideMap(tile, map)) return false;
            const target = units.find((candidate) => tileKey(candidate.position) === tileKey(tile));
            return Boolean(target && target.owner !== unit.owner);
        });
    }

    static applySimpleDamage(defender: Unit, attacker: Unit): Unit | null {
        const hp = defender.stats.hp - attacker.stats.attack;
        if (hp <= 0) return null;
        return {
            ...defender,
            stats: {
                ...defender.stats,
                hp,
            },
        };
    }
}
