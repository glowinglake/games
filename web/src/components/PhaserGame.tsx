import { useEffect, useRef } from 'react';
import Phaser from 'phaser';
import { BootScene } from '../scenes/BootScene';
import { MapScene } from '../scenes/MapScene';
import { useGameStore } from '../store/useGameStore';

export const PhaserGame = () => {
    const gameRef = useRef<Phaser.Game | null>(null);

    useEffect(() => {
        if (gameRef.current) return;

        const config: Phaser.Types.Core.GameConfig = {
            type: Phaser.AUTO,
            width: 800,
            height: 600,
            parent: 'phaser-container',
            scene: [BootScene, MapScene], // Add MapScene
            physics: {
                default: 'arcade',
                arcade: {
                    gravity: { y: 0, x: 0 },
                    debug: true
                }
            }
        };

        gameRef.current = new Phaser.Game(config);

        // Initialize some test data
        useGameStore.setState({
            current_map: { id: 'test', width: 15, height: 10, tiles: [], initial_units: [] },
            player_units: [
                { id: 'p1', name: 'Cao Cao', class_type: 'Cavalry', stats: { move: 5, attack: 10 }, position: [2, 2], owner: 'player', level: 1, exp: 0, equipment: [], loyalty: 100, skills: [] },
                { id: 'p2', name: 'Xiahou', class_type: 'Infantry', stats: { move: 3, attack: 8 }, position: [3, 3], owner: 'player', level: 1, exp: 0, equipment: [], loyalty: 90, skills: [] }
            ],
            enemy_units: [
                { id: 'e1', name: 'Rebel', class_type: 'Infantry', stats: { move: 3, attack: 5 }, position: [6, 6], owner: 'enemy', level: 1, exp: 0, equipment: [] }
            ]
        });

        // Start MapScene immediately for testing
        gameRef.current.scene.start('MapScene');

        return () => {
            gameRef.current?.destroy(true);
            gameRef.current = null;
        };
    }, []);

    return <div id="phaser-container" />;
};
