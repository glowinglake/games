// 传送石 (not Delphi: used without limit, they stay in the bag) and 传送戒指 @move x y (ObjBase.pas:15190-15232).
import { expect, test, type Page } from '@playwright/test';
import { enterAsTester, hookPlayer } from './gates';

const U_RINGL = 7;

async function uiPoint(page: Page, name: string): Promise<{ x: number; y: number }> {
  await page.waitForFunction((n) => window.__mir2!.uiRect(n) !== null, name);
  const r = (await page.evaluate((n) => window.__mir2!.uiRect(n), name))!;
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + (r.x + r.w / 2) * k, y: box.y + (r.y + r.h / 2) * k };
}

async function dblclickBagItem(page: Page, name: string): Promise<void> {
  await page.waitForFunction((n) => window.__mir2!.bag().some((b) => b.name === n) && window.__mir2!.moving() === null, name);
  const slot = await page.evaluate((n) => window.__mir2!.bag().find((b) => b.name === n)!.slot, name);
  // Slots 0-5 are the belt (StdMode <= 3 go there first).
  const p = await uiPoint(page, slot < 6 ? `belt-${slot}` : `bag-slot-${slot}`);
  await page.mouse.dblclick(p.x, p.y);
}

async function say(page: Page, text: string): Promise<void> {
  await page.keyboard.press('Enter');
  await page.locator('#chat-input').waitFor({ state: 'visible' });
  await page.keyboard.type(text);
  await page.keyboard.press('Enter');
}

const pos = (page: Page) => page.evaluate(() => [window.__mir2!.map(), window.__mir2!.self()!.x, window.__mir2!.self()!.y] as const);

test('传送石 move the player and stay in the bag', async ({ page, request }) => {
  test.setTimeout(60_000);
  const name = await enterAsTester(page, request, 'Sto');
  await hookPlayer(request, { player: name, give: ['比奇传送石', '随机传送石'], move: { map: '3', x: 333, y: 333 } });
  await page.waitForFunction(() => window.__mir2!.map() === '3' && window.__mir2!.bag().some((b) => b.name === '随机传送石'));
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);

  await dblclickBagItem(page, '比奇传送石');
  await page.waitForFunction(() => window.__mir2!.map() === '0', undefined, { timeout: 10_000 });
  const [, bx, by] = await pos(page);
  expect(Math.abs(bx - 333) + Math.abs(by - 268)).toBeLessThan(10);

  for (let i = 0; i < 2; i++) {
    const before = await pos(page);
    await dblclickBagItem(page, '随机传送石');
    await page.waitForFunction(([x, y]) => window.__mir2!.self()!.x !== x || window.__mir2!.self()!.y !== y, [before[1], before[2]], { timeout: 10_000 });
    expect((await pos(page))[0]).toBe('0');
  }
  const names = await page.evaluate(() => window.__mir2!.bag().map((b) => b.name));
  expect(names.filter((n) => n.endsWith('传送石')).sort()).toEqual(['比奇传送石', '随机传送石']);
});

test('传送戒指: @move x y works only while the ring is worn, then every 10 s', async ({ page, request }) => {
  test.setTimeout(60_000);
  const name = await enterAsTester(page, request, 'Rng');
  await hookPlayer(request, { player: name, give: ['传送戒指'], move: { map: '0', x: 330, y: 268 } });
  await page.waitForFunction(() => window.__mir2!.map() === '0' && window.__mir2!.self()?.x === 330);
  await say(page, '@move 336 270');
  await page.waitForFunction(() => window.__mir2!.chat().some((l) => l.includes('您现在还无法使用此功能')));

  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await dblclickBagItem(page, '传送戒指');
  await page.waitForFunction((s) => window.__mir2!.useItems()[s] === '传送戒指', U_RINGL);
  await page.keyboard.press('F9');

  await say(page, '@move 336 270');
  await page.waitForFunction(() => window.__mir2!.self()?.x === 336 && window.__mir2!.self()?.y === 270, undefined, { timeout: 10_000 });
  await say(page, '@move 330 268');
  await page.waitForFunction(() => window.__mir2!.chat().some((l) => l.includes('秒之后才可以再使用此功能')));
  expect((await pos(page)).slice(1)).toEqual([336, 270]);
});
