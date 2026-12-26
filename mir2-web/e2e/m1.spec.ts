// M1 done-when: log in, create a character, walk and run on map 0, two browsers see each other.
// Screenshots go to /tmp/mir2-m1-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';
import { hookPlayer } from './gates';
import { createAccount, createChar, login, startChar } from './intro';
import type { DebugActor } from './mir2Debug';

const SHOTS = '/tmp/mir2-m1-shots';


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

async function enterGame(page: Page, account: string, charName: string, sex: 0 | 1, shots: boolean): Promise<void> {
  await page.goto('/');
  await page.waitForFunction(() => window.__mir2?.scene() === 'login');
  if (shots) await shot(page, 'login');
  await createAccount(page, account);
  await login(page, account);
  await createChar(page, charName, { sex });
  if (shots) await shot(page, 'select');
  await startChar(page);
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.self() !== null);
}

/** Page point that picks cell (self + dx, self + dy) while standing: CXYfromMouseXY gives Round((mx-412)/48) + Rx. */
async function cellPoint(page: Page, dx: number, dy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + (412 + 48 * dx) * k, y: box.y + (224 + 32 * dy) * k };
}

function actorNamed(page: Page, name: string): Promise<DebugActor | null> {
  return page.evaluate((n) => window.__mir2!.actors().find((a) => a.name === n) ?? null, name);
}

test('two players log in, walk, run and see each other', async ({ browser }) => {
  test.setTimeout(120_000);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const ann = `Ann${tag}`;
  const bob = `Bob${tag}`;
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const a = await ctxA.newPage();
  const b = await ctxB.newPage();
  const errorsA = watchErrors(a);
  const errorsB = watchErrors(b);

  await enterGame(a, `a${tag}`, ann, 1, true);
  await enterGame(b, `b${tag}`, bob, 0, false);

  // Names arrive with the 1 s view scan (ObjBase.pas:15292).
  await a.waitForFunction((n) => window.__mir2!.actors().some((x) => x.name === n), bob, { timeout: 10_000 });
  await b.waitForFunction((n) => window.__mir2!.actors().some((x) => x.name === n), ann, { timeout: 10_000 });
  await a.waitForTimeout(1000);
  await shot(a, 'a-sees-b');

  // Walk: one left click = one step (ClMain.pas:1990). Walk away from Ann if she stands next to Bob on his row
  // (the client does not side-step around a person, so a click toward her would only turn him).
  const before = (await actorNamed(a, bob))!;
  const bobSelf = (await b.evaluate(() => window.__mir2!.self()))!;
  const annSeenByB = (await actorNamed(b, ann))!;
  const walkRight = !(annSeenByB.y === bobSelf.y && annSeenByB.x > bobSelf.x);
  // 4 columns away: at 2 columns the click can land on Ann's sprite (she may stand 1-2 rows below) and pickActor selects her.
  const p = await cellPoint(b, walkRight ? 4 : -4, 0);
  await b.mouse.click(p.x, p.y);
  await a.waitForFunction(
    ({ n, x, y }) => {
      const o = window.__mir2!.actors().find((q) => q.name === n);
      return !!o && (o.x !== x || o.y !== y);
    },
    { n: bob, x: before.x, y: before.y },
    { timeout: 10_000 },
  );
  await b.waitForTimeout(800);
  await shot(b, 'b-after-walk');

  // Run: hold the right button far away; the first step is a walk (run-up), then runs follow.
  // Run along Bob's row, away from Ann if she is on that row. Map 0 row 618 is walkable from x 282 to 296.
  const bobNow = (await b.evaluate(() => window.__mir2!.self()))!;
  const annNow = (await actorNamed(b, ann))!;
  const runRight = !(annNow.y === bobNow.y && annNow.x > bobNow.x);
  const r = await cellPoint(b, runRight ? 5 : -5, 0);
  await b.mouse.move(r.x, r.y);
  await b.mouse.down({ button: 'right' });
  await a.waitForFunction((n) => window.__mir2!.actors().find((q) => q.name === n)?.action === 'run', bob, { timeout: 10_000, polling: 50 });
  await shot(a, 'a-sees-b-run');
  await b.mouse.up({ button: 'right' });
  await b.waitForTimeout(1000);
  await shot(b, 'b-after-run');

  // Logout: A sees B disappear at once (World.leave).
  await ctxB.close();
  await a.waitForFunction((n) => !window.__mir2!.actors().some((q) => q.name === n), bob, { timeout: 10_000 });

  expect(errorsA).toEqual([]);
  expect(errorsB).toEqual([]);
  await ctxA.close();
});

test('map view screenshot for the SmTiles offset check', async ({ page }) => {
  const errors = watchErrors(page);
  await page.goto('/?view=map&x=302&y=614');
  await page.waitForFunction(() => (window as unknown as { __m0Ready?: boolean }).__m0Ready === true);
  await page.waitForTimeout(500);
  await shot(page, 'map-302-614-mid-offset-32');
  expect(errors).toEqual([]);
});

test('a held right button keeps running with the cursor over the see-through top of the bottom bar', async ({ page, request }) => {
  // DBottomInRealArea (FState.pas:3895-3910): the bar takes the mouse only on its visible pixels. Game y 352 is inside
  // the bar's rectangle (top 349) but shows open grass on map 0 at (220, 600).
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Bar${tag}`;
  await enterGame(page, `bar${tag}`, name, 0, false);
  await hookPlayer(request, { player: name, move: { map: '0', x: 220, y: 600 } });
  await page.waitForFunction(() => window.__mir2!.self()?.x === 220 && window.__mir2!.self()?.y === 600);
  const p = await cellPoint(page, 5, 4);
  await page.mouse.move(p.x, p.y);
  await page.mouse.down({ button: 'right' });
  await page.waitForFunction(() => (window.__mir2!.self()?.x ?? 0) >= 226, undefined, { timeout: 10_000 });
  await page.mouse.up({ button: 'right' });
});
