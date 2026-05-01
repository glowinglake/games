import { expect, type Page, test } from '@playwright/test';

const clickTile = async (page: Page, x: number, y: number) => {
  await page.getByRole('button', { name: `Tile ${x}, ${y}` }).click();
};

const startGrid = async (page: Page) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'New Game' }).click();
  await page.getByRole('button', { name: 'Enter Grid' }).click();
  await expect(page.getByRole('button', { name: 'Tile 7, 7' })).toBeVisible();
};

const winDemoChapter = async (page: Page) => {
  await clickTile(page, 2, 2);
  await clickTile(page, 6, 3);
  await page.getByRole('button', { name: 'Stay' }).click();

  await clickTile(page, 3, 2);
  await clickTile(page, 5, 3);
  await page.getByRole('button', { name: 'Stay' }).click();

  await page.getByRole('button', { name: 'End Turn' }).click();

  await clickTile(page, 6, 3);
  await clickTile(page, 6, 3);
  await page.getByRole('button', { name: 'Attack' }).click();
  await clickTile(page, 6, 4);

  await clickTile(page, 5, 3);
  await clickTile(page, 5, 4);
  await page.getByRole('button', { name: 'Attack' }).click();
  await clickTile(page, 6, 4);

  await expect(page.getByRole('dialog', { name: 'Victory' })).toBeVisible();
};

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

test.describe('visual states', () => {
  test.beforeEach(async ({ page }) => {
    await page.goto('/');
    await page.addStyleTag({
      content: `
        *, *::before, *::after {
          animation-delay: 0s !important;
          animation-duration: 0s !important;
          caret-color: transparent !important;
          transition-delay: 0s !important;
          transition-duration: 0s !important;
        }
      `,
    });
  });

  test('menu and status screens match snapshots', async ({ page }) => {
    await expect(page).toHaveScreenshot('menu.png', {
      animations: 'disabled',
      maxDiffPixelRatio: 0.03,
    });

    await page.getByRole('button', { name: 'New Game' }).click();
    await expect(page).toHaveScreenshot('status.png', {
      animations: 'disabled',
      maxDiffPixelRatio: 0.03,
    });
  });

  test('grid and action menu match snapshots', async ({ page }) => {
    await page.getByRole('button', { name: 'New Game' }).click();
    await page.getByRole('button', { name: 'Enter Grid' }).click();
    await expect(page).toHaveScreenshot('grid.png', {
      animations: 'disabled',
      maxDiffPixelRatio: 0.03,
    });

    await clickTile(page, 3, 2);
    await clickTile(page, 5, 3);
    await expect(page).toHaveScreenshot('action-menu.png', {
      animations: 'disabled',
      maxDiffPixelRatio: 0.03,
    });
  });

  test('battle outcome banner matches snapshot', async ({ page }) => {
    await page.getByRole('button', { name: 'New Game' }).click();
    await page.getByRole('button', { name: 'Enter Grid' }).click();
    await winDemoChapter(page);

    await expect(page).toHaveScreenshot('victory-banner.png', {
      animations: 'disabled',
      maxDiffPixelRatio: 0.03,
    });
  });
});
