import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    environment: 'node',
    include: ['tests/*.test.ts'],
    coverage: {
      provider: 'v8',
      reporter: ['text', 'html'],
      include: [
        'src/logic/**/*.ts',
        'src/store/**/*.ts',
        'src/components/gameBoardPresentation.ts',
      ],
      exclude: [
        'src/main.tsx',
        'src/App.tsx',
        'src/components/GameUI.tsx',
        'src/components/PhaserGame.tsx',
        'src/scenes/**/*.ts',
      ],
      thresholds: {
        branches: 80,
        functions: 80,
        lines: 80,
        statements: 80,
      },
    },
  },
});
