import React from 'react';
import { useGameStore } from '../store/useGameStore';

export const GameUI: React.FC = () => {
    const turn = useGameStore(state => state.turn);
    const selectedUnitId = useGameStore(state => state.selectedUnitId);
    const showingActionMenu = useGameStore(state => state.showingActionMenu);
    const playerUnits = useGameStore(state => state.player_units);
    const enemyUnits = useGameStore(state => state.enemy_units);
    const endTurn = useGameStore(state => state.endTurn);
    const executeUnitAction = useGameStore(state => state.executeUnitAction);

    // Find selected unit
    const allUnits = [...playerUnits, ...enemyUnits];
    const selectedUnit = allUnits.find(u => u.id === selectedUnitId);

    const handleAction = (action: 'attack' | 'wait' | 'magic' | 'item') => {
        console.log(`Action selected: ${action}`);
        if (action === 'wait') {
            executeUnitAction('wait');
        } else if (action === 'attack') {
            executeUnitAction('attack');
        }
        // Magic and Item not implemented yet
    };

    // Debug logging
    console.log('GameUI render - showingActionMenu:', showingActionMenu, 'selectedUnitId:', selectedUnitId, 'selectedUnit:', selectedUnit);

    return (
        <div className="absolute inset-0 pointer-events-none">
            {/* Top HUD */}
            <div className="absolute top-0 left-0 w-full p-4 flex justify-between items-start pointer-events-auto">
                <div className="bg-slate-800/80 text-white p-3 rounded-lg border border-slate-600">
                    <h2 className="text-xl font-bold text-yellow-400">Turn {turn}</h2>
                    <div className="text-sm text-slate-300">Player Phase</div>
                </div>

                <button
                    onClick={endTurn}
                    className="bg-red-600 hover:bg-red-700 text-white font-bold py-2 px-4 rounded border-b-4 border-red-800 active:border-b-0 active:translate-y-1 transition-all"
                >
                    End Turn
                </button>
            </div>

            {/* Unit Info Panel (Bottom Left) */}
            {selectedUnit && (
                <div className="absolute bottom-4 left-4 bg-slate-800/90 text-white p-4 rounded-lg border border-slate-600 w-64 pointer-events-auto">
                    <h3 className="text-lg font-bold text-yellow-400 mb-2">{selectedUnit.name}</h3>
                    <div className="space-y-1 text-sm">
                        <div className="flex justify-between">
                            <span className="text-slate-400">Class:</span>
                            <span>{selectedUnit.class_type}</span>
                        </div>
                        <div className="flex justify-between">
                            <span className="text-slate-400">HP:</span>
                            <span className="text-green-400">{selectedUnit.stats.health ?? 100}</span>
                        </div>
                        <div className="flex justify-between">
                            <span className="text-slate-400">Attack:</span>
                            <span>{selectedUnit.stats.attack}</span>
                        </div>
                        <div className="flex justify-between">
                            <span className="text-slate-400">Move:</span>
                            <span>{selectedUnit.stats.move}</span>
                        </div>
                    </div>
                </div>
            )}

            {/* Action Menu - Show next to selected unit after movement */}
            {showingActionMenu && selectedUnitId && selectedUnit && (
                <div
                    className="fixed bg-slate-800/95 p-3 rounded-lg border-2 border-slate-500 pointer-events-auto flex flex-col gap-2 shadow-2xl"
                    style={{
                        left: `${selectedUnit.position[0] * 50 + 110}px`, // Tile size * x position + offset
                        top: `${selectedUnit.position[1] * 50 + 50}px`, // Tile size * y position + offset
                        zIndex: 9999,
                    }}
                >
                    <button
                        onClick={() => handleAction('attack')}
                        className="w-36 bg-slate-700 hover:bg-red-600 text-white py-2 px-4 rounded text-left transition-colors font-semibold"
                    >
                        ⚔️ Attack
                    </button>
                    <button
                        onClick={() => handleAction('magic')}
                        className="w-36 bg-slate-700 hover:bg-blue-600 text-white py-2 px-4 rounded text-left transition-colors font-semibold"
                    >
                        ✨ Magic
                    </button>
                    <button
                        onClick={() => handleAction('item')}
                        className="w-36 bg-slate-700 hover:bg-green-600 text-white py-2 px-4 rounded text-left transition-colors font-semibold"
                    >
                        🎒 Item
                    </button>
                    <button
                        onClick={() => handleAction('wait')}
                        className="w-36 bg-slate-700 hover:bg-gray-600 text-white py-2 px-4 rounded text-left transition-colors font-semibold"
                    >
                        🛑 Wait
                    </button>
                </div>
            )}
        </div>
    );
};
