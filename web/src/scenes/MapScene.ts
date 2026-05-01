import { Scene } from 'phaser';
import { useGameStore } from '../store/useGameStore';
import type { Unit } from '../types/Unit';

interface UnitSprite {
    container: Phaser.GameObjects.Container;
    body: Phaser.GameObjects.Rectangle;
    label: Phaser.GameObjects.Text;
    tile: [number, number];
}

export class MapScene extends Scene {
    private tileSize = 50;
    private unitSprites: Map<string, UnitSprite> = new Map();
    private mapLayer: Phaser.GameObjects.Container | null = null;
    private highlights: Phaser.GameObjects.Rectangle[] = [];
    private unsubscribe: (() => void) | null = null;
    private renderedMapId = '';

    constructor() {
        super('MapScene');
    }

    create() {
        this.input.mouse?.disableContextMenu();
        this.mapLayer = this.add.container(0, 0);
        this.events.once('shutdown', this.cleanup, this);
        this.events.once('destroy', this.cleanup, this);

        const initialState = useGameStore.getState();
        this.renderMap();
        this.renderHighlights();
        this.updateUnits([...initialState.playerUnits, ...initialState.enemyUnits]);

        this.unsubscribe = useGameStore.subscribe((state) => {
            if (!this.canRender()) return;
            if (state.currentMap.id !== this.renderedMapId) {
                this.renderMap();
            }
            this.renderHighlights();
            this.updateUnits([...state.playerUnits, ...state.enemyUnits]);
        });

        this.input.on('pointerdown', (pointer: Phaser.Input.Pointer) => {
            const store = useGameStore.getState();
            if (store.mode !== 'grid') return;

            if (pointer.rightButtonDown()) {
                store.cancelAction();
                return;
            }

            const tile = this.pointerToTile(pointer);
            if (!tile) return;

            const [x, y] = tile;
            const clickedUnit = [...store.playerUnits, ...store.enemyUnits].find(
                (unit) => unit.position[0] === x && unit.position[1] === y,
            );
            const selectedUnit = store.playerUnits.find((unit) => unit.id === store.selectedUnitId);

            if (selectedUnit?.actionState === 'attack_pending') {
                store.confirmAttackAt(x, y);
                return;
            }

            if (clickedUnit) {
                store.selectUnit(clickedUnit.id);
                return;
            }

            if (store.selectedUnitId) {
                store.moveSelectedUnit(x, y);
            }
        });

        this.input.on('pointermove', (pointer: Phaser.Input.Pointer) => {
            const store = useGameStore.getState();
            if (store.mode !== 'grid') return;

            const tile = this.pointerToTile(pointer);
            if (!tile) {
                store.clearHover();
                return;
            }

            store.handleHoverTile(tile[0], tile[1]);
        });

        this.input.on('pointerout', () => {
            useGameStore.getState().clearHover();
        });
    }

    private pointerToTile(pointer: Phaser.Input.Pointer): [number, number] | null {
        const map = useGameStore.getState().currentMap;
        const x = Math.floor(pointer.worldX / this.tileSize);
        const y = Math.floor(pointer.worldY / this.tileSize);
        if (x < 0 || x >= map.width || y < 0 || y >= map.height) {
            return null;
        }
        return [x, y];
    }

    private canRender() {
        return Boolean(this.sys?.displayList && this.add);
    }

    private renderMap() {
        if (!this.canRender()) return;
        const map = useGameStore.getState().currentMap;
        this.renderedMapId = map.id;
        this.mapLayer?.removeAll(true);

        for (let y = 0; y < map.height; y += 1) {
            for (let x = 0; x < map.width; x += 1) {
                const rect = this.add.rectangle(
                    x * this.tileSize + this.tileSize / 2,
                    y * this.tileSize + this.tileSize / 2,
                    this.tileSize - 2,
                    this.tileSize - 2,
                    0x2f3432,
                );
                rect.setStrokeStyle(1, 0x59615e);
                this.mapLayer?.add(rect);
            }
        }
    }

    private updateUnits(units: Unit[]) {
        if (!this.canRender()) return;
        units.forEach((unit) => {
            const sprite = this.unitSprites.get(unit.id);
            if (!sprite) {
                this.unitSprites.set(unit.id, this.createUnitSprite(unit));
                return;
            }

            const targetX = unit.position[0] * this.tileSize + this.tileSize / 2;
            const targetY = unit.position[1] * this.tileSize + this.tileSize / 2;
            if (sprite.tile[0] !== unit.position[0] || sprite.tile[1] !== unit.position[1]) {
                this.tweens.killTweensOf(sprite.container);
                sprite.container.setPosition(targetX, targetY);
                sprite.tile = [unit.position[0], unit.position[1]];
            }
            this.styleUnitSprite(sprite, unit);
        });

        this.unitSprites.forEach((sprite, id) => {
            if (!units.some((unit) => unit.id === id)) {
                sprite.container.destroy();
                this.unitSprites.delete(id);
            }
        });
    }

    private createUnitSprite(unit: Unit): UnitSprite {
        const x = unit.position[0] * this.tileSize + this.tileSize / 2;
        const y = unit.position[1] * this.tileSize + this.tileSize / 2;
        const container = this.add.container(x, y);
        container.setDepth(20);

        const body = this.add.rectangle(0, 0, 40, 40, 0xffffff);
        const label = this.add.text(0, 0, unit.name.substring(0, 2), {
            fontSize: '16px',
            color: '#ffffff',
            fontStyle: 'bold',
        }).setOrigin(0.5);

        container.add([body, label]);
        const sprite = { container, body, label, tile: [unit.position[0], unit.position[1]] as [number, number] };
        this.styleUnitSprite(sprite, unit);
        return sprite;
    }

    private styleUnitSprite(sprite: UnitSprite, unit: Unit) {
        const baseColor = unit.owner === 'player' ? 0x1459ff : 0xf03a21;
        const actedColor = unit.owner === 'player' ? 0x4d6d8f : 0x874238;
        const selectedColor = 0xf1c84b;
        const fillColor = unit.actionState === 'selected' || unit.actionState === 'moved_pending' || unit.actionState === 'attack_pending'
            ? selectedColor
            : unit.actionState === 'done'
                ? actedColor
                : baseColor;

        sprite.body.setFillStyle(fillColor);
        sprite.body.setStrokeStyle(unit.actionState === 'done' ? 1 : 2, 0xf4f7fb);
        sprite.label.setText(unit.name.substring(0, 2));
    }

    private renderHighlights() {
        if (!this.canRender()) return;
        const state = useGameStore.getState();
        this.highlights.forEach((highlight) => highlight.destroy());
        this.highlights = [];

        const drawTile = (tile: [number, number], color: number, alpha: number) => {
            const rect = this.add.rectangle(
                tile[0] * this.tileSize + this.tileSize / 2,
                tile[1] * this.tileSize + this.tileSize / 2,
                this.tileSize - 2,
                this.tileSize - 2,
                color,
                alpha,
            );
            rect.setDepth(10);
            this.highlights.push(rect);
        };

        state.reachableTiles.forEach((tile) => drawTile(tile, 0x86c5da, 0.5));
        state.attackPreviewTiles.forEach((tile) => drawTile(tile, 0xc24135, 0.35));
        state.attackableTiles.forEach((tile) => drawTile(tile, 0xff3c2e, 0.65));
    }

    private cleanup() {
        this.unsubscribe?.();
        this.unsubscribe = null;
        this.highlights.forEach((highlight) => highlight.destroy());
        this.highlights = [];
        this.unitSprites.forEach((sprite) => sprite.container.destroy());
        this.unitSprites.clear();
        this.mapLayer = null;
    }
}
