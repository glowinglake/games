import { expect, test } from '@playwright/test';
import { BattleDriver } from './support/battleDriver';

test.describe('long movement and action regressions', () => {
  test.describe.configure({ timeout: 90_000 });

  // Verifies repeated right-click movement cancellation restores pending movement without losing selection safety or Phaser canvas health.
  test('long flow: repeated right-click cancels preserve unit locations', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.cancelXiahouMoveWithRightClick();
    await battle.clickTile(2, 2);
    await battle.clickTile(6, 3);
    await battle.expectUnitPosition('hero1', 6, 3);
    await battle.rightClickTile(6, 3);
    await battle.expectUnitPosition('hero1', 2, 2);
    await battle.expectHudMessage('Action cancelled.');
    await expect(page.locator('#phaser-container canvas')).toHaveCount(1);
    await battle.expectMinimumInputs();
  });

  // Verifies the explicit Cancel action restores the pre-move snapshot and closes the action menu after a long browser input sequence.
  test('long flow: cancel button restores Xiahou after pending movement', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.cancelXiahouMoveWithButton();
    await expect(page.getByRole('button', { name: 'Stay' })).toBeHidden();
    await battle.expectHudMessage('Action cancelled.');
    await battle.clickTile(3, 2);
    await battle.expectTileClass(5, 3, 'tile-reachable');
    await battle.rightClickTile(3, 2);
    await battle.expectMinimumInputs();
  });

  // Verifies invalid far movement keeps the selected unit in place and reports a rejected movement instead of silently mutating state.
  test('long flow: invalid far destination is rejected with selection intact', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(3, 2);
    await battle.clickTile(7, 7);
    await battle.expectUnitPosition('hero2', 3, 2);
    await battle.expectHudMessage('Invalid move or cancelled selection.');
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeVisible();
    await expect(page.getByText('Xiahou')).toBeVisible();
    await battle.rightClickTile(3, 2);
    await battle.expectMinimumInputs();
  });

  // Verifies enemy units can be inspected during player phase and right-click clears the inspection selection.
  test('long flow: enemy selection inspects reachable tiles and right-click clears it', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(6, 6);
    await battle.expectHudMessage('Inspecting enemy Rebel.');
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeVisible();
    await expect(page.locator('.unit-panel').filter({ hasText: 'Selected Unit' })).toContainText('Rebel');
    await battle.expectTileClass(6, 3, 'tile-reachable');
    await battle.rightClickTile(6, 6);
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeHidden();

    await battle.clickTile(2, 2);
    await battle.expectHudMessage('Selected unit Cao Cao.');
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeVisible();
    await expect(page.locator('.unit-panel').filter({ hasText: 'Selected Unit' })).toContainText('Cao Cao');
    await battle.rightClickTile(2, 2);
    await battle.expectMinimumInputs();
  });

  // Verifies allied units do not block BFS path search while occupied allied destination tiles remain unavailable.
  test('long flow: allied occupancy allows pathing through but not landing on allies', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(2, 2);
    await battle.expectTileClass(4, 2, 'tile-reachable');
    await battle.expectTileNotClass(3, 2, 'tile-reachable');
    await battle.clickTile(4, 2);
    await battle.expectUnitPosition('hero1', 4, 2);
    await battle.rightClickTile(4, 2);
    await battle.expectUnitPosition('hero1', 2, 2);
    await battle.expectMinimumInputs();
  });

  // Verifies double-selecting a unit opens the action menu in-place and keeps Attack disabled when no adjacent enemy exists.
  test('long flow: in-place action menu has disabled attack without adjacent target', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.openMenuAt(2, 2);
    await expect(page.getByRole('button', { name: 'Attack' })).toBeDisabled();
    await expect(page.getByRole('button', { name: 'Stay' })).toBeEnabled();
    await battle.clickButton('Cancel');
    await battle.expectUnitPosition('hero1', 2, 2);
    await battle.expectMinimumInputs();
  });

  // Verifies the unimplemented Cast option is visibly disabled and cannot disrupt the current pending action menu.
  test('long flow: disabled cast command is inert in the action menu', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.openMenuAt(3, 2);
    await expect(page.getByRole('button', { name: 'Cast' })).toBeDisabled();
    await expect(page.getByRole('button', { name: 'Stay' })).toBeVisible();
    await battle.clickButton('Cancel');
    await battle.expectHudMessage('Action cancelled.');
    await battle.expectMinimumInputs();
  });

  // Verifies End Turn is blocked while a unit is pending post-move action, then succeeds only after cancelling that action.
  test('long flow: pending movement blocks end turn until resolved', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(3, 2);
    await battle.clickTile(5, 3);
    await battle.clickButton('End Turn');
    await battle.expectHudMessage('Finish or cancel the current action before ending the turn.');
    await expect(page.getByRole('button', { name: 'Stay' })).toBeVisible();
    await battle.clickButton('Cancel');
    await battle.clickButton('End Turn');
    await battle.expectHudPanel('Turn 2/10');
    await battle.expectMinimumInputs();
  });

  // Verifies End Turn is also blocked for a merely selected unit, preventing accidental phase advancement.
  test('long flow: selected but unmoved unit blocks end turn', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(3, 2);
    await battle.clickButton('End Turn');
    await battle.expectHudMessage('Finish or cancel the current action before ending the turn.');
    await battle.expectUnitPosition('hero2', 3, 2);
    await battle.rightClickTile(3, 2);
    await battle.clickButton('End Turn');
    await battle.expectHudPanel('Turn 2/10');
    await battle.expectMinimumInputs();
  });

  // Verifies right-clicking a selected unit before movement clears selection without moving or opening action choices.
  test('long flow: right-click clears selection before movement', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(2, 2);
    await battle.expectTileClass(4, 2, 'tile-reachable');
    await battle.rightClickTile(2, 2);
    await battle.expectHudMessage('Action cancelled.');
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeHidden();
    await expect(page.getByRole('button', { name: 'Stay' })).toBeHidden();
    await battle.expectMinimumInputs();
  });

  // Verifies Stay marks a unit done, tints the unit, and prevents reselecting the same unit until the next player turn.
  test('long flow: stay marks unit done and prevents same-turn reselection', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(3, 2);
    await battle.clickTile(5, 3);
    await battle.clickButton('Stay');
    await expect(battle.unit('hero2')).toHaveClass(/unit-done/);
    await battle.clickTile(5, 3);
    await battle.expectHudMessage('No valid unit selected.');
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeHidden();
    await battle.expectMinimumInputs();
  });

  // Verifies completing all player actions surfaces the done banner and the next End Turn resolves the enemy phase.
  test('long flow: all player units done banner precedes enemy phase resolution', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.openMenuAt(2, 2);
    await battle.clickButton('Stay');
    await battle.openMenuAt(3, 2);
    await battle.clickButton('Stay');
    await expect(page.getByText('All player units are done.')).toBeVisible();
    await battle.clickButton('End Turn');
    await battle.expectHudPanel('Turn 2/10');
    await battle.expectHudPanel('Player Turn');
    await battle.expectMinimumInputs();
  });

  // Verifies hover state shows current and max HP/MP for hovered units without disturbing a selected player unit.
  test('long flow: hover panel reports enemy current and max HP MP', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.clickTile(2, 2);
    await battle.hoverTile(6, 6);
    await expect(page.getByText('Hovered Unit')).toBeVisible();
    await expect(page.getByText('Rebel')).toBeVisible();
    await expect(page.getByText('15/15')).toBeVisible();
    await expect(page.getByText('0/0')).toBeVisible();
    await battle.rightClickTile(2, 2);
    await battle.expectMinimumInputs();
  });

  // Verifies repeated empty-cell right-clicks are harmless and do not create phantom units, menus, or movement.
  test('long flow: empty-cell right-clicks leave board state unchanged', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.rightClickTile(4, 4);
    await battle.rightClickTile(7, 7);
    await battle.rightClickTile(5, 5);
    await battle.expectUnitPosition('hero1', 2, 2);
    await battle.expectUnitPosition('hero2', 3, 2);
    await battle.expectUnitPosition('enemy1', 6, 6);
    await expect(page.getByRole('button', { name: 'Stay' })).toBeHidden();
    await battle.expectMinimumInputs();
  });
});
