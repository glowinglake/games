import { expect, test } from '@playwright/test';
import { clickTile, startGrid, winDemoChapter } from './support/battleDriver';

test('boots, initializes Phaser canvas, and completes victory without console errors', async ({ page }) => {
  const runtimeErrors: string[] = [];
  page.on('console', (message) => {
    if (message.type() === 'error') runtimeErrors.push(message.text());
  });
  page.on('pageerror', (error) => runtimeErrors.push(error.message));

  await startGrid(page);
  await expect(page.locator('#phaser-container canvas')).toHaveCount(1);
  await expect(page.locator('#phaser-container canvas')).toBeAttached();

  await winDemoChapter(page);
  await page.getByRole('button', { name: 'Continue to Chapter 2' }).click();

  await expect(page.getByRole('heading', { name: 'Chapter 2' })).toBeVisible();
  expect(runtimeErrors).toEqual([]);
});

test('movement reaches the destination and right-click cancel snaps back', async ({ page }) => {
  await startGrid(page);

  await clickTile(page, 3, 2);
  await clickTile(page, 5, 3);
  await expect(page.getByTestId('unit-hero2')).toHaveCSS('left', '255px');
  await expect(page.getByTestId('unit-hero2')).toHaveCSS('top', '155px');

  await page.getByRole('button', { name: 'Tile 5, 3' }).click({ button: 'right' });
  await expect(page.getByTestId('unit-hero2')).toHaveCSS('left', '155px');
  await expect(page.getByTestId('unit-hero2')).toHaveCSS('top', '105px');
  await expect(page.getByRole('button', { name: 'Stay' })).toBeHidden();
});

test('victory banner appears before chapter progression', async ({ page }) => {
  await startGrid(page);
  await winDemoChapter(page);

  const dialog = page.getByRole('dialog', { name: 'Victory' });
  await expect(dialog.getByRole('heading', { name: 'Victory' })).toBeVisible();
  await expect(dialog.getByText('Victory in Prologue!')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Chapter 2' })).toBeHidden();

  await page.getByRole('button', { name: 'Continue to Chapter 2' }).click();
  await expect(page.getByRole('heading', { name: 'Chapter 2' })).toBeVisible();
});
