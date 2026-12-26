// 赤月恶魔 (RaceImg 34, TBigHeartMon) has one direction: Delphi sets m_btDir := 0 (HerbActor.pas:738-742). With the
// server's direction its attack frames pointed past the art, so in 幻境九层 it vanished and could not be clicked while
// it attacked the player next to it.
import { expect, test } from '@playwright/test';
import { enterAsTester, hookPlayer, HOOKS } from './gates';

test('赤月恶魔 in 幻境九层 stays drawn and clickable while it attacks', async ({ page, request }) => {
  const name = await enterAsTester(page, request, 'Rmp');
  await hookPlayer(request, { player: name, level: 40, move: { map: 'H009', x: 152, y: 108 } });
  await page.waitForFunction(() => window.__mir2!.map() === 'H009');
  const r = await request.post(`${HOOKS}/spawn`, { data: { player: name, monster: '赤月恶魔', dx: 3, dy: -2, hp: 30_000 } });
  expect(r.status()).toBe(200);
  const { id } = (await r.json()) as { id: number };
  await page.waitForFunction((i) => window.__mir2!.actors().find((a) => a.id === i)?.action === 'hit', id, { timeout: 15_000 });
  const res = await page.evaluate((i) => {
    const rect = window.__mir2!.screenRect(i)!;
    let hit = 0;
    for (let dy = 0; dy < rect.h; dy += 4) for (let dx = 0; dx < rect.w; dx += 4) if (window.__mir2!.pickAt(rect.x + dx, rect.y + dy) === i) hit++;
    return { w: rect.w, h: rect.h, hit };
  }, id);
  console.log('red moon while attacking', JSON.stringify(res));
  expect(res.w).toBeGreaterThan(100);
  expect(res.hit).toBeGreaterThan(100);
  await page.screenshot({ path: '/tmp/botscratch/redmoon9.png' });
});
