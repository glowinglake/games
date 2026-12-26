// Mouse picking (PlayScn.pas GetAttackFocusCharacter): the pixel test (TActor.CheckSelect) comes first, so a click
// anywhere on a big monster's body selects it, not only in the 40 x 70 box at the centre of its frame.
import { expect, test } from '@playwright/test';
import { enterAsTester, HOOKS } from './gates';

test('a click on a big monster outside the central 40 x 70 box still picks it (pixel test)', async ({ page, request }) => {
  const name = await enterAsTester(page, request, 'Pick');
  const r = await request.post(`${HOOKS}/spawn`, { data: { player: name, monster: '祖玛教主', dx: 4, dy: 2, hp: 30_000 } });
  expect(r.status()).toBe(200);
  const { id } = (await r.json()) as { id: number };
  await page.waitForFunction((i) => window.__mir2!.screenRect(i) !== null, id, { timeout: 15_000 });
  await page.waitForTimeout(1_500); // the pixels of the frame are read on the first pick; let the page settle

  // In one go (the monster may move): every 2nd pixel of its frame rectangle, picked or not, inside the box or not.
  const res = await page.evaluate((i) => {
    const rect = window.__mir2!.screenRect(i)!;
    const cx = rect.w > 40 ? Math.floor((rect.w - 40) / 2) : 0;
    const cy = rect.h > 70 ? Math.floor((rect.h - 70) / 2) : 0;
    let outsideBoxPicked = 0;
    let insideBoxPicked = 0;
    let missed = 0;
    for (let dy = 0; dy < rect.h; dy += 2) {
      for (let dx = 0; dx < rect.w; dx += 2) {
        const inBox = dx >= cx && dx <= rect.w - cx && dy >= cy && dy <= rect.h - cy;
        const hit = window.__mir2!.pickAt(rect.x + dx, rect.y + dy) === i;
        if (hit && inBox) insideBoxPicked++;
        else if (hit) outsideBoxPicked++;
        else missed++;
      }
    }
    return { w: rect.w, h: rect.h, outsideBoxPicked, insideBoxPicked, missed };
  }, id);
  console.log('pick sample', JSON.stringify(res));
  expect(res.w).toBeGreaterThan(40);
  expect(res.insideBoxPicked).toBeGreaterThan(0);
  expect(res.outsideBoxPicked).toBeGreaterThan(50); // the body outside the box picks now
  expect(res.missed).toBeGreaterThan(0); // transparent corners of the frame do not
});
