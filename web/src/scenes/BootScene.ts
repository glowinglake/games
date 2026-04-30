import { Scene } from 'phaser';

export class BootScene extends Scene {
    constructor() {
        super('BootScene');
    }

    preload() {
        // Load assets here
    }

    create() {
        console.log('Phaser BootScene created');
        this.add.text(10, 10, 'Phaser Initialized', { color: '#00ff00', fontSize: '32px' });
    }
}
