import { expect, test } from '@playwright/test';
import { BattleDriver } from './support/battleDriver';

test.describe('long chapter progression regressions', () => {
  test.describe.configure({ timeout: 90_000 });

  // Verifies the victory banner appears before chapter status changes and keeps the user on the grid until explicit confirmation.
  test('long flow: victory banner blocks automatic chapter progression', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.winChapterOne();
    await expect(page.getByRole('dialog', { name: 'Victory' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Chapter 2' })).toBeHidden();
    await expect(page.locator('.battle-outcome-overlay')).toBeVisible();
    await battle.expectMinimumInputs();
  });

  // Verifies explicit victory confirmation awards progress and moves to the Chapter 2 status screen.
  test('long flow: victory confirmation advances to chapter two status', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.winChapterOne();
    await battle.continueToChapterTwoStatus();
    await expect(page.getByText('Coins')).toBeVisible();
    await expect(page.getByText('50')).toBeVisible();
    await battle.expectMinimumInputs();
  });

  // Verifies Chapter 2 grid bootstraps with its own units, HP bars, and selectable player unit after a full Chapter 1 win.
  test('long flow: chapter two grid starts with Gate Guard and selectable Cao Cao', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.winChapterOne();
    await battle.enterChapterTwoGrid();
    await battle.clickTile(1, 1);
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeVisible();
    await expect(page.getByLabel('Gate Guard HP 20 of 20')).toBeVisible();
    await battle.rightClickTile(1, 1);
    await battle.expectMinimumInputs();
  });

  // Verifies Chapter 2 movement cancellation restores Cao Cao from a pending move and leaves the action menu closed.
  test('long flow: chapter two right-click cancel restores Cao Cao movement', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.winChapterOne();
    await battle.enterChapterTwoGrid();
    await battle.clickTile(1, 1);
    await battle.clickTile(4, 1);
    await battle.expectUnitPosition('hero1', 4, 1);
    await battle.rightClickTile(4, 1);
    await battle.expectUnitPosition('hero1', 1, 1);
    await expect(page.getByRole('button', { name: 'Stay' })).toBeHidden();
    await battle.expectMinimumInputs();
  });

  // Verifies Chapter 2 can resolve an uneventful enemy phase and increments against the Chapter 2 turn limit.
  test('long flow: chapter two end turn advances to turn two of twelve', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.winChapterOne();
    await battle.enterChapterTwoGrid();
    await battle.openMenuAt(1, 1);
    await battle.clickButton('Stay');
    await battle.clickButton('End Turn');
    await battle.expectHudPanel('Turn 2/12');
    await battle.expectHudPanel('Player Turn');
    await battle.expectMinimumInputs();
  });
});
