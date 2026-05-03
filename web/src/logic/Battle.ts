import type { MapData } from '../types/Map';
import type { Unit } from '../types/Unit';

export const tileKey = ([x, y]: [number, number]): string => `${x},${y}`;

export const isInsideMap = ([x, y]: [number, number], map: MapData): boolean =>
    x >= 0 && x < map.width && y >= 0 && y < map.height;

const COUNTERATTACK_DAMAGE_RATIO = 0.7;

export class Battle {
    private static movementSearch(unit: Unit, map: MapData, units: Unit[]) {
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
        const previous = new Map<string, string | null>([[tileKey(unit.position), null]]);
        const tiles = new Map<string, [number, number]>([[tileKey(unit.position), unit.position]]);

        while (queue.length > 0) {
            const current = queue.shift();
            if (!current) break;

            const [x, y] = current.tile;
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
                previous.set(key, tileKey(current.tile));
                tiles.set(key, neighbor);
                queue.push({ tile: neighbor, distance: current.distance + 1 });
            });
        }

        return { occupied, previous, tiles };
    }

    static calculateReachableTiles(unit: Unit, map: MapData, units: Unit[]): [number, number][] {
        const { occupied, tiles } = this.movementSearch(unit, map, units);
        return [...tiles.entries()]
            .filter(([key]) => key !== tileKey(unit.position) && !occupied.has(key))
            .map(([, tile]) => tile);
    }

    static findMovementPath(
        unit: Unit,
        destination: [number, number],
        map: MapData,
        units: Unit[],
    ): [number, number][] | null {
        const destinationKey = tileKey(destination);
        const { occupied, previous, tiles } = this.movementSearch(unit, map, units);
        if (occupied.has(destinationKey) || !previous.has(destinationKey)) return null;

        const path: [number, number][] = [];
        let currentKey: string | null = destinationKey;
        while (currentKey) {
            const tile = tiles.get(currentKey);
            if (!tile) return null;
            path.unshift(tile);
            currentKey = previous.get(currentKey) ?? null;
        }

        return path;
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

    static counterattackDamage(attacker: Unit): number {
        return Math.max(1, Math.floor(attacker.stats.attack * COUNTERATTACK_DAMAGE_RATIO));
    }

    static applyDamage(defender: Unit, damage: number): Unit | null {
        const hp = defender.stats.hp - Math.max(0, damage);
        if (hp <= 0) return null;
        return {
            ...defender,
            stats: {
                ...defender.stats,
                hp,
            },
        };
    }

    static applySimpleDamage(defender: Unit, attacker: Unit): Unit | null {
        return this.applyDamage(defender, attacker.stats.attack);
    }
}
