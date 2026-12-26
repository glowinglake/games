// M8: the full 比奇, 沃玛森林, 毒蛇山谷 and 盟重 regions. A character walks through MapInfo gates into new dungeon
// floors; each new map loads, shows its MapInfo title at the bottom left, and draws its art.
// Screenshots go to /tmp/mir2-m8-shots (the art is not ours; never commit it).
import { expect, test } from '@playwright/test';
import { enterAsTester, HOOKS, shot, walkHops, type Hop } from './gates';

const SHOTS = '/tmp/mir2-m8-shots';

const HOPS: readonly Hop[] = [
  ['D001', 32, 328, 30, 328, 'D002', '兽人古墓二层'],
  ['D002', 115, 95, 117, 95, 'D003', '兽人古墓三层'],
  ['1', 85, 279, 84, 277, 'D021', '沃玛寺庙入口'],
  ['D022', 250, 205, 251, 207, 'D023', '沃玛寺庙二层'],
  ['2', 564, 171, 564, 169, 'D421', '山谷矿区'],
  ['0157', 20, 17, 20, 15, 'D501', '祖玛寺庙一层'],
  ['D501', 348, 170, 350, 170, 'D502', '祖玛寺庙二层'],
];

test('gates lead into the new dungeon floors of 比奇, 沃玛, 毒蛇山谷 and 盟重', async ({ page, request }) => {
  test.setTimeout(180_000);
  const name = await enterAsTester(page, request, 'Gate');
  await walkHops(page, request, name, HOPS, SHOTS);
});

test('the new monster art (mon12, mon13, mon14) draws', async ({ page, request }) => {
  const name = await enterAsTester(page, request, 'Mon');
  const monsters: [string, number, number][] = [['红野猪', 2, 0], ['钳虫', -2, 0], ['蝎蛇', 0, 2]];
  for (const [monster, dx, dy] of monsters) {
    const r = await request.post(`${HOOKS}/spawn`, { data: { player: name, monster, dx, dy, hp: 10_000 } });
    expect(r.status()).toBe(200);
  }
  for (const [monster] of monsters) {
    await page.waitForFunction((n) => {
      const a = window.__mir2!.actors().find((x) => x.name === n);
      return !!a && window.__mir2!.screenRect(a.id) !== null;
    }, monster);
  }
  await shot(page, SHOTS, 'new-monsters');
});
