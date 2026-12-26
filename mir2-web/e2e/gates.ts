// Shared by the m8, m9, m10 and 幻境 specs: walk a character through MapInfo gates into new maps.
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, type APIRequestContext, type Page } from '@playwright/test';
import { enterGame } from './intro';
import './mir2Debug';
import { E2E_API_PORT } from './ports';

export const HOOKS = `http://localhost:${E2E_API_PORT}/test`;

/**
 * A hop: [from map, start cell x, y (a free cell with a straight path to the gate), gate cell x, y, to map, MapInfo
 * title of the target]. Gates: Envir/MapInfo.txt.
 */
export type Hop = readonly [string, number, number, number, number, string, string];

export async function hookPlayer(request: APIRequestContext, data: object): Promise<void> {
  const r = await request.post(`${HOOKS}/player`, { data });
  expect(r.status()).toBe(200);
}

async function gamePoint(page: Page, gx: number, gy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + gx * k, y: box.y + gy * k };
}

/** Screen point of the cell (dx, dy) away from the player (the player stands at screen cell 412, 224). */
function cellPoint(page: Page, dx: number, dy: number): Promise<{ x: number; y: number }> {
  return gamePoint(page, 412 + 48 * dx, 224 + 32 * dy);
}

/** Walks one cell at a time toward (x, y); returns early when the map changes (a gate). */
async function walkTo(page: Page, x: number, y: number): Promise<void> {
  const startMap = await page.evaluate(() => window.__mir2!.map());
  for (let step = 0; step < 30; step++) {
    await page.waitForFunction(() => window.__mir2!.self()?.action === 'stand');
    const s = await page.evaluate(() => ({ map: window.__mir2!.map(), self: window.__mir2!.self()! }));
    if (s.map !== startMap || (s.self.x === x && s.self.y === y)) return;
    const pt = await cellPoint(page, Math.sign(x - s.self.x), Math.sign(y - s.self.y));
    await page.mouse.click(pt.x, pt.y);
    await page
      .waitForFunction(
        ([m, px, py]) => {
          const me = window.__mir2!.self();
          return window.__mir2!.map() !== m || (!!me && me.action === 'stand' && (me.x !== px || me.y !== py));
        },
        [startMap, s.self.x, s.self.y] as const,
        { timeout: 2_000 },
      )
      .catch(() => {});
  }
}

export async function shot(page: Page, dir: string, name: string): Promise<void> {
  mkdirSync(dir, { recursive: true });
  writeFileSync(`${dir}/${name}.png`, await page.locator('#stage canvas').screenshot());
}

/** Enters the game as a new level-40 character. Returns its name. */
export async function enterAsTester(page: Page, request: APIRequestContext, prefix: string): Promise<string> {
  const id = Date.now().toString(36).slice(-6);
  const name = `${prefix}${id}`;
  await enterGame(page, `${prefix.toLowerCase()}${id}`, name);
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.self() !== null);
  await hookPlayer(request, { player: name, level: 40 });
  return name;
}

/** Each hop: move next to the gate, walk onto it, and check the new map and its title; screenshot into `shotDir`. */
export async function walkHops(page: Page, request: APIRequestContext, name: string, hops: readonly Hop[], shotDir: string): Promise<void> {
  for (const [from, sx, sy, gx, gy, to, title] of hops) {
    await hookPlayer(request, { player: name, level: 40, move: { map: from, x: sx, y: sy } });
    await page.waitForFunction((m) => window.__mir2!.map() === m, from);
    await walkTo(page, gx, gy);
    await page.waitForFunction(
      ([m, t]) => window.__mir2!.map() === m && window.__mir2!.mapPosition().startsWith(`${t} `),
      [to, title] as const,
      { timeout: 10_000 },
    );
    await page.waitForTimeout(1_500); // let the map art load for the screenshot
    await shot(page, shotDir, `hop-${from}-${to}`);
  }
}

const RCC_MERCHANT = 50;

/** Clicks the merchant NPC `npcName` (it must be on screen) and waits for its dialog. */
export async function clickNpc(page: Page, npcName: string): Promise<void> {
  const find = ([n, race]: readonly [string, number]) => {
    const a = window.__mir2!.actors().find((x) => x.name === n && x.race === race);
    return a ? window.__mir2!.screenRect(a.id) : null;
  };
  await page.waitForFunction(find, [npcName, RCC_MERCHANT] as const, { timeout: 10_000 });
  const r = (await page.evaluate(find, [npcName, RCC_MERCHANT] as const))!;
  const pt = await gamePoint(page, r.x + r.w / 2, Math.min(340, r.y + r.h / 2));
  await page.mouse.click(pt.x, pt.y);
  await page.waitForFunction((n) => window.__mir2!.merchant()?.npcName === n, npcName, { timeout: 10_000 });
}

/** Clicks the UI element `name` (window.__mir2.uiRect), e.g. a dialog link merchant-cmd-@go. */
export async function clickUi(page: Page, name: string): Promise<void> {
  await page.waitForFunction((n) => window.__mir2!.uiRect(n) !== null, name);
  const r = (await page.evaluate((n) => window.__mir2!.uiRect(n), name))!;
  const pt = await gamePoint(page, r.x + r.w / 2, r.y + r.h / 2);
  await page.mouse.click(pt.x, pt.y);
}
