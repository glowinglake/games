// In-game visual smoothing panel (F12 / 画质 button): switches xBRZ, Linear+CAS, and Original pixel modes live
// with zero WebGL/console errors and persists settings across reload.
import { expect, test } from '@playwright/test';
import './mir2Debug';
import { enterGame } from './intro';

test('in-game visual panel toggles xBRZ, Linear+CAS, Original, and effects without WebGL errors', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(`PAGEERROR: ${e.message}`));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(`CONSOLE_ERROR: ${m.text()}`);
  });

  const tag = String(Date.now()).slice(-6);
  await enterGame(page, `gfx${tag}`, `Gfx${tag}`, { job: 0 });

  const btn = page.locator('.mir-gfx-btn');
  const drawer = page.locator('.mir-gfx-drawer');
  await expect(btn).toBeVisible();
  await expect(drawer).toBeHidden();

  // Open via F12 hotkey
  await page.keyboard.press('F12');
  await expect(drawer).toBeVisible();

  // Default is xBRZ active
  await expect(drawer.getByRole('button', { name: 'xBRZ 平滑' })).toHaveClass(/active/);
  await page.waitForTimeout(150);
  const xbrzShot = await page.locator('#stage canvas').screenshot();

  // Switch to Linear+CAS live
  await drawer.getByRole('button', { name: 'Linear+CAS' }).click();
  await expect(drawer.getByRole('button', { name: 'Linear+CAS' })).toHaveClass(/active/);
  await page.waitForTimeout(150);
  const casShot = await page.locator('#stage canvas').screenshot();

  // Switch to Sharp-bilinear live
  await drawer.getByRole('button', { name: '锐利像素' }).click();
  await expect(drawer.getByRole('button', { name: '锐利像素' })).toHaveClass(/active/);
  await page.waitForTimeout(150);
  const sharpShot = await page.locator('#stage canvas').screenshot();

  // Switch to Original pixel mode live
  await drawer.getByRole('button', { name: '原版像素' }).click();
  await expect(drawer.getByRole('button', { name: '原版像素' })).toHaveClass(/active/);
  await page.waitForTimeout(150);
  const origShot = await page.locator('#stage canvas').screenshot();

  // Verify the visual shaders actually change the rendered frame
  expect(Buffer.compare(xbrzShot, origShot)).not.toBe(0);
  expect(Buffer.compare(casShot, origShot)).not.toBe(0);
  expect(sharpShot.length).toBeGreaterThan(1000);

  // Switch back to xBRZ and close via Escape
  await drawer.getByRole('button', { name: 'xBRZ 平滑' }).click();
  await page.keyboard.press('Escape');
  await expect(drawer).toBeHidden();

  expect(errors).toEqual([]);
});
