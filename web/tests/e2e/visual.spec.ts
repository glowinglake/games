import { expect, test } from '@playwright/test';
import { clickTile, winDemoChapter } from './support/battleDriver';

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
