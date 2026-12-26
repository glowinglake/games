// M2 done-when: a player kills a monster on map 0, sees it die, picks up the gold and gains exp. The monster comes from
// the TEST-ONLY spawn hook (POST /test/spawn, MIR2_TEST_HOOKS=1 in playwright.config.ts): a scarecrow (稻草人) with
// 3 HP and 60 gold diagonally next to the player (the first drop cell is the player's own cell, which a
// living object blocks, so the gold lands on the free cell right of the player, where the screenshot shows it).
// A second test spawns one of each map-0 monster for a visual check.
// Screenshots go to /tmp/mir2-m2-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame as enterIntro } from './intro';
import { E2E_API_PORT } from './ports';

const SHOTS = '/tmp/mir2-m2-shots';
const API_PORT = E2E_API_PORT;
const HOOK = `http://localhost:${API_PORT}/test/spawn`;

// Test monsters stay alive after a test; aggressive ones near the home point would attack the next test's player.
test.beforeEach(async ({ request }) => {
  const r = await request.post(`http://localhost:${API_PORT}/test/clear`);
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
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.status() !== null);
}

async function spawn(request: APIRequestContext, player: string, monster: string, dx: number, dy: number, extra: object = {}): Promise<number> {
  const r = await request.post(HOOK, { data: { player, monster, dx, dy, ...extra } });
  expect(r.status()).toBe(200);
  return ((await r.json()) as { id: number }).id;
}

/** Page point of a game pixel. */
async function gamePoint(page: Page, gx: number, gy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + gx * k, y: box.y + gy * k };
}

/** Page point that picks cell (self + dx, self + dy) while standing (see e2e/m1.spec.ts cellPoint). */
function cellPoint(page: Page, dx: number, dy: number): Promise<{ x: number; y: number }> {
  return gamePoint(page, 412 + 48 * dx, 224 + 32 * dy);
}

test('a player kills a monster, sees it die, picks up the gold and gains exp', async ({ page, request }) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Kil${tag}`;
  await enterGame(page, `k${tag}`, name);

  const id = await spawn(request, name, '稻草人', 1, 1, { hp: 3, gold: 60 });
  await page.waitForFunction((i) => window.__mir2!.screenRect(i) !== null, id, { timeout: 10_000 });
  await page.waitForTimeout(500);
  await shot(page, 'monster-next-to-player');

  // Left click on the monster body: g_TargetCret, then MouseTimer keeps attacking (ClMain.pas:2850-2878, 2960-2995).
  const r = (await page.evaluate((i) => window.__mir2!.screenRect(i), id))!;
  const p = await gamePoint(page, r.x + r.w / 2, r.y + r.h / 2);
  await page.mouse.click(p.x, p.y);
  await page.waitForFunction(() => window.__mir2!.self()!.action === 'hit', null, { timeout: 10_000, polling: 20 });
  await shot(page, 'player-hits');
  await page.waitForFunction((i) => window.__mir2!.actors().find((a) => a.id === i)?.dead === true, id, { timeout: 60_000 });
  await page.waitForTimeout(1500);
  await shot(page, 'monster-dead');

  const status = (await page.evaluate(() => window.__mir2!.status()))!;
  expect(status.exp).toBe(15);
  expect(await page.evaluate(() => window.__mir2!.chat())).toContain('已获得 15 点经验值');

  const gold = (await page.evaluate(() => window.__mir2!.items().find((i) => i.name === '金币')))!;
  expect(gold.looks).toBe(113);
  await shot(page, 'gold-on-ground');
  const me = (await page.evaluate(() => window.__mir2!.self()))!;
  const c = await cellPoint(page, gold.x - me.x, gold.y - me.y);
  await page.mouse.click(c.x, c.y);
  await page.waitForFunction(({ x, y }) => {
    const s = window.__mir2!.self()!;
    return s.x === x && s.y === y && s.action === 'stand';
  }, { x: gold.x, y: gold.y }, { timeout: 10_000 });
  await page.keyboard.press('z');
  await page.waitForFunction(() => window.__mir2!.status()!.gold === 60, null, { timeout: 10_000 });
  expect(await page.evaluate(() => window.__mir2!.items().length)).toBe(0);
  await page.waitForTimeout(300);
  await shot(page, 'after-pickup');
  expect(errors).toEqual([]);
});

test('one of each map-0 monster for the visual check', async ({ page, request }) => {
  test.setTimeout(60_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Viw${tag}`;
  await enterGame(page, `v${tag}`, name);
  const kinds: [string, number, number][] = [
    ['鸡', -4, -3], ['鹿', -2, -3], ['稻草人', 0, -3], ['多钩猫', 2, -3], ['钉耙猫', 4, -3],
    ['半兽人', -3, 3], ['蛤蟆', 0, 3], ['森林雪人', 3, 3],
  ];
  const ids: number[] = [];
  for (const [m, dx, dy] of kinds) ids.push(await spawn(request, name, m, dx, dy));
  await page.waitForFunction((list) => list.every((i) => window.__mir2!.screenRect(i) !== null), ids, { timeout: 15_000 });
  await page.waitForTimeout(800);
  await shot(page, 'map0-monsters');
  const races = await page.evaluate((list) => list.map((i) => window.__mir2!.actors().find((a) => a.id === i)!.race), ids);
  expect(races).toEqual([11, 11, 18, 17, 17, 19, 19, 10]);
  expect(errors).toEqual([]);
});
