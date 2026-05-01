import { expect, test } from '@playwright/test';
import { startGrid, winDemoChapter } from './support/battleDriver';

test.setTimeout(90_000);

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
