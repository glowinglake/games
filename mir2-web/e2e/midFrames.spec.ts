// Not Delphi: 技能补帧 and 人物补帧 (F12 panel, both on by default). Spells and the human body, hair and weapon show
// the in-between frames of the `<lib>_mid` libraries (npm run mid-frames -w @mir2/assets) in the second half of each
// frame. When a mid library is missing, the client keeps the plain frames, so this test needs the generated
// libraries only for the request checks.
import { existsSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame } from './intro';
import { E2E_API_PORT } from './ports';

const HOOKS = `http://localhost:${E2E_API_PORT}/test`;
const HAVE_MID = existsSync('packages/client/public/assets/libs/hum_mid/manifest.json');

async function post(request: APIRequestContext, path: string, data: object): Promise<unknown> {
  const r = await request.post(`${HOOKS}/${path}`, { data });
  expect(r.status()).toBe(200);
  return r.json();
}

async function gamePoint(page: Page, gx: number, gy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + gx * k, y: box.y + gy * k };
}

test('技能补帧 and 人物补帧 are on by default, load the mid libraries while swinging, and turn off', async ({ page, request }) => {
  test.setTimeout(90_000);
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(`PAGEERROR: ${e.message}`));
  page.on('console', (m) => {
    if (m.type() === 'error' && !m.text().includes('404')) errors.push(`CONSOLE_ERROR: ${m.text()}`);
  });
  const midRequests: string[] = [];
  page.on('request', (r) => {
    if (/\/libs\/[a-z0-9]+_mid\//.test(r.url())) midRequests.push(r.url());
  });

  await post(request, 'clear', {}); // monsters that earlier tests left near the start point
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Mf${tag}`;
  await enterGame(page, `mf${tag}`, name, { job: 0 });
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.status() !== null);
  await post(request, 'player', { player: name, level: 40 });
  await page.waitForFunction(() => window.__mir2!.status()!.level === 40);

  const drawer = page.locator('.mir-gfx-drawer');
  await page.keyboard.press('F12');
  await expect(drawer).toBeVisible();
  const row = drawer.locator('.mir-gfx-row', { hasText: '技能补帧' });
  const bodyRow = drawer.locator('.mir-gfx-row', { hasText: '人物补帧' });
  await expect(row.locator('button')).toHaveText('开');
  await expect(bodyRow.locator('button')).toHaveText('开');
  await page.keyboard.press('Escape');

  const { id } = (await post(request, 'spawn', { player: name, monster: '稻草人', dx: 1, dy: 0, hp: 30_000 })) as { id: number };
  await page.waitForFunction((i) => window.__mir2!.screenRect(i) !== null, id, { timeout: 10_000 });
  const r = (await page.evaluate((i) => window.__mir2!.screenRect(i), id))!;
  const pt = await gamePoint(page, r.x + r.w / 2, r.y + r.h / 2);
  await page.mouse.move(pt.x, pt.y);
  await page.keyboard.down('Shift');
  await page.mouse.down();
  await page.waitForTimeout(3_000);
  await page.mouse.up();
  await page.keyboard.up('Shift');

  if (HAVE_MID) {
    expect(midRequests.some((u) => u.includes('/magic_mid/'))).toBe(true);
    expect(midRequests.some((u) => u.includes('/hum_mid/'))).toBe(true);
  }
  expect(errors).toEqual([]);

  // 慢动作 ×0.25: one swing takes about four times longer in real time; ×1 brings the normal speed back.
  const swingMs = async (): Promise<number> => {
    await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand');
    const t = page.evaluate(
      () =>
        new Promise<number>((resolve, reject) => {
          let start = 0;
          const trace: string[] = [];
          const t0 = performance.now();
          const loop = (): void => {
            const a = window.__mir2!.self()!.action;
            if (trace[trace.length - 1] !== a) trace.push(a);
            if (start === 0 && a !== 'stand') start = performance.now();
            if (start !== 0 && a === 'stand') return resolve(performance.now() - start);
            if (performance.now() - t0 > 15_000) return reject(new Error(`no full swing: ${trace.join(' > ')}`));
            requestAnimationFrame(loop);
          };
          requestAnimationFrame(loop);
        }),
    );
    // One Shift + click is one swing (holding the button could chain a second one). A click in the gap after the
    // last swing can start nothing: click again until a swing starts.
    for (let i = 0; i < 20; i++) {
      await page.keyboard.down('Shift');
      await page.mouse.click(pt.x, pt.y);
      await page.keyboard.up('Shift');
      if (await page.evaluate(() => window.__mir2!.self()!.action !== 'stand')) break;
      await page.waitForTimeout(300);
    }
    return t;
  };
  const normal = await swingMs();
  await page.keyboard.press('F12');
  await drawer.getByRole('button', { name: '×0.25' }).click();
  await page.keyboard.press('Escape');
  const slow = await swingMs();
  expect(slow / normal).toBeGreaterThan(3);
  expect(slow / normal).toBeLessThan(5.5);
  await page.keyboard.press('F12');
  await drawer.getByRole('button', { name: '×1', exact: true }).click();
  await page.keyboard.press('Escape');
  expect((await swingMs()) / normal).toBeLessThan(1.5);

  // The switch turns it off, and the setting is saved.
  await page.keyboard.press('F12');
  await row.locator('button').click();
  await bodyRow.locator('button').click();
  await expect(row.locator('button')).toHaveText('关');
  await expect(bodyRow.locator('button')).toHaveText('关');
  const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('mir2.visualSettings') ?? '{}'));
  expect([saved.midFrames, saved.midBody]).toEqual([false, false]);
});
