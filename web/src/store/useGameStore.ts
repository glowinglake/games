import { create } from 'zustand';
import type { GameState } from '../types/Game';
import { Battle } from '../logic/Battle';

interface GameStore extends GameState {
    // UI State
    selectedUnitId: string | null;
    hoveredTile: [number, number] | null;
    validMoves: [number, number][];
    validAttacks: [number, number][];
    menuState: 'main' | 'chapter_select' | 'campaign_select' | 'battle' | 'game_end';
    showingActionMenu: boolean; // True when showing action menu after movement

    // Actions
    loadCampaign: (campaignId: string) => Promise<void>;
    selectUnit: (unitId: string) => void;
    moveUnit: (unitId: string, x: number, y: number) => void;
    attackUnit: (attackerId: string, defenderId: string) => void;
    executeUnitAction: (action: 'attack' | 'wait' | 'cancel') => void;
    endTurn: () => void;
    setHoveredTile: (x: number, y: number) => void;
}

export const useGameStore = create<GameStore>((set, get) => ({
    // Initial State
    current_map: { id: '', width: 0, height: 0, tiles: [], initial_units: [] },
    player_units: [],
    enemy_units: [],
    turn: 1,
    alignment: 0,
    events: [],
    current_chapter_id: '',
    current_campaign_id: '',

    selectedUnitId: null,
    hoveredTile: null,
    validMoves: [],
    validAttacks: [],
    menuState: 'main',
    showingActionMenu: false,

    loadCampaign: async (campaignId: string) => {
        // In a real app, fetch JSONs here. For now, we assume they are loaded or passed in.
        // This is a placeholder for the actual data loading logic
        console.log(`Loading campaign ${campaignId}`);
        // set({ menuState: 'battle' });
    },

    selectUnit: (unitId: string) => {
        const state = get();

        // Don't allow selecting units while action menu is showing
        if (state.showingActionMenu) {
            console.log('Action menu is showing, ignoring unit selection');
            return;
        }

        const unit = [...state.player_units, ...state.enemy_units].find(u => u.id === unitId);

        console.log('selectUnit called:', unitId, 'found unit:', unit);

        if (unit && unit.owner === 'player' && !unit.has_acted) {
            const moves = Battle.calculateMovementRange(unit, state.current_map, state);
            console.log('Valid moves calculated:', moves);
            set({ selectedUnitId: unitId, validMoves: moves });
        } else {
            console.log('Deselecting unit');
            set({ selectedUnitId: null, validMoves: [] });
        }
    },

    moveUnit: (unitId: string, x: number, y: number) => {
        const state = get();
        const unitIndex = state.player_units.findIndex(u => u.id === unitId);

        if (unitIndex !== -1) {
            const newUnits = [...state.player_units];
            newUnits[unitIndex] = {
                ...newUnits[unitIndex],
                position: [x, y],
                // Don't mark as acted yet - wait for action menu choice
            };

            console.log('Unit moved to new position, animation will show menu when complete');

            set({
                player_units: newUnits,
                validMoves: []
                // Don't set showingActionMenu here - let the animation callback handle it
            });

            // Check for attack targets after move
            // In a real UI, we'd show an action menu here (Attack, Wait, etc.)
        }
    },

    executeUnitAction: (action: 'attack' | 'wait' | 'cancel') => {
        const state = get();
        if (!state.selectedUnitId) return;

        const unitIndex = state.player_units.findIndex(u => u.id === state.selectedUnitId);
        if (unitIndex === -1) return;

        if (action === 'wait') {
            // Mark unit as acted and hide menu
            const newUnits = [...state.player_units];
            newUnits[unitIndex] = { ...newUnits[unitIndex], has_acted: true };
            set({
                player_units: newUnits,
                selectedUnitId: null,
                showingActionMenu: false
            });
        } else if (action === 'attack') {
            // Show attack range (will be shown in UI)
            const unit = state.player_units[unitIndex];
            const attackableUnits = Battle.getAttackableUnits(unit, state);
            console.log('Attackable units:', attackableUnits);
            // For now, just hide menu - attack implementation would go here
            set({ showingActionMenu: false });
        } else if (action === 'cancel') {
            // Cancel and allow repositioning (would undo move in full implementation)
            set({
                showingActionMenu: false,
                selectedUnitId: null
            });
        }
    },

    attackUnit: (attackerId: string, defenderId: string) => {
        const state = get();
        const attacker = [...state.player_units, ...state.enemy_units].find(u => u.id === attackerId);
        const defender = [...state.player_units, ...state.enemy_units].find(u => u.id === defenderId);

        if (attacker && defender) {
            const damage = Battle.calculateDamage(attacker, defender);
            console.log(`${attacker.name} attacks ${defender.name} for ${damage} damage`);

            // Update defender HP
            const isEnemy = defender.owner === 'enemy';
            if (isEnemy) {
                const enemyIndex = state.enemy_units.findIndex(u => u.id === defenderId);
                if (enemyIndex !== -1) {
                    const newEnemies = [...state.enemy_units];
                    const newStats = { ...newEnemies[enemyIndex].stats };
                    newStats.health = (newStats.health || 0) - damage;
                    newEnemies[enemyIndex] = { ...newEnemies[enemyIndex], stats: newStats };

                    // Remove if dead
                    if (newStats.health <= 0) {
                        newEnemies.splice(enemyIndex, 1);
                    }
                    set({ enemy_units: newEnemies });
                }
            } else {
                // Handle player damage similarly
            }

            // Mark attacker as acted
            const playerIndex = state.player_units.findIndex(u => u.id === attackerId);
            if (playerIndex !== -1) {
                const newPlayers = [...state.player_units];
                newPlayers[playerIndex] = { ...newPlayers[playerIndex], has_acted: true };
                set({ player_units: newPlayers });
            }
        }
    },

    endTurn: () => {
        const state = get();
        // Reset all player units
        const newPlayers = state.player_units.map(u => ({ ...u, has_acted: false }));
        // Reset all enemy units
        const newEnemies = state.enemy_units.map(u => ({ ...u, has_acted: false }));

        set({
            player_units: newPlayers,
            enemy_units: newEnemies,
            turn: state.turn + 1
        });

        // Trigger Enemy AI (placeholder)
        console.log("Enemy Turn");
    },

    setHoveredTile: (x: number, y: number) => {
        set({ hoveredTile: [x, y] });
    }
}));
