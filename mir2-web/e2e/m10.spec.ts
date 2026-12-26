// M10: 苍月岛 town, 牛魔寺庙 and 魔龙城 (art from the Shanda client, with Korean frames where Shanda has none).
// The NPCs 海边老人 (map 0) and 远古比奇传送石 (map 5) take a character in; then MapInfo gate hops. A gate into an
// unshipped map (D003 -> 尸魔洞 D2053) does nothing. Screenshots go to /tmp/mir2-m10-shots (the art is not ours).
import { expect, test } from '@playwright/test';
import { clickNpc, clickUi, enterAsTester, HOOKS, hookPlayer, shot, walkHops, type Hop } from './gates';

const SHOTS = '/tmp/mir2-m10-shots';

const HOPS: readonly Hop[] = [
  ['5', 657, 461, 655, 459, 'D2070', '牛魔寺庙入口'],
  ['D2070', 32, 21, 32, 19, 'D2071', '牛魔寺庙一层'],
  ['D2078', 255, 253, 255, 255, 'D2079', '牛魔寺庙大厅'],
  ['6', 115, 150, 115, 148, 'B357', '魔龙军营'],
  ['B357', 7, 10, 7, 8, 'GA1', '魔龙宫殿'],
  ['6', 472, 378, 472, 376, '61', '魔龙东郊'],
];

test('海边老人 sails to 苍月岛; 远古比奇传送石 sends a level-40 character to 魔龙城', async ({ page, request }) => {
  test.setTimeout(120_000);
  const name = await enterAsTester(page, request, 'Sea');
  await hookPlayer(request, { player: name, gold: 5000, move: { map: '0', x: 251, y: 680 } });
  await page.waitForFunction(() => window.__mir2!.map() === '0' && window.__mir2!.self()?.x === 251 && window.__mir2!.self()?.y === 680);
  await clickNpc(page, '海边老人');
  await clickUi(page, 'merchant-cmd-@苍月岛');
  await page.waitForFunction(() => window.__mir2!.map() === '5', undefined, { timeout: 10_000 });
  await page.waitForTimeout(1_500);
  await shot(page, SHOTS, 'npc-0-5-cangyue');

  await hookPlayer(request, { player: name, move: { map: '5', x: 352, y: 593 } });
  await page.waitForFunction(() => window.__mir2!.self()?.x === 352 && window.__mir2!.self()?.y === 593);
  await clickNpc(page, '远古比奇传送石');
  await clickUi(page, 'merchant-cmd-@40级');
  await page.waitForFunction(() => window.__mir2!.map() === '6', undefined, { timeout: 10_000 });
  await page.waitForTimeout(1_500);
  await shot(page, SHOTS, 'npc-5-6-molong');
});

test('gates lead through 牛魔寺庙 and 魔龙城', async ({ page, request }) => {
  test.setTimeout(180_000);
  const name = await enterAsTester(page, request, 'Mol');
  await walkHops(page, request, name, HOPS, SHOTS);
});

test('a gate into an unshipped map (D003 -> 尸魔洞) leaves the character where it stands', async ({ page, request }) => {
  const name = await enterAsTester(page, request, 'Shut');
  await hookPlayer(request, { player: name, move: { map: 'D003', x: 36, y: 70 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'D003' && window.__mir2!.self()?.y === 70);
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  await page.mouse.click(box.x + 412 * k, box.y + (224 - 32) * k); // one cell up, onto the gate (36, 69)
  await page.waitForFunction(() => window.__mir2!.self()?.y === 69 && window.__mir2!.self()?.action === 'stand');
  await page.waitForTimeout(1_500);
  expect(await page.evaluate(() => window.__mir2!.map())).toBe('D003');
});

test('牛魔 and 魔龙 monsters draw from the Korean art (screenshots)', async ({ page, request }) => {
  test.setTimeout(90_000);
  const name = await enterAsTester(page, request, 'Art');
  const spawn = async (monster: string, dx: number, dy: number): Promise<void> => {
    const r = await request.post(`${HOOKS}/spawn`, { data: { player: name, monster, dx, dy, hp: 100_000 } });
    expect(r.status()).toBe(200);
  };
  await hookPlayer(request, { player: name, move: { map: 'D2079', x: 50, y: 50 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'D2079');
  await spawn('牛魔王', 2, 0);
  await spawn('牛魔法师', -2, 1);
  await page.waitForFunction(() => window.__mir2!.actors().some((a) => a.name.startsWith('牛魔王')), undefined, { timeout: 10_000 });
  await page.waitForTimeout(2_000);
  await shot(page, SHOTS, 'monsters-niumo');

  await hookPlayer(request, { player: name, move: { map: '66', x: 150, y: 150 } });
  await page.waitForFunction(() => window.__mir2!.map() === '66');
  await spawn('魔龙教主', 3, 0);
  await spawn('魔龙刀兵', -2, 1);
  await spawn('天狼蜘蛛', 0, 2);
  await page.waitForFunction(() => window.__mir2!.actors().some((a) => a.name.startsWith('魔龙教主')), undefined, { timeout: 10_000 });
  await page.waitForTimeout(2_000);
  await shot(page, SHOTS, 'monsters-molong');
});

test('a dialog teleport into an unshipped map (比奇老兵 -> 骨魔洞) takes no gold and says it is not open', async ({ page, request }) => {
  const name = await enterAsTester(page, request, 'Vet');
  await hookPlayer(request, { player: name, gold: 50_000, move: { map: '0', x: 330, y: 268 } });
  await page.waitForFunction(() => window.__mir2!.self()?.x === 330 && window.__mir2!.self()?.y === 268);
  await clickNpc(page, '比奇老兵');
  await clickUi(page, 'merchant-cmd-@前往远古探险');
  await clickUi(page, 'merchant-cmd-@远古苍月');
  await page.waitForFunction(() => window.__mir2!.merchant()?.text.includes('这个地方还未开放') === true);
  expect(await page.evaluate(() => [window.__mir2!.map(), window.__mir2!.status()?.gold])).toEqual(['0', 50_000]);
});

test('城市传送员 (not Delphi data): 盟重 to 魔龙城 and 封魔谷 to 苍月岛 for 2000 gold each', async ({ page, request }) => {
  test.setTimeout(60_000);
  const name = await enterAsTester(page, request, 'Tp');
  await hookPlayer(request, { player: name, gold: 5000, move: { map: '3', x: 339, y: 335 } });
  await page.waitForFunction(() => window.__mir2!.map() === '3' && window.__mir2!.self()?.y === 335);
  await clickNpc(page, '传送员');
  await clickUi(page, 'merchant-cmd-@魔龙城');
  await page.waitForFunction(() => window.__mir2!.map() === '6' && window.__mir2!.self()?.x === 76, undefined, { timeout: 10_000 });

  await hookPlayer(request, { player: name, move: { map: '4', x: 266, y: 258 } });
  await page.waitForFunction(() => window.__mir2!.map() === '4' && window.__mir2!.self()?.y === 258);
  await clickNpc(page, '传送员');
  await clickUi(page, 'merchant-cmd-@苍月岛');
  await page.waitForFunction(() => window.__mir2!.map() === '5' && window.__mir2!.self()?.x === 110, undefined, { timeout: 10_000 });
  await page.waitForFunction(() => window.__mir2!.status()?.gold === 1000);
});
