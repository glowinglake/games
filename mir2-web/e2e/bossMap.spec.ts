// Not Delphi: the minimap and the full map (Tab) draw the boss spawn areas of the map (red rings, shared/game/bosses.ts).
// Screenshots go to /tmp/mir2-boss-shots (the art is not ours; never commit it).
import { expect, test } from '@playwright/test';
import { enterAsTester, hookPlayer, shot } from './gates';

const SHOTS = '/tmp/mir2-boss-shots';

test('the full map writes the bosses of 虹魔殿 and 石墓; a map without one has none', async ({ page, request }) => {
  test.setTimeout(60_000);
  const name = await enterAsTester(page, request, 'Bos');
  await page.waitForFunction(() => window.__mir2!.map() === '0');
  await page.keyboard.press('Tab');
  await page.waitForFunction(() => window.__mir2!.miniMap()?.full === true && (window.__mir2!.miniMap()?.gates ?? 0) > 0);
  expect((await page.evaluate(() => window.__mir2!.miniMap()))!.bosses).toBe(0);
  await page.keyboard.press('Escape');

  await hookPlayer(request, { player: name, move: { map: 'D2013', x: 25, y: 35 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'D2013');
  await page.keyboard.press('Tab');
  await page.waitForFunction(() => (window.__mir2!.miniMap()?.bossTitles.length ?? 0) > 0, null, { timeout: 15_000 });
  expect((await page.evaluate(() => window.__mir2!.miniMap()))!.bossTitles).toEqual(['虹魔教主']);
  await page.waitForTimeout(500);
  await shot(page, SHOTS, 'full-d2013');
  await page.keyboard.press('Escape');
  // The small minimap (M) draws the same ring near the player; M twice more turns it off again.
  await page.keyboard.press('m');
  await page.waitForFunction(() => window.__mir2!.miniMap()?.visible === true && window.__mir2!.miniMap()?.bosses === 1);
  await page.waitForTimeout(500);
  await shot(page, SHOTS, 'small-d2013');
  await page.keyboard.press('m');
  await page.keyboard.press('m');
  await page.waitForFunction(() => window.__mir2!.miniMap()?.visible === false);

  await hookPlayer(request, { player: name, move: { map: 'D717', x: 100, y: 100 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'D717');
  await page.keyboard.press('Tab');
  await page.waitForFunction(() => window.__mir2!.miniMap()?.bossTitles.slice().sort().join() === '白野猪x4(全图),邪恶毒蛇x2(全图)', null, { timeout: 15_000 });
  await page.waitForTimeout(500);
  await shot(page, SHOTS, 'full-d717');
  await page.keyboard.press('Escape');

});
