// Not Delphi: auto 烈火剑法 (MIR2_AUTO_FIRE_SWORD=1). The skill key turns it on; while the player keeps hitting, a new
// charge comes 0.5 s after each fire hit (1 MP), so the swings keep coming as fire hits; the key turns it off again.
// The shared e2e server runs without the option, so this file runs only when the option is set for the whole run:
//   MIR2_AUTO_FIRE_SWORD=1 npx playwright test e2e/autoFireSword.spec.ts
// (Playwright passes the environment on to the server it starts.)
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame } from './intro';
import { E2E_API_PORT } from './ports';

const HOOKS = `http://localhost:${E2E_API_PORT}/test`;
const U_WEAPON = 1;

test.skip(process.env.MIR2_AUTO_FIRE_SWORD !== '1', 'needs MIR2_AUTO_FIRE_SWORD=1 for the server');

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

async function dblclickBagItem(page: Page, name: string): Promise<void> {
  await page.waitForFunction((n) => window.__mir2!.bag().some((b) => b.name === n), name);
  const slot = await page.evaluate((n) => window.__mir2!.bag().find((b) => b.name === n)!.slot, name);
  const p = await uiPoint(page, `bag-slot-${slot}`);
  await page.mouse.dblclick(p.x, p.y);
}

async function post(request: APIRequestContext, path: string, data: object): Promise<unknown> {
  const r = await request.post(`${HOOKS}/${path}`, { data });
  expect(r.status()).toBe(200);
  return r.json();
}

/** Counts the own fire-hit swings (the action changes to 'fireHit') from now on. */
async function countFireHits(page: Page): Promise<void> {
  await page.evaluate(() => {
    const w = window as unknown as { __fires: number; __fireTimer?: number };
    w.__fires = 0;
    let last = '';
    window.clearInterval(w.__fireTimer);
    w.__fireTimer = window.setInterval(() => {
      const a = window.__mir2!.self()!.action;
      if (a === 'fireHit' && last !== 'fireHit') w.__fires++;
      last = a;
    }, 10);
  });
}
const fires = (page: Page) => page.evaluate(() => (window as unknown as { __fires: number }).__fires);

test('the 烈火剑法 key turns auto Flaming Sword on; held attacks keep coming as fire hits; the key turns it off', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  await post(request, 'clear', {});
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Af${tag}`;
  await enterGame(page, `af${tag}`, name, { job: 0 });
  await page.waitForFunction(() => window.__mir2?.scene() === 'play' && window.__mir2.status() !== null);
  await post(request, 'player', { player: name, level: 40, give: ['烈火剑法'] });
  await page.waitForFunction(() => window.__mir2!.status()!.level === 40 && window.__mir2!.bag().some((b) => b.name === '烈火剑法'));

  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await dblclickBagItem(page, '木剑');
  await page.waitForFunction((s) => window.__mir2!.useItems()[s] === '木剑', U_WEAPON);
  await dblclickBagItem(page, '烈火剑法');
  await page.waitForFunction(() => window.__mir2!.magics().some((m) => m.name === '烈火剑法') && window.__mir2!.moving() === null);
  await page.keyboard.press('F9');

  // Bind 烈火剑法 (row 0) to F1.
  await page.keyboard.press('F11');
  await page.waitForFunction(() => window.__mir2!.windows()!.state && window.__mir2!.windows()!.statePage === 3);
  await page.mouse.click(...Object.values(await uiPoint(page, 'state-mag-0')) as [number, number]);
  await page.waitForFunction(() => window.__mir2!.windows()!.keySel);
  await page.mouse.click(...Object.values(await uiPoint(page, 'keysel-f1')) as [number, number]);
  await page.mouse.click(...Object.values(await uiPoint(page, 'keysel-ok')) as [number, number]);
  await page.waitForFunction(() => window.__mir2!.magics()[0]?.key === 0x31);
  await page.keyboard.press('F11');
  await page.waitForFunction(() => !window.__mir2!.windows()!.state);

  await page.keyboard.press('F1');
  await page.waitForFunction(() => window.__mir2!.chat().some((l) => l.includes('开启烈火剑法')), null, { timeout: 5_000 });
  await page.waitForFunction(() => window.__mir2!.skillFlags()?.fir === true, null, { timeout: 5_000 });

  /** A 30 000 HP scarecrow east of the player; holds Shift + the left button on it for `ms` and gives the fire hits. */
  const swingAtScarecrow = async (ms: number): Promise<number> => {
    const { id } = (await post(request, 'spawn', { player: name, monster: '稻草人', dx: 1, dy: 0, hp: 30_000 })) as { id: number };
    await page.waitForFunction((i) => window.__mir2!.screenRect(i) !== null, id, { timeout: 10_000 });
    await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand');
    const r = (await page.evaluate((i) => window.__mir2!.screenRect(i), id))!;
    const pt = await gamePoint(page, r.x + r.w / 2, r.y + r.h / 2);
    await countFireHits(page);
    await page.mouse.move(pt.x, pt.y);
    await page.keyboard.down('Shift');
    await page.mouse.down();
    await page.waitForTimeout(ms);
    await page.mouse.up();
    await page.keyboard.up('Shift');
    return fires(page);
  };

  // Shift + the left button: the client swings toward the cell even when the struck sprite moves away from the mouse
  // (ClMain.pas:2879-2890). A swing takes a bit under 1 s, so the new charge (0.5 s after a fire hit) is there before
  // the next swing: every swing is a fire hit.
  const mpBefore = await page.evaluate(() => window.__mir2!.status()!.mp);
  const onCount = await swingAtScarecrow(6_000);
  const mpAfter = await page.evaluate(() => window.__mir2!.status()!.mp);
  expect(onCount).toBeGreaterThanOrEqual(4);
  expect(mpBefore - mpAfter).toBeLessThan(onCount * 2); // 1 MP per charge (MP regen only lowers the drop)

  // A map change clears the client's skill flags (ClMain) while the server still holds the charge. The next plain swing
  // makes the server send '+FIR' again, so the fire hits come back (before the fix they stopped for good).
  await page.waitForFunction(() => window.__mir2!.skillFlags()?.fir === true, null, { timeout: 5_000 });
  await post(request, 'player', { player: name, move: { map: 'D2007', x: 100, y: 100 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'D2007' && window.__mir2!.self() !== null, null, { timeout: 15_000 });
  expect(await page.evaluate(() => window.__mir2!.skillFlags()?.fir)).toBe(false);
  expect(await swingAtScarecrow(5_000)).toBeGreaterThanOrEqual(2);

  // F1 again turns it off: after the charge that may still wait is used, no more fire hits.
  await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand');
  await page.keyboard.press('F1');
  await page.waitForFunction(() => window.__mir2!.chat().some((l) => l.includes('关闭烈火剑法')), null, { timeout: 5_000 });
  await swingAtScarecrow(2_500);
  await page.waitForFunction(() => window.__mir2!.skillFlags()?.fir === false && window.__mir2!.self()!.action === 'stand');
  await page.waitForTimeout(1_200);
  expect(await swingAtScarecrow(3_000)).toBe(0);
});
