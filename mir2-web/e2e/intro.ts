// Shared e2e helpers for the intro screens (login, select, create). The specs go through these helpers only, so a
// change of the intro screens touches this file and not every spec.
import { expect, type Page } from '@playwright/test';
import './mir2Debug';

/** Page point at the centre of a named intro/HUD control (game pixels -> page pixels). */
export async function uiPoint(page: Page, name: string): Promise<{ x: number; y: number }> {
  await page.waitForFunction((n) => window.__mir2!.uiRect(n) !== null, name);
  const r = (await page.evaluate((n) => window.__mir2!.uiRect(n), name))!;
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + (r.x + r.w / 2) * k, y: box.y + (r.y + r.h / 2) * k };
}

export async function clickUi(page: Page, name: string): Promise<void> {
  const p = await uiPoint(page, name);
  await page.mouse.click(p.x, p.y);
}

/** Waits for the message box, checks it contains `text`, presses a button (the first one, Ok, by default). */
export async function expectMsg(page: Page, text: string | RegExp, press: 'msg-ok' | 'msg-yes' | 'msg-no' = 'msg-ok'): Promise<void> {
  await page.waitForFunction(() => window.__mir2!.msgBox() !== null);
  const shown = (await page.evaluate(() => window.__mir2!.msgBox()))!;
  if (typeof text === 'string') expect(shown).toContain(text);
  else expect(shown).toMatch(text);
  await clickUi(page, press);
  await page.waitForFunction(() => window.__mir2!.msgBox() === null);
}

/** Login screen -> new-account panel -> "created" box -> back on the login panel. */
export async function createAccount(page: Page, account: string, password = 'pw1234'): Promise<void> {
  await clickUi(page, 'login-new');
  await page.fill('#newacc-account', account);
  await page.fill('#newacc-password', password);
  await page.fill('#newacc-confirm', password);
  await clickUi(page, 'newacc-ok');
  await expectMsg(page, 'created');
}

/** Login screen -> select scene. */
export async function login(page: Page, account: string, password = 'pw1234'): Promise<void> {
  await page.fill('#login-account', account);
  await page.fill('#login-password', password);
  await clickUi(page, 'login-ok');
  await page.waitForFunction(() => window.__mir2?.scene() === 'select');
}

/** Select scene: makes a character with the canvas dialog and waits until it is in the list. */
export async function createChar(page: Page, name: string, opts: { job?: 0 | 1 | 2; sex?: 0 | 1 } = {}): Promise<void> {
  await clickUi(page, 'chr-new');
  if (opts.job !== undefined) await clickUi(page, `chr-job-${opts.job}`);
  if (opts.sex !== undefined) await clickUi(page, `chr-sex-${opts.sex}`);
  await page.fill('#chr-name', name);
  await clickUi(page, 'chr-create-ok');
  await expect.poll(() => page.evaluate(() => window.__mir2!.introChars().map((c) => c.name))).toContain(name);
}

/** Select scene: picks `slot` when given, presses Start and waits for the play scene. */
export async function startChar(page: Page, slot?: 0 | 1): Promise<void> {
  if (slot !== undefined) await clickUi(page, `chr-select-${slot}`);
  await clickUi(page, 'chr-start');
  await page.waitForFunction(() => window.__mir2?.scene() === 'play');
}

/** goto('/') + createAccount + login + createChar + startChar. */
export async function enterGame(page: Page, account: string, charName: string, opts: { job?: 0 | 1 | 2; sex?: 0 | 1 } = {}): Promise<void> {
  await page.goto('/');
  await page.waitForFunction(() => window.__mir2?.scene() === 'login');
  await createAccount(page, account);
  await login(page, account);
  await createChar(page, charName, opts);
  await startChar(page);
}
