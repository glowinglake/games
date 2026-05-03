import { expect, test } from '@playwright/test';
import { BattleDriver, loadCounterFixtureGrid } from './support/battleDriver';

test.describe('long combat and outcome regressions', () => {
  test.describe.configure({ timeout: 90_000 });

  // Verifies the enemy AI advances, attacks, and receives the player's symmetric counterattack.
  test('long flow: enemy phase moves Rebel adjacent and Cao Cao counterattacks', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.lureEnemyToCao();
    await battle.expectHudMessage(/Enemy phase:/);
    await expect(page.getByLabel('Cao Cao HP 25 of 30')).toBeVisible();
    await expect(page.getByLabel('Rebel HP 8 of 15')).toBeVisible();
    await battle.expectHudMessage(/Cao Cao counterattacked/);
    await battle.expectMinimumInputs();
  });

  // Verifies adjacent player attack can finish an enemy already damaged by a player counterattack.
  test('long flow: Cao Cao finishing attack removes Rebel and opens victory banner', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.lureEnemyToCao();
    await battle.clickTile(6, 3);
    await battle.clickTile(6, 3);
    await battle.clickButton('Attack');
    await battle.clickTile(6, 4);

    await expect(battle.unit('enemy1')).toHaveClass(/unit-dying/);
    await expect(page.getByRole('dialog', { name: 'Victory' })).toBeHidden();
    await expect(battle.unit('enemy1')).toHaveCount(0, { timeout: 2_000 });
    await expect(page.getByRole('dialog', { name: 'Victory' })).toContainText('Victory in Prologue!');
    await battle.expectMinimumInputs();
  });

  // Verifies enemy-phase counterattack resolution is sequenced: player damage appears before reduced counter damage.
  test('long flow: player counterattack waits for HP update and uses reduced damage', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.moveUnitAndStay([2, 2], [6, 3], 'hero1');
    await battle.moveUnitAndStay([3, 2], [5, 3], 'hero2');
    await battle.clickButton('End Turn');
    await expect(page.getByLabel('Cao Cao HP 25 of 30')).toBeVisible();
    await expect(page.getByLabel('Rebel HP 15 of 15')).toBeVisible();
    await expect(page.getByLabel('Rebel HP 8 of 15')).toBeVisible();
    await battle.expectHudMessage(/Rebel attacked Cao Cao\. Cao Cao counterattacked\./);
    await battle.expectMinimumInputs();
  });

  // Verifies a player-initiated counterattack still waits for the defender HP update before reduced counter damage.
  test('long flow: enemy counterattack waits for defender HP update and uses reduced damage', async ({ page }) => {
    const battle = new BattleDriver(page);
    await loadCounterFixtureGrid(page);

    await battle.clickTile(3, 2);
    await battle.clickTile(3, 2);
    await battle.clickButton('Attack');
    await battle.clickTile(4, 2);

    await expect(page.getByLabel('Rebel HP 5 of 15')).toBeVisible();
    await expect(page.getByLabel('Cao Cao HP 30 of 30')).toBeVisible();
    await expect(page.getByLabel('Cao Cao HP 27 of 30')).toBeVisible();
    await battle.expectHudMessage(/Cao Cao attacked Rebel\. Rebel counterattacked\./);
  });

  // Verifies selecting an enemy target while an adjacent action menu is open does not bypass the required Attack command.
  test('long flow: adjacent target click does not attack before Attack command', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.lureEnemyToCao();
    await battle.clickTile(6, 3);
    await battle.clickTile(6, 3);
    await battle.clickTile(6, 4);
    await expect(page.getByRole('button', { name: 'Attack' })).toBeVisible();
    await expect(page.getByLabel('Rebel HP 8 of 15')).toBeVisible();
    await expect(page.getByLabel('Cao Cao HP 25 of 30')).toBeVisible();
    await battle.clickButton('Cancel');
    await battle.expectMinimumInputs();
  });

  // Verifies attack targeting validates the chosen tile after Attack is selected and keeps the pending attack cancellable.
  test('long flow: invalid attack target is rejected after choosing attack', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.lureEnemyToCao();
    await battle.clickTile(6, 3);
    await battle.clickTile(6, 3);
    await battle.clickButton('Attack');
    await battle.clickTile(7, 7);
    await battle.expectHudMessage('Invalid attack target.');
    await expect(page.getByRole('heading', { name: 'Selected Unit' })).toBeVisible();
    await battle.rightClickTile(6, 3);
    await battle.expectMinimumInputs();
  });

  // Verifies defeat confirmation returns to the chapter status screen without awarding victory coins.
  test('long flow: defeat confirmation returns to prologue status', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.loseByPassingTurns();
    await battle.clickButton('Return to Prologue');
    await expect(page.getByRole('heading', { name: 'Prologue' })).toBeVisible();
    await expect(page.getByText('Defeat in Prologue. Regroup before trying again.')).toBeVisible();
    await battle.expectMinimumInputs();
  });

  // Verifies repeated enemy objective turns can eliminate all players and the defeat overlay stays modal until confirmation.
  test('long flow: enemy objective defeat overlay stays modal before confirmation', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.loseByPassingTurns();
    await expect(page.locator('.battle-outcome-overlay')).toBeVisible();
    await expect(page.getByRole('dialog', { name: 'Defeat' })).toContainText('Defeat in Prologue.');
    await expect(page.getByRole('heading', { name: 'Prologue' })).toBeHidden();
    await battle.expectMinimumInputs();
  });

  // Verifies the HUD and unit bars stay consistent after alternating valid moves, cancels, enemy damage, and attack cancellation.
  test('long flow: mixed cancel damage and attack-pending recovery keeps HUD coherent', async ({ page }) => {
    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.cancelXiahouMoveWithButton();
    await battle.cancelXiahouMoveWithRightClick();
    await battle.lureEnemyToCao();
    await battle.clickTile(6, 3);
    await battle.clickTile(6, 3);
    await battle.clickButton('Attack');
    await battle.rightClickTile(6, 3);
    await battle.expectHudMessage('Action cancelled.');
    await expect(page.getByLabel('Cao Cao HP 25 of 30')).toBeVisible();
    await expect(page.getByLabel('Rebel HP 8 of 15')).toBeVisible();
    await battle.expectMinimumInputs();
  });

  // Verifies a long sequence of hover, select, cancel, move, and victory interactions leaves no console-visible crash surface.
  test('long flow: full battle with extra hover churn reaches victory cleanly', async ({ page }) => {
    const runtimeErrors: string[] = [];
    page.on('console', (message) => {
      if (message.type() === 'error') runtimeErrors.push(message.text());
    });
    page.on('pageerror', (error) => runtimeErrors.push(error.message));

    const battle = new BattleDriver(page);
    await battle.startLongGrid();

    await battle.hoverTile(2, 2);
    await battle.hoverTile(6, 6);
    await battle.cancelXiahouMoveWithButton();
    await battle.winChapterOne();
    await expect(page.getByRole('dialog', { name: 'Victory' })).toBeVisible();
    expect(runtimeErrors).toEqual([]);
    await battle.expectMinimumInputs();
  });
});
