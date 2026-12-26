// M9: 白日门, 丛林迷宫 / 赤月峡谷 and 封魔谷. A character walks through MapInfo gates from the shipped regions into the
// new ones and their dungeons. Screenshots go to /tmp/mir2-m9-shots (the art is not ours; never commit it).
import { expect, test } from '@playwright/test';
import { enterAsTester, hookPlayer, shot, walkHops, type Hop } from './gates';

const HOPS: readonly Hop[] = [
  ['1', 47, 32, 45, 32, '11', '白日门'],
  ['11', 223, 302, 225, 300, '1001', '武器店'],
  ['11', 351, 239, 349, 239, '12', '丛林迷宫'],
  ['12', 91, 13, 89, 13, 'D10011', '赤月峡谷北入口'],
  ['4', 140, 69, 140, 67, 'D2001', '崎路'],
  ['D2001', 19, 99, 18, 97, 'D2002', '连接通道'],
];

test('gates lead into 白日门, 赤月峡谷 and 封魔谷', async ({ page, request }) => {
  test.setTimeout(180_000);
  const name = await enterAsTester(page, request, 'Hop');
  await walkHops(page, request, name, HOPS, '/tmp/mir2-m9-shots');
});

test('Tab shows the full region map; a map without a minimap says so', async ({ page, request }) => {
  const name = await enterAsTester(page, request, 'Map');
  await page.keyboard.press('Tab');
  await page.waitForFunction(() => window.__mir2!.miniMap()?.full === true);
  expect((await page.evaluate(() => window.__mir2!.miniMap()))!.mode).toBe(0); // the small minimap stays off
  // Not Delphi: entrances (to 毒蛇山谷, 沃玛森林, D001 and others, not the town shops) get yellow squares (GET /api/gates).
  await page.waitForFunction(() => (window.__mir2!.miniMap()?.gates ?? 0) > 0);
  await page.waitForTimeout(500);
  await shot(page, '/tmp/mir2-m9-shots', 'full-map-bichon');
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => window.__mir2!.miniMap()?.full === false);

  // Not Delphi: the full map writes the destination title beside each gate marker. 雷霆之路 (D2007) has five gates:
  // back to 烈焰殿, on to 霸者大厅, and three that send the player back to 疾风殿.
  await hookPlayer(request, { player: name, move: { map: 'D2007', x: 100, y: 100 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'D2007');
  await page.keyboard.press('Tab');
  await page.waitForFunction(() => (window.__mir2!.miniMap()?.gateTitles.length ?? 0) === 5, null, { timeout: 15_000 });
  expect((await page.evaluate(() => window.__mir2!.miniMap()))!.gateTitles.sort()).toEqual(
    ['烈焰殿', '疾风殿', '疾风殿', '疾风殿', '霸者大厅'].sort(),
  );
  await page.waitForTimeout(500);
  await shot(page, '/tmp/mir2-m9-shots', 'full-map-d2007-gate-titles');
  await page.keyboard.press('Escape');
  await page.waitForFunction(() => window.__mir2!.miniMap()?.full === false);

  // 0102 (肉店) has no MiniMap.txt entry: ClMain.pas:5442-5446 prints 没有可用的小地图。
  await hookPlayer(request, { player: name, move: { map: '0102', x: 5, y: 5 } });
  await page.waitForFunction(() => window.__mir2!.map() === '0102');
  await page.keyboard.press('Tab');
  await page.waitForFunction(() => window.__mir2!.chat().some((l) => l.includes('没有可用的小地图')));
  expect((await page.evaluate(() => window.__mir2!.miniMap()))!.full).toBe(false);
});
