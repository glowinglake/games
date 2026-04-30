# Cao Cao's Conquest - Web Version

This is the web port of the Python-based tactical RPG "Cao Cao's Conquest".
It uses **Vite**, **React**, **TypeScript**, and **Phaser 3**.

## Project Structure

```
web/
├── public/
│   └── data/           # Game data (JSONs copied from Python src/data)
├── src/
│   ├── assets/         # Images and sprites
│   ├── components/     # React UI components
│   ├── logic/          # Game logic (ported from Python engine)
│   ├── scenes/         # Phaser scenes
│   ├── types/          # TypeScript interfaces (ported from Python models)
│   ├── App.tsx         # Main React component
│   └── game.ts         # Game entry point
└── package.json
```

## Getting Started

1.  Install dependencies:
    ```bash
    npm install
    ```

2.  Run development server:
    ```bash
    npm run dev
    ```

3.  Build for production:
    ```bash
    npm run build
    ```

## Architecture

The game uses a hybrid architecture:
*   **Phaser**: Handles the game world rendering (map, units, animations).
*   **React**: Handles the UI overlay (menus, dialogue, HUD).
*   **TypeScript**: Provides type safety matching the Python codebase.
