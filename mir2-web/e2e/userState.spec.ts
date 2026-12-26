// DUserState1 (Ctrl + right-click on a player shows its name, guild and worn items; ClMain.pas:2762-2775) and the
// hotkeys after a click on the bot panel (a focused panel button must not keep the keys from the game).
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame as enterIntro } from './intro';
import { E2E_API_PORT } from './ports';

const HOOKS = `http://localhost:${E2E_API_PORT}/test`;

async function enterGame(page: Page, account: string, charName: string): Promise<void> {
  await enterIntro(page, account, charName, { job: 0 });
  await page.waitForFunction(
    () => window.__mir2?.scene() === 'play' && window.__mir2.bag().length === 4 && window.__mir2.status() !== null,
  );
}

async function hookPlayer(request: APIRequestContext, data: object): Promise<void> {
  const r = await request.post(`${HOOKS}/player`, { data });
  expect(r.status()).toBe(200);
}

async function gamePoint(page: Page, gx: number, gy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + gx * k, y: box.y + gy * k };
}

async function uiPoint(page: Page, name: string): Promise<{ x: number; y: number }> {
  await page.waitForFunction((n) => window.__mir2!.uiRect(n) !== null, name);
  const r = (await page.evaluate((n) => window.__mir2!.uiRect(n), name))!;
  return gamePoint(page, r.x + r.w / 2, r.y + r.h / 2);
}

/** Wears the first weapon (StdMode 5 / 6) of the bag; returns its name. */
async function wearWeapon(page: Page): Promise<string> {
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()?.bag === true);
  const w = await page.evaluate(() => window.__mir2!.bag().find((b) => b.stdMode === 5 || b.stdMode === 6)!);
  const pt = await uiPoint(page, `bag-slot-${w.slot}`);
  await page.mouse.dblclick(pt.x, pt.y);
  await page.waitForFunction((n) => window.__mir2!.useItems().includes(n), w.name, { timeout: 10_000 });
  await page.keyboard.press('F9');
  await page.waitForFunction(() => !window.__mir2!.windows()?.bag);
  return w.name;
}

test('Ctrl + right-click on a player opens its equipment; hotkeys work after a bot panel click', async ({ browser, request }) => {
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();
  try {
    const tag = String(Date.now() % 10_000).padStart(4, '0');
    const nameA = `UA${tag}`;
    const nameB = `UB${tag}`;
    await enterGame(a, `usa${tag}`, nameA);
    await enterGame(b, `usb${tag}`, nameB);
    const weapon = await wearWeapon(b);

    // The bot panel toggle keeps the focus after a click; M must still reach the game (mode 0 -> 1).
    await a.locator('.mir-bot-btn').click();
    await a.keyboard.press('m');
    await a.waitForFunction(() => window.__mir2!.miniMap()?.mode === 1, undefined, { timeout: 10_000 });
    await a.locator('.mir-bot-btn').click();

    // B stands south of A; A Ctrl + right-clicks B.
    await hookPlayer(request, { player: nameA, move: { map: '0', x: 300, y: 600 } });
    await hookPlayer(request, { player: nameB, move: { map: '0', x: 300, y: 602 } });
    await a.waitForFunction((n) => {
      const s = window.__mir2!.self();
      return s?.x === 300 && s?.y === 600 && window.__mir2!.actors().some((x) => x.name === n && x.y === 602);
    }, nameB, { timeout: 10_000 });
    await a.waitForTimeout(1100); // ClMain.pas:2768: not within 1 s of the last move
    const id = await a.evaluate((n) => window.__mir2!.actors().find((x) => x.name === n)!.id, nameB);
    const r = (await a.evaluate((i) => window.__mir2!.screenRect(i), id))!;
    const pt = await gamePoint(a, r.x + r.w / 2, r.y + r.h / 2);
    await a.keyboard.down('Control');
    await a.mouse.click(pt.x, pt.y, { button: 'right' });
    await a.keyboard.up('Control');
    await a.waitForFunction((n) => window.__mir2!.userState()?.name === n, nameB, { timeout: 10_000 });
    const st = (await a.evaluate(() => window.__mir2!.userState()))!;
    expect(st.items[1]).toBe(weapon);
    expect(await a.evaluate(() => window.__mir2!.self()?.y)).toBe(600); // the click did not move A

    // Close button.
    const close = await uiPoint(a, 'user-state-close');
    await a.mouse.click(close.x, close.y);
    await a.waitForFunction(() => window.__mir2!.userState() === null);
  } finally {
    await ctxA.close();
    await ctxB.close();
  }
});
