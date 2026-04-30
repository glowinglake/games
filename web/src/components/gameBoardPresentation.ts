import type { Unit } from '../types/Unit';

interface TileClassOptions {
    reachableTiles: [number, number][];
    attackPreviewTiles: [number, number][];
    attackableTiles: [number, number][];
    selectedUnit?: Unit;
}

export const isTileInList = (x: number, y: number, tiles: [number, number][]): boolean =>
    tiles.some(([tileX, tileY]) => tileX === x && tileY === y);

export const unitClassName = (unit: Unit, selectedUnitId: string | null): string => [
    'unit-piece',
    unit.owner === 'player' ? 'unit-player' : 'unit-enemy',
    unit.actionState === 'done' ? 'unit-done' : '',
    unit.id === selectedUnitId ? 'unit-active' : '',
].filter(Boolean).join(' ');

export const tileClassName = (x: number, y: number, options: TileClassOptions) => {
    const classes = ['tile-button'];
    if (isTileInList(x, y, options.reachableTiles)) classes.push('tile-reachable');
    if (isTileInList(x, y, options.attackPreviewTiles)) classes.push('tile-attack-preview');
    if (isTileInList(x, y, options.attackableTiles)) classes.push('tile-attackable');
    if (options.selectedUnit?.position[0] === x && options.selectedUnit.position[1] === y) {
        classes.push('tile-selected-unit');
    }
    return classes.join(' ');
};

export const unitPieceStyle = (unit: Unit, tileSize = 50, inset = 5) => ({
    left: `${unit.position[0] * tileSize + inset}px`,
    top: `${unit.position[1] * tileSize + inset}px`,
});
