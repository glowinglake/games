import { Scene } from 'phaser';
import { useGameStore } from '../store/useGameStore';
import type { Unit } from '../types/Unit';

export class MapScene extends Scene {
    private tileSize = 50;
    private unitSprites: Map<string, Phaser.GameObjects.Container> = new Map();
    private mapLayer: Phaser.GameObjects.Container | null = null;
    private movementHighlights: Phaser.GameObjects.Rectangle[] = [];
    private unsubscribe: (() => void) | null = null;

    constructor() {
        super('MapScene');
    }

    create() {
        console.log('MapScene created');

        // Create map layer
        this.mapLayer = this.add.container(0, 0);

        // Initial render
        this.renderMap();
        this.renderUnits();

        // Initial movement highlights (if any unit is already selected)
        const initialState = useGameStore.getState();
        this.renderMovementHighlights(initialState.validMoves);

        // Subscribe to store updates
        this.unsubscribe = useGameStore.subscribe((state) => {
            // Efficiently update units instead of re-rendering everything
            this.updateUnits(state.player_units, state.enemy_units);
        });

        // Input handling
        this.input.on('pointerdown', (pointer: Phaser.Input.Pointer) => {
            const x = Math.floor(pointer.worldX / this.tileSize);
            const y = Math.floor(pointer.worldY / this.tileSize);

            // Dispatch to store
            const store = useGameStore.getState();

            // Check if clicked on a unit
            const clickedUnit = [...store.player_units, ...store.enemy_units].find(u => u.position[0] === x && u.position[1] === y);

            if (clickedUnit) {
                if (store.selectedUnitId && store.selectedUnitId !== clickedUnit.id) {
                    // Attack logic if enemy
                    if (clickedUnit.owner === 'enemy') {
                        store.attackUnit(store.selectedUnitId, clickedUnit.id);
                        this.renderMovementHighlights([]); // Clear highlights after attack
                    } else {
                        store.selectUnit(clickedUnit.id);
                        // Render highlights immediately after selection
                        const newState = useGameStore.getState();
                        this.renderMovementHighlights(newState.validMoves);
                    }
                } else {
                    store.selectUnit(clickedUnit.id);
                    // Render highlights immediately after selection
                    const newState = useGameStore.getState();
                    this.renderMovementHighlights(newState.validMoves);
                }
            } else {
                // Move logic
                if (store.selectedUnitId && store.validMoves.some(m => m[0] === x && m[1] === y)) {
                    store.moveUnit(store.selectedUnitId, x, y);
                    this.renderMovementHighlights([]); // Clear highlights after move
                } else {
                    store.selectUnit(''); // Deselect
                    this.renderMovementHighlights([]); // Clear highlights on deselect
                }
            }
        });
    }

    renderMap() {
        // Placeholder map rendering (10x10 grid)
        const width = 15;
        const height = 10;

        for (let y = 0; y < height; y++) {
            for (let x = 0; x < width; x++) {
                const rect = this.add.rectangle(
                    x * this.tileSize + this.tileSize / 2,
                    y * this.tileSize + this.tileSize / 2,
                    this.tileSize - 2,
                    this.tileSize - 2,
                    0x333333
                );
                rect.setStrokeStyle(1, 0x666666);
                this.mapLayer?.add(rect);
            }
        }
    }

    renderUnits() {
        const state = useGameStore.getState();
        [...state.player_units, ...state.enemy_units].forEach(unit => {
            this.createUnitSprite(unit);
        });
    }

    createUnitSprite(unit: Unit) {
        const x = unit.position[0] * this.tileSize + this.tileSize / 2;
        const y = unit.position[1] * this.tileSize + this.tileSize / 2;

        const container = this.add.container(x, y);

        // Unit body
        const color = unit.owner === 'player' ? 0x0000ff : 0xff0000;
        const rect = this.add.rectangle(0, 0, 40, 40, color);

        // Add gray overlay if unit has acted
        if (unit.has_acted) {
            const overlay = this.add.rectangle(0, 0, 40, 40, 0x000000, 0.5);
            container.add(overlay);
        }

        // Unit text
        const text = this.add.text(0, 0, unit.name.substring(0, 2), {
            fontSize: '16px',
            color: '#ffffff'
        }).setOrigin(0.5);

        container.add([rect, text]);
        this.unitSprites.set(unit.id, container);
    }

    updateUnits(playerUnits: Unit[], enemyUnits: Unit[]) {
        const allUnits = [...playerUnits, ...enemyUnits];

        // Update positions
        allUnits.forEach(unit => {
            const sprite = this.unitSprites.get(unit.id);
            if (sprite) {
                const targetX = unit.position[0] * this.tileSize + this.tileSize / 2;
                const targetY = unit.position[1] * this.tileSize + this.tileSize / 2;

                // Check if unit actually moved
                const hasMoved = sprite.x !== targetX || sprite.y !== targetY;

                // Tween to new position
                this.tweens.add({
                    targets: sprite,
                    x: targetX,
                    y: targetY,
                    duration: 300, // 300ms animation
                    onComplete: () => {
                        // After movement animation completes, show action menu if this was a player move
                        if (hasMoved && unit.owner === 'player') {
                            const store = useGameStore.getState();
                            // Only show menu if this unit is selected and hasn't acted yet
                            if (store.selectedUnitId === unit.id && !unit.has_acted) {
                                useGameStore.setState({ showingActionMenu: true });
                            }
                        }
                    }
                });
            } else {
                // Create if new
                this.createUnitSprite(unit);
            }
        });

        // Remove dead units
        this.unitSprites.forEach((sprite, id) => {
            if (!allUnits.find(u => u.id === id)) {
                sprite.destroy();
                this.unitSprites.delete(id);
            }
        });
    }

    renderMovementHighlights(validMoves: [number, number][]) {
        console.log('Rendering movement highlights:', validMoves.length, 'tiles');

        // Clear existing highlights
        this.movementHighlights.forEach(rect => rect.destroy());
        this.movementHighlights = [];

        // Render new highlights
        validMoves.forEach(([x, y]) => {
            const rect = this.add.rectangle(
                x * this.tileSize + this.tileSize / 2,
                y * this.tileSize + this.tileSize / 2,
                this.tileSize - 2,
                this.tileSize - 2,
                0x87CEEB, // Light blue color
                0.5 // 50% opacity
            );
            rect.setDepth(10); // Render above map tiles but below units
            this.movementHighlights.push(rect);
        });
    }

    destroy() {
        if (this.unsubscribe) {
            this.unsubscribe();
        }
        // Scene.destroy() is not a standard method to override like this for cleanup
        // usually we listen to the shutdown event, but for now just cleaning up the sub is enough
    }
}
