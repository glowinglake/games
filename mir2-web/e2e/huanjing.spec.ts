// Not Delphi data: 幻境 (packages/server/src/data/huanjing.ts). 幻境使者 in 盟重 takes a character to 幻境一层; gates
// lead down to 幻境十层 (幻境向导 on 幻境三层 is the way to 四层), and back up to 盟重; 圣域引路人 on 幻境十层 says
// 圣域 is not open. Screenshots go to /tmp/mir2-huanjing-shots (the art is not ours).
import { test } from '@playwright/test';
import { clickNpc, clickUi, enterAsTester, hookPlayer, shot, walkHops, type Hop } from './gates';

const SHOTS = '/tmp/mir2-huanjing-shots';

const DOWN: readonly Hop[] = [
  ['H001', 10, 10, 10, 9, 'H002', '幻境二层'],
  ['H002', 364, 230, 364, 229, 'H003', '幻境三层'],
  ['H004', 193, 123, 193, 124, 'H005', '幻境五层'],
  ['H005', 37, 226, 36, 225, 'H006', '幻境六层'],
  ['H006', 82, 25, 83, 25, 'H007', '幻境七层'],
  ['H007', 123, 11, 123, 10, 'H008', '幻境八层'],
  ['H008', 22, 30, 22, 29, 'H009', '幻境九层'],
  ['H009', 149, 104, 149, 103, 'H010', '幻境十层'],
];
const UP: readonly Hop[] = [
  ['H010', 156, 156, 155, 155, 'H009', '幻境九层'],
  ['H004', 9, 26, 9, 25, 'H003', '幻境三层'],
  ['H001', 72, 66, 72, 65, '3', '盟重省'],
];

test('幻境使者 in 盟重 opens 幻境; 幻境向导 takes 三层 to 四层; 圣域引路人 says 圣域 is not open', async ({ page, request }) => {
  test.setTimeout(120_000);
  const name = await enterAsTester(page, request, 'Hj');
  await hookPlayer(request, { player: name, move: { map: '3', x: 344, y: 339 } });
  await page.waitForFunction(() => window.__mir2!.map() === '3' && window.__mir2!.self()?.y === 339);
  await clickNpc(page, '幻境使者');
  await clickUi(page, 'merchant-cmd-@go');
  await page.waitForFunction(() => window.__mir2!.map() === 'H001' && window.__mir2!.mapPosition().startsWith('幻境一层 '), undefined, { timeout: 10_000 });
  await page.waitForTimeout(1_500);
  await shot(page, SHOTS, 'enter-H001');

  await hookPlayer(request, { player: name, move: { map: 'H003', x: 83, y: 85 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'H003' && window.__mir2!.self()?.y === 85);
  await clickNpc(page, '幻境向导');
  await clickUi(page, 'merchant-cmd-@a1');
  await page.waitForFunction(() => window.__mir2!.map() === 'H004', undefined, { timeout: 10_000 });

  await hookPlayer(request, { player: name, move: { map: 'H010', x: 370, y: 376 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'H010' && window.__mir2!.self()?.y === 376);
  await clickNpc(page, '圣域引路人');
  await clickUi(page, 'merchant-cmd-@a1');
  await page.waitForFunction(() => window.__mir2!.merchant()?.text.includes('这个地方还未开放') === true);
  await shot(page, SHOTS, 'H010-shengyu');
});

test('gates lead down through 幻境一层 .. 十层 and back up to 盟重', async ({ page, request }) => {
  test.setTimeout(240_000);
  const name = await enterAsTester(page, request, 'Hk');
  await walkHops(page, request, name, [...DOWN, ...UP], SHOTS);
});
