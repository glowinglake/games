import assert from 'node:assert/strict';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, test, vi } from 'vitest';
import { GameUI } from '../src/components/GameUI';
import { useGameStore } from '../src/store/useGameStore';

const resetToMenu = () => {
  window.localStorage.clear();
  useGameStore.getState().startNewGame();
  useGameStore.setState({
    mode: 'menu',
    message: 'Choose a save or start a new game.',
    saveSlots: [],
    selectedUnitId: null,
    selectedUnitSnapshot: null,
    reachableTiles: [],
    attackableTiles: [],
    attackPreviewTiles: [],
    hoveredTile: null,
    contextMenu: { visible: false, tile: null, canAttack: false },
    movementAnimation: null,
    attackAnimation: null,
    battleOutcome: null,
  });
};

const resetToGrid = () => {
  window.localStorage.clear();
  useGameStore.getState().startNewGame();
  useGameStore.getState().enterGrid();
};

beforeEach(() => {
  resetToMenu();
});

test('main menu starts a new game and enters the tactical grid', async () => {
  const user = userEvent.setup();
  render(<GameUI />);

  assert.equal(screen.getByRole('heading', { name: 'War Chess' }).textContent, 'War Chess');

  await user.click(screen.getByRole('button', { name: 'New Game' }));
  assert.equal(screen.getByRole('heading', { name: 'Prologue' }).textContent, 'Prologue');

  await user.click(screen.getByRole('button', { name: 'Enter Grid' }));
  assert.equal(screen.getAllByRole('button', { name: /^Tile / }).length, 64);
  const battlefieldLayer = document.querySelector<HTMLElement>('.battlefield-art-layer');
  assert.equal(battlefieldLayer?.style.backgroundImage, 'url("/assets/chapters/prologue/prologue-river-field.png")');
  assert.equal(battlefieldLayer?.style.width, '400px');
  assert.equal(battlefieldLayer?.style.height, '400px');
  const xiahouHpBar = screen.getByLabelText('Xiahou HP 24 of 24');
  assert.ok(xiahouHpBar);
  assert.equal(xiahouHpBar.querySelector('.unit-hp-bar-current')?.getAttribute('style'), 'width: 100%;');
  assert.equal(screen.queryByLabelText('Xiahou MP 8 of 8'), null);
});

test('chapter status renders the battlefield preview with generated unit sprites', async () => {
  const user = userEvent.setup();
  render(<GameUI />);

  await user.click(screen.getByRole('button', { name: 'New Game' }));

  const battlefieldLayer = document.querySelector<HTMLElement>('.battlefield-art-layer');
  assert.equal(battlefieldLayer?.style.backgroundImage, 'url("/assets/chapters/prologue/prologue-river-field.png")');
  assert.equal(battlefieldLayer?.style.width, '400px');
  assert.equal(battlefieldLayer?.style.height, '400px');
  assert.equal(document.querySelectorAll('.unit-piece').length, 3);
  assert.equal(
    screen.getByTestId('unit-hero1').style.getPropertyValue('--unit-sprite-image'),
    'url("/assets/units/generated-sanguo/cao-cao/down.png")',
  );
  assert.equal(
    screen.getByTestId('unit-hero2').style.getPropertyValue('--unit-sprite-image'),
    'url("/assets/units/generated-sanguo/xiahou-dun/down.png")',
  );
  assert.equal(
    screen.getByTestId('unit-enemy1').style.getPropertyValue('--unit-sprite-image'),
    'url("/assets/units/generated-sanguo/zhang-liao/left.png")',
  );
});

test('selecting a unit highlights reachable tiles', async () => {
  resetToGrid();
  const user = userEvent.setup();
  render(<GameUI />);

  await user.click(screen.getByRole('button', { name: 'Tile 3, 2' }));

  assert.match(screen.getByRole('button', { name: 'Tile 5, 3' }).className, /tile-reachable/);
});

test('selecting an enemy during player turn highlights its reachable tiles', async () => {
  resetToGrid();
  const user = userEvent.setup();
  render(<GameUI />);

  await user.click(screen.getByRole('button', { name: 'Tile 6, 6' }));

  assert.equal(screen.getByRole('heading', { name: 'Selected Unit' }).textContent, 'Selected Unit');
  assert.match(screen.getByRole('button', { name: 'Tile 6, 3' }).className, /tile-reachable/);
  assert.match(screen.getByRole('button', { name: 'Tile 6, 5' }).className, /tile-attack-preview/);

  fireEvent.contextMenu(screen.getByRole('button', { name: 'Tile 6, 6' }));
  assert.equal(screen.queryByRole('heading', { name: 'Selected Unit' }), null);
});

test('moving opens the action menu and cancel restores the unit immediately', async () => {
  resetToGrid();
  const user = userEvent.setup();
  render(<GameUI />);

  await user.click(screen.getByRole('button', { name: 'Tile 3, 2' }));
  await user.click(screen.getByRole('button', { name: 'Tile 5, 3' }));

  assert.ok(screen.getByRole('button', { name: 'Stay' }));
  assert.ok(screen.getByRole('button', { name: 'Cancel' }));

  await user.click(screen.getByRole('button', { name: 'Cancel' }));
  const xiahou = screen.getByTestId('unit-hero2');
  assert.equal(xiahou.style.left, '155px');
  assert.equal(xiahou.style.top, '105px');
  assert.equal(screen.queryByRole('button', { name: 'Stay' }), null);
});

test('right-click cancel restores a pending move', async () => {
  resetToGrid();
  const user = userEvent.setup();
  render(<GameUI />);

  await user.click(screen.getByRole('button', { name: 'Tile 3, 2' }));
  await user.click(screen.getByRole('button', { name: 'Tile 5, 3' }));
  fireEvent.contextMenu(screen.getByRole('button', { name: 'Tile 5, 3' }));

  await waitFor(() => {
    const xiahou = screen.getByTestId('unit-hero2');
    assert.equal(xiahou.style.left, '155px');
    assert.equal(xiahou.style.top, '105px');
  });
});

test('attacker sprite faces the target during an action animation', async () => {
  resetToGrid();
  useGameStore.setState({
    attackAnimation: {
      id: 99,
      attackerId: 'hero1',
      defenderId: 'enemy1',
      from: [2, 2],
      to: [3, 2],
    },
  });
  render(<GameUI />);

  await waitFor(() => {
    assert.equal(
      screen.getByTestId('unit-hero1').style.getPropertyValue('--unit-sprite-image'),
      'url("/assets/units/generated-sanguo/cao-cao/right.png")',
    );
  });
});

test('victory dialog blocks grid actions until confirmation advances the chapter', async () => {
  resetToGrid();
  useGameStore.setState({
    enemyUnits: [],
    battleOutcome: {
      result: 'victory',
      chapterId: 'demo-1',
      title: 'Victory',
      message: 'Victory in Prologue!',
      nextChapterId: 'demo-2',
      nextChapterTitle: 'Chapter 2',
    },
    message: 'Victory in Prologue!',
  });
  const user = userEvent.setup();
  render(<GameUI />);

  assert.ok(screen.getByRole('dialog', { name: 'Victory' }));
  await user.click(screen.getByRole('button', { name: 'Tile 2, 2' }));
  assert.equal(useGameStore.getState().selectedUnitId, null);

  await user.click(screen.getByRole('button', { name: 'Continue to Chapter 2' }));
  assert.equal(screen.getByRole('heading', { name: 'Chapter 2' }).textContent, 'Chapter 2');
});

test('victory dialog waits for final attack presentation before showing', async () => {
  vi.useFakeTimers();
  try {
    resetToGrid();
    useGameStore.setState({
      enemyUnits: [],
      attackAnimation: {
        id: 42,
        attackerId: 'hero1',
        defenderId: 'enemy1',
        from: [2, 2],
        to: [4, 2],
        delayMs: 120,
      },
      battleOutcome: {
        result: 'victory',
        chapterId: 'demo-1',
        title: 'Victory',
        message: 'Victory in Prologue!',
        nextChapterId: 'demo-2',
        nextChapterTitle: 'Chapter 2',
      },
      message: 'Victory in Prologue!',
    });
    render(<GameUI />);

    assert.equal(screen.queryByRole('dialog', { name: 'Victory' }), null);

    await act(async () => {
      vi.advanceTimersByTime(939);
    });
    assert.equal(screen.queryByRole('dialog', { name: 'Victory' }), null);

    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    assert.ok(screen.getByRole('dialog', { name: 'Victory' }));
  } finally {
    vi.useRealTimers();
  }
});

test('defeat dialog waits for confirmation before returning to chapter status', async () => {
  resetToGrid();
  useGameStore.setState({
    playerUnits: [],
    battleOutcome: {
      result: 'defeat',
      chapterId: 'demo-1',
      title: 'Defeat',
      message: 'Defeat in Prologue. All player units were defeated.',
      nextChapterId: 'demo-1',
      nextChapterTitle: 'Prologue',
    },
    message: 'Defeat in Prologue. All player units were defeated.',
  });
  const user = userEvent.setup();
  render(<GameUI />);

  assert.ok(screen.getByRole('dialog', { name: 'Defeat' }));
  await user.click(screen.getByRole('button', { name: 'Return to Prologue' }));

  assert.equal(screen.getByRole('heading', { name: 'Prologue' }).textContent, 'Prologue');
  assert.equal(useGameStore.getState().mode, 'play');
});
