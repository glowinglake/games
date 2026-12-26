// M3 done-when: open the bag and the state window, wear the starter sword and cloth through the UI, see the look
// change, drink a potion, die next to a test-hook monster (grey screen, the bag drops) and come back with Restart.
// The monster and the HP changes come from the TEST-ONLY hooks (POST /test/spawn, POST /test/player,
// MIR2_TEST_HOOKS=1 in playwright.config.ts). Screenshots go to /tmp/mir2-m3-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame as enterIntro, startChar } from './intro';
import { E2E_API_PORT } from './ports';

const SHOTS = '/tmp/mir2-m3-shots';
const HOOKS = `http://localhost:${E2E_API_PORT}/test`;

// Test monsters stay alive after a test; aggressive ones near the home point would attack the next test's player.
test.beforeEach(async ({ request }) => {
  const r = await request.post(`${HOOKS}/clear`);
  expect(r.status()).toBe(200);
});

function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  return errors;
}

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SHOTS, { recursive: true });
  writeFileSync(`${SHOTS}/${name}.png`, await page.locator('#stage canvas').screenshot());
}

async function enterGame(page: Page, account: string, charName: string): Promise<void> {
  await enterIntro(page, account, charName);
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.bag().length === 4);
}

async function hook(request: APIRequestContext, path: string, data: object): Promise<void> {
  const r = await request.post(`${HOOKS}/${path}`, { data });
  expect(r.status()).toBe(200);
}

/** The page point at the centre of a UI control (window.__mir2.uiRect, game pixels). */
async function uiPoint(page: Page, name: string): Promise<{ x: number; y: number }> {
  await page.waitForFunction((n) => window.__mir2!.uiRect(n) !== null, name);
  const r = (await page.evaluate((n) => window.__mir2!.uiRect(n), name))!;
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + (r.x + r.w / 2) * k, y: box.y + (r.y + r.h / 2) * k };
}

async function bagSlotOf(page: Page, name: string): Promise<number> {
  return page.evaluate((n) => window.__mir2!.bag().find((b) => b.name === n)!.slot, name);
}

const dressByte = (f: number): number => (f >>> 24) & 0xff;
const weaponByte = (f: number): number => (f >>> 8) & 0xff;

test('bag and state windows, wear the starter sword and cloth, drink a potion, die and Restart', async ({ page, request }) => {
  test.setTimeout(150_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Eq${tag}`;
  await enterGame(page, `e${tag}`, name);
  expect(await page.evaluate(() => window.__mir2!.bag().map((b) => [b.slot, b.name]))).toEqual([
    [0, '金创药(小量)'], [6, '蜡烛'], [7, '木剑'], [8, '布衣(男)'],
  ]);
  const naked = (await page.evaluate(() => window.__mir2!.self()))!.feature;
  expect([dressByte(naked), weaponByte(naked)]).toEqual([0, 0]);

  // F9 opens the bag (ClMain.pas:2050).
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await page.waitForTimeout(500);
  await shot(page, 'bag-open');

  // Double clicks wear the sword and the cloth (decision 8).
  for (const [item, slot] of [['木剑', 1], ['布衣(男)', 0]] as const) {
    const p = await uiPoint(page, `bag-slot-${await bagSlotOf(page, item)}`);
    await page.mouse.dblclick(p.x, p.y);
    await page.waitForFunction(([s, n]) => window.__mir2!.useItems()[s as number] === n, [slot, item] as const, { timeout: 10_000 });
  }
  const dressed = (await page.evaluate(() => window.__mir2!.self()))!.feature;
  expect([dressByte(dressed), weaponByte(dressed)]).toEqual([2, 2]);
  await page.waitForFunction(() => window.__mir2!.status()!.dc.hi === 6);
  expect(await page.evaluate(() => window.__mir2!.status()!.ac)).toEqual({ lo: 2, hi: 2 });
  await page.waitForTimeout(800);
  await shot(page, 'equipped');

  // F10 opens the equipment page; the next-page button shows the stats.
  await page.keyboard.press('F10');
  await page.waitForFunction(() => window.__mir2!.windows()!.state);
  await page.waitForTimeout(500);
  await shot(page, 'state-equipment');
  const next = await uiPoint(page, 'state-next');
  await page.mouse.click(next.x, next.y);
  await page.waitForFunction(() => window.__mir2!.windows()!.statePage === 1);
  await page.waitForTimeout(300);
  await shot(page, 'state-stats');
  await page.mouse.click(next.x, next.y);
  await page.waitForFunction(() => window.__mir2!.windows()!.statePage === 2);
  await page.waitForTimeout(300);
  await shot(page, 'state-weights');

  // Key 1 drinks the potion on belt slot 0 at 5 HP: the pool heals 5 HP per step up to the maximum 19.
  await hook(request, 'player', { player: name, hp: 5 });
  await page.waitForFunction(() => window.__mir2!.status()!.hp === 5);
  await page.keyboard.press('1');
  // Heal steps and natural regeneration can pass any single HP value between two polls: wait for "rising", then "full".
  await page.waitForFunction(() => window.__mir2!.status()!.hp > 5, null, { timeout: 5_000 });
  await page.waitForFunction(() => window.__mir2!.status()!.hp === 19, null, { timeout: 10_000 });
  expect(await page.evaluate(() => window.__mir2!.bag().map((b) => b.name))).toEqual(['蜡烛']);

  // Death next to a half-orc with 1 HP: grey screen, the candle drops, worn items stay.
  await hook(request, 'player', { player: name, hp: 1 });
  await hook(request, 'spawn', { player: name, monster: '半兽人', dx: 1, dy: 0 });
  await page.waitForFunction(() => window.__mir2!.self()!.dead, null, { timeout: 60_000 });
  await page.waitForFunction(() => window.__mir2!.items().some((i) => i.name === '蜡烛'), null, { timeout: 5_000 });
  await page.waitForTimeout(1500);
  await shot(page, 'dead-grey');
  // SM_DELITEMS (SendDelItemList): the client bag is empty and the weight is 0 without a new login.
  await page.waitForFunction(() => window.__mir2!.bag().length === 0 && window.__mir2!.status()!.weight === 0, null, { timeout: 5_000 });

  // Restart (DBotLogout + confirmation) -> character select -> start: home with HP 14, worn items, empty bag.
  const out = await uiPoint(page, 'logout-button');
  await page.mouse.click(out.x, out.y);
  await page.click('#dlg-ok');
  await page.waitForFunction(() => window.__mir2?.scene() === 'select');
  await expect.poll(() => page.evaluate(() => window.__mir2!.introChars().map((c) => c.name))).toContain(name);
  await startChar(page);
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.status() !== null);
  await page.waitForFunction(() => window.__mir2!.useItems()[0] === '布衣(男)');
  const s = (await page.evaluate(() => window.__mir2!.status()))!;
  expect([s.hp, s.bag]).toEqual([14, []]);
  expect(await page.evaluate(() => window.__mir2!.useItems().slice(0, 2))).toEqual(['布衣(男)', '木剑']);
  await page.waitForTimeout(800);
  await shot(page, 'after-restart');
  expect(errors).toEqual([]);
});

test('bag and state windows can be dragged by their own area (FState.dfm Floating, DWinCtl.pas:822-840)', async ({ page }) => {
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  await enterGame(page, `dr${tag}`, `Drag${tag}`);
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  const at = (x: number, y: number) => ({ x: box.x + x * k, y: box.y + y * k });
  const drag = async (from: { x: number; y: number }, dx: number, dy: number) => {
    const a = at(from.x, from.y);
    await page.mouse.move(a.x, a.y);
    await page.mouse.down();
    await page.mouse.move(a.x + (dx / 2) * k, a.y + (dy / 2) * k, { steps: 4 });
    await page.mouse.move(a.x + dx * k, a.y + dy * k, { steps: 4 });
    await page.mouse.up();
  };

  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  const bag0 = (await page.evaluate(() => window.__mir2!.uiRect('bag')))!;
  await drag({ x: bag0.x + 120, y: bag0.y + 12 }, 150, 90);
  const bag1 = (await page.evaluate(() => window.__mir2!.uiRect('bag')))!;
  expect([bag1.x - bag0.x, bag1.y - bag0.y]).toEqual([150, 90]);
  // The bag slots move with it and still take clicks.
  const slot = (await page.evaluate(() => window.__mir2!.uiRect('bag-slot-6')))!;
  expect(slot.x).toBeGreaterThanOrEqual(bag1.x);
  const sp = at(slot.x + slot.w / 2, slot.y + slot.h / 2);
  await page.mouse.click(sp.x, sp.y);
  await page.waitForFunction(() => window.__mir2!.moving() !== null);
  await page.mouse.click(sp.x, sp.y); // put it back
  await page.waitForFunction(() => window.__mir2!.moving() === null);
  expect((await page.evaluate(() => window.__mir2!.uiRect('bag')))!.x).toBe(bag1.x); // a slot click does not drag

  await page.keyboard.press('F10');
  await page.waitForFunction(() => window.__mir2!.windows()!.state);
  const st0 = (await page.evaluate(() => window.__mir2!.uiRect('state')))!;
  await drag({ x: st0.x + st0.w / 2, y: st0.y + 8 }, -200, 40);
  const st1 = (await page.evaluate(() => window.__mir2!.uiRect('state')))!;
  expect([st1.x - st0.x, st1.y - st0.y]).toEqual([-200, 40]);
});
