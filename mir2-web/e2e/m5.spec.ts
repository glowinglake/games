// M5 done-when: town NPC shops (weapon detail buy, sell, normal repair, StdMode 31 potion bundle unbind),
// indoor map gates & storage (bookstore 0132 80% pricing, warehouse 0140 store/getback), and multiplayer
// chat, speech bubbles, whispers, group creation & shared group XP.
// Screenshots go to /tmp/mir2-m5-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame as enterIntro } from './intro';
import { E2E_API_PORT } from './ports';

const SHOTS = '/tmp/mir2-m5-shots';
const HOOKS = `http://localhost:${E2E_API_PORT}/test`;

const RCC_MERCHANT = 50;

test.beforeEach(async ({ request }) => {
  const r = await request.post(`${HOOKS}/clear`);
  expect(r.status()).toBe(200);
});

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

async function enterGame(page: Page, account: string, charName: string, job: '0' | '1' | '2' = '0'): Promise<void> {
  await enterIntro(page, account, charName, { job: Number(job) as 0 | 1 | 2 });
  await page.waitForFunction(
    () => window.__mir2?.scene() === 'play' && window.__mir2.bag().length === 4 && window.__mir2.status() !== null,
  );
}

async function hookPlayer(request: APIRequestContext, data: object): Promise<void> {
  const r = await request.post(`${HOOKS}/player`, { data });
  expect(r.status()).toBe(200);
}

async function spawn(
  request: APIRequestContext,
  player: string,
  monster: string,
  dx: number,
  dy: number,
  extra: object = {},
): Promise<number> {
  const r = await request.post(`${HOOKS}/spawn`, { data: { player, monster, dx, dy, ...extra } });
  expect(r.status()).toBe(200);
  return ((await r.json()) as { id: number }).id;
}

/** Page point of a game pixel (800 x 600). */
async function gamePoint(page: Page, gx: number, gy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + gx * k, y: box.y + gy * k };
}

/** Page point that picks cell (self + dx, self + dy) while standing. */
function cellPoint(page: Page, dx: number, dy: number): Promise<{ x: number; y: number }> {
  return gamePoint(page, 412 + 48 * dx, 224 + 32 * dy);
}

/** Centre of a visible UI control (window.__mir2.uiRect). */
async function uiPoint(page: Page, name: string): Promise<{ x: number; y: number }> {
  await page.waitForFunction((n) => window.__mir2!.uiRect(n) !== null, name);
  const r = (await page.evaluate((n) => window.__mir2!.uiRect(n), name))!;
  return gamePoint(page, r.x + r.w / 2, r.y + r.h / 2);
}

async function clickUi(page: Page, name: string): Promise<void> {
  const pt = await uiPoint(page, name);
  await page.mouse.click(pt.x, pt.y);
}

async function bagSlotOf(page: Page, name: string): Promise<number> {
  await page.waitForFunction((n) => window.__mir2!.bag().some((b) => b.name === n), name);
  return page.evaluate((n) => window.__mir2!.bag().find((b) => b.name === n)!.slot, name);
}

async function walkTo(page: Page, targetX: number, targetY: number): Promise<void> {
  const startMap = await page.evaluate(() => window.__mir2!.map());
  for (let step = 0; step < 30; step++) {
    await page.waitForFunction(() => window.__mir2!.self()?.action === 'stand');
    const state = await page.evaluate(() => ({
      map: window.__mir2!.map(),
      self: window.__mir2!.self()!,
    }));
    if (state.map !== startMap) return;
    if (state.self.x === targetX && state.self.y === targetY) return;
    const dx = Math.sign(targetX - state.self.x);
    const dy = Math.sign(targetY - state.self.y);
    const pt = await cellPoint(page, dx, dy);
    await page.mouse.click(pt.x, pt.y);
    await page
      .waitForFunction(
        ([m, x, y]) => {
          const curMap = window.__mir2!.map();
          const s = window.__mir2!.self();
          return curMap !== m || (!!s && s.action === 'stand' && (s.x !== x || s.y !== y));
        },
        [startMap, state.self.x, state.self.y] as const,
        { timeout: 2_000 },
      )
      .catch(() => {});
  }
  const finalState = await page.evaluate(() => ({
    map: window.__mir2!.map(),
    self: window.__mir2!.self()!,
  }));
  if (finalState.map === startMap) {
    expect([finalState.self.x, finalState.self.y]).toEqual([targetX, targetY]);
  }
}

async function clickNpc(page: Page, npcName: string): Promise<void> {
  await page.waitForFunction(
    ([n, race]) => {
      const a = window.__mir2!.actors().find((x) => x.name === n && x.race === race);
      return !!a && window.__mir2!.screenRect(a.id) !== null;
    },
    [npcName, RCC_MERCHANT] as const,
    { timeout: 10_000 },
  );
  const rect = await page.evaluate(
    ([n, race]) => {
      const a = window.__mir2!.actors().find((x) => x.name === n && x.race === race)!;
      return window.__mir2!.screenRect(a.id)!;
    },
    [npcName, RCC_MERCHANT] as const,
  );
  const gx = Math.max(rect.x + 2, Math.min(rect.x + rect.w - 2, Math.max(8, Math.min(792, rect.x + rect.w / 2))));
  const gy = Math.max(rect.y + 2, Math.min(rect.y + rect.h - 2, Math.max(8, Math.min(340, rect.y + rect.h / 2))));
  const pt = await gamePoint(page, gx, gy);
  await page.mouse.click(pt.x, pt.y);
  await page.waitForFunction(
    (n) => window.__mir2!.windows()?.merchant === true && window.__mir2!.merchant()?.npcName === n,
    npcName,
    { timeout: 10_000 },
  );
}

async function closeMerchantAndBag(page: Page): Promise<void> {
  if (await page.evaluate(() => window.__mir2!.windows()?.merchant === true)) {
    await clickUi(page, 'merchant-close');
    await page.waitForFunction(() => !window.__mir2!.windows()?.merchant);
  }
  if (await page.evaluate(() => window.__mir2!.windows()?.bag === true)) {
    await page.keyboard.press('F9');
    await page.waitForFunction(() => !window.__mir2!.windows()?.bag);
  }
}

async function placeAndConfirmSell(page: Page, itemName: string): Promise<void> {
  await page.waitForFunction(() => {
    const w = window.__mir2!.windows();
    return !!w && w.sell && w.bag;
  });
  const slot = await bagSlotOf(page, itemName);
  await clickUi(page, `bag-slot-${slot}`);
  await page.waitForFunction((n) => window.__mir2!.moving() === n, itemName);
  await clickUi(page, 'sell-spot');
  await page.waitForFunction(() => window.__mir2!.moving() === null);
  await page.waitForTimeout(150);
  await clickUi(page, 'sell-ok');
}

test('town NPC shops: buy weapon detail, sell item, normal repair, and StdMode 31 potion bundle unbind', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Shop${tag}`;
  await enterGame(page, `s1${tag}`, name, '0');

  await hookPlayer(request, { player: name, gold: 50_000 });
  await page.waitForFunction(() => window.__mir2!.status()?.gold === 50_000);

  // Verify nearby town NPCs render with race 50 and valid screenRects.
  for (const npcName of ['铁匠铺老板', '边界村小店老板']) {
    await page.waitForFunction(
      ([n, race]) => {
        const a = window.__mir2!.actors().find((x) => x.name === n && x.race === race);
        return !!a && window.__mir2!.screenRect(a.id) !== null;
      },
      [npcName, RCC_MERCHANT] as const,
      { timeout: 10_000 },
    );
  }

  // Walk close to 铁匠铺老板 (297, 612), open bag at x = 0, then click NPC and verify bag shifts to x = 475.
  await walkTo(page, 295, 615);
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()?.bag === true);
  expect(await page.evaluate(() => window.__mir2!.uiRect('bag')?.x)).toBe(0);

  await clickNpc(page, '铁匠铺老板');
  await page.waitForFunction(() => window.__mir2!.uiRect('bag')?.x === 475);

  // Open @buy -> select 青铜剑 -> detail list -> select row 0 -> menu-buy.
  await clickUi(page, 'merchant-cmd-@buy');
  await page.waitForFunction(() => window.__mir2!.windows()?.menu === true && window.__mir2!.menuRows().length > 0);
  const bronzeGoodsIdx = await page.evaluate(() =>
    window.__mir2!.menuRows().findIndex((r) => r.name === '青铜剑' && r.subMenu),
  );
  expect(bronzeGoodsIdx).toBeGreaterThanOrEqual(0);
  await clickUi(page, `menu-row-${bronzeGoodsIdx}`);
  await clickUi(page, 'menu-buy');

  await page.waitForFunction(() => {
    const rows = window.__mir2!.menuRows();
    return rows.length > 0 && rows[0].name === '青铜剑' && !rows[0].subMenu;
  });
  await clickUi(page, 'menu-row-0');
  await clickUi(page, 'menu-buy');
  await page.waitForFunction(() => window.__mir2!.bag().some((b) => b.name === '青铜剑'));
  await page.waitForTimeout(200);
  await shot(page, 'm5-merchant-buy');

  // Return to @main from @buy, then open @sell -> sell starter 木剑.
  await clickUi(page, 'merchant-cmd-@main');
  await clickUi(page, 'merchant-cmd-@sell');
  const goldBeforeSell = await page.evaluate(() => window.__mir2!.status()!.gold);
  await placeAndConfirmSell(page, '木剑');
  await page.waitForFunction(
    (g) => !window.__mir2!.bag().some((b) => b.name === '木剑') && window.__mir2!.status()!.gold > (g as number),
    goldBeforeSell,
  );
  await clickUi(page, 'sell-close');
  await page.waitForFunction(() => !window.__mir2!.windows()?.sell);

  // Damage 青铜剑 dura to 2000, open @repair, repair it, verify dura restored & [~@repair] text shown.
  await hookPlayer(request, { player: name, bagDura: { name: '青铜剑', dura: 2000 } });
  await page.waitForFunction(() => window.__mir2!.bag().find((b) => b.name === '青铜剑')?.dura === 2000);

  await clickUi(page, 'merchant-cmd-@main');
  await clickUi(page, 'merchant-cmd-@repair');
  await placeAndConfirmSell(page, '青铜剑');
  await page.waitForFunction(() => {
    const sword = window.__mir2!.bag().find((b) => b.name === '青铜剑');
    return !!sword && sword.dura > 2000 && sword.dura === sword.duraMax;
  });
  await page.waitForFunction(() => window.__mir2!.merchant()?.text.includes('看起来修好了') === true);
  await page.waitForTimeout(200);
  await shot(page, 'm5-repair');

  // Close blacksmith, visit 边界村小店老板 (291, 610), buy 金创药(小)包, close dialogs, unbind in bag.
  await closeMerchantAndBag(page);
  await walkTo(page, 291, 613);
  await clickNpc(page, '边界村小店老板');
  await clickUi(page, 'merchant-cmd-@buy');
  await page.waitForFunction(() => window.__mir2!.menuRows().some((r) => r.name === '金创药(小)包'));
  const bundleIdx = await page.evaluate(() => window.__mir2!.menuRows().findIndex((r) => r.name === '金创药(小)包'));
  await clickUi(page, `menu-row-${bundleIdx}`);
  await clickUi(page, 'menu-buy');
  await page.waitForFunction(() => window.__mir2!.bag().some((b) => b.name === '金创药(小)包'));

  await closeMerchantAndBag(page);
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()?.bag === true && window.__mir2!.uiRect('bag')?.x === 0);
  const potionCountBefore = await page.evaluate(
    () => window.__mir2!.bag().filter((b) => b.name === '金创药(小量)').length,
  );
  const bundleSlot = await bagSlotOf(page, '金创药(小)包');
  const bundlePt = await uiPoint(page, `bag-slot-${bundleSlot}`);
  await page.mouse.dblclick(bundlePt.x, bundlePt.y);

  await page.waitForFunction(
    (before) =>
      !window.__mir2!.bag().some((b) => b.name === '金创药(小)包') &&
      window.__mir2!.bag().filter((b) => b.name === '金创药(小量)').length === (before as number) + 6,
    potionCountBefore,
  );

  expect(errors).toEqual([]);
});

test('indoor map gates & storage: bookstore 0132 (80% price) and warehouse 0140', async ({ page, request }) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Gate${tag}`;
  await enterGame(page, `g2${tag}`, name, '0');

  await hookPlayer(request, { player: name, gold: 10_000, move: { map: '0', x: 283, y: 636 } });
  await page.waitForFunction(() => {
    const s = window.__mir2!.self();
    return window.__mir2!.status()?.gold === 10_000 && !!s && s.x === 283 && s.y === 636;
  });
  const bagNamesBefore = await page.evaluate(() => window.__mir2!.bag().map((b) => b.name));

  // Step North onto bookstore gate (283, 635) -> map 0132 with gold & bag intact.
  const gateBookPt = await cellPoint(page, 0, -1);
  await page.mouse.click(gateBookPt.x, gateBookPt.y);
  await page.waitForFunction(() => window.__mir2!.map() === '0132', null, { timeout: 10_000 });
  expect(await page.evaluate(() => window.__mir2!.status()?.gold)).toBe(10_000);
  expect(await page.evaluate(() => window.__mir2!.bag().map((b) => b.name))).toEqual(bagNamesBefore);

  // Walk inside 0132 (avoiding exit gates at 14,16 / 15,15 / 16,14) to see 朴家书屋老板 (5, 18).
  await walkTo(page, 13, 14);
  await walkTo(page, 12, 15);
  await walkTo(page, 10, 15);
  await clickNpc(page, '朴家书屋老板');
  await clickUi(page, 'merchant-cmd-@buy');
  await page.waitForFunction(() => window.__mir2!.menuRows().some((r) => r.name === '基本剑术'));

  // Bookstore has %80 rate: Price 500 -> refillBasePrice 550 -> 80% = 440 金币.
  const bookRow = await page.evaluate(() => window.__mir2!.menuRows().find((r) => r.name === '基本剑术')!);
  expect(bookRow.priceText).toBe('440 金币');
  await clickUi(page, `menu-row-${bookRow.index}`);
  await clickUi(page, 'menu-buy');
  await page.waitForFunction(
    () => window.__mir2!.bag().some((b) => b.name === '基本剑术') && window.__mir2!.status()?.gold === 10_000 - 440,
  );
  await closeMerchantAndBag(page);

  // Walk back onto return gate (15, 15) -> map 0.
  await walkTo(page, 12, 15);
  await walkTo(page, 15, 15);
  await page.waitForFunction(() => window.__mir2!.map() === '0', null, { timeout: 10_000 });

  // Move beside storage gate (307, 627) and step North-East onto it -> map 0140.
  await hookPlayer(request, { player: name, move: { map: '0', x: 306, y: 628 } });
  await page.waitForFunction(() => {
    const s = window.__mir2!.self();
    return !!s && s.x === 306 && s.y === 628;
  });
  const gateStorePt = await cellPoint(page, 1, -1);
  await page.mouse.click(gateStorePt.x, gateStorePt.y);
  await page.waitForFunction(() => window.__mir2!.map() === '0140', null, { timeout: 10_000 });

  await clickNpc(page, '仓库保管员');
  await clickUi(page, 'merchant-cmd-@storage');
  await placeAndConfirmSell(page, '基本剑术');
  await page.waitForFunction(() => !window.__mir2!.bag().some((b) => b.name === '基本剑术'));
  await page.waitForTimeout(200);
  await shot(page, 'm5-indoor-0140');

  // Return to @main from @storage, then retrieve 基本剑术 via @getback.
  await clickUi(page, 'merchant-cmd-@main');
  await clickUi(page, 'merchant-cmd-@getback');
  await page.waitForFunction(() => window.__mir2!.menuRows().some((r) => r.name === '基本剑术'));
  const storedIdx = await page.evaluate(() => window.__mir2!.menuRows().findIndex((r) => r.name === '基本剑术'));
  await clickUi(page, `menu-row-${storedIdx}`);
  await clickUi(page, 'menu-buy');
  await page.waitForFunction(
    () =>
      window.__mir2!.bag().some((b) => b.name === '基本剑术') &&
      !window.__mir2!.menuRows().some((r) => r.name === '基本剑术'),
  );

  expect(errors).toEqual([]);
});

test('chat, speech bubbles, whisper, and group kill shared XP', async ({ browser, request }) => {
  test.setTimeout(120_000);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const charA = `ChatA${tag}`;
  const charB = `ChatB${tag}`;

  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const pageA = await ctxA.newPage();
  const pageB = await ctxB.newPage();
  const errorsA = watchErrors(pageA);
  const errorsB = watchErrors(pageB);

  try {
    await enterGame(pageA, `ca${tag}`, charA, '0');
    await enterGame(pageB, `cb${tag}`, charB, '0');

    // Wait until both players see each other in view.
    await pageA.waitForFunction((n) => window.__mir2!.actors().some((a) => a.name === n), charB, { timeout: 10_000 });
    await pageB.waitForFunction((n) => window.__mir2!.actors().some((a) => a.name === n), charA, { timeout: 10_000 });

    // Local chat + speech bubble.
    await pageA.keyboard.press('Enter');
    await pageA.locator('#chat-input').waitFor({ state: 'visible' });
    await pageA.keyboard.type('hello mir2 town');
    await pageA.keyboard.press('Enter');

    const hearLine = `${charA}:hello mir2 town`;
    await pageA.waitForFunction((l) => window.__mir2!.chat().includes(l as string), hearLine);
    await pageB.waitForFunction((l) => window.__mir2!.chat().includes(l as string), hearLine);
    await pageA.waitForFunction(
      ([n, l]) => window.__mir2!.bubbles().some((b) => b.name === n && b.text === l),
      [charA, hearLine] as const,
    );
    await pageA.waitForTimeout(200);
    await shot(pageA, 'm5-chat-bubble');

    // Whisper /CharB secret -> CharB receives CharA=> secret, CharA echoes => CharB secret.
    await pageA.keyboard.press('Enter');
    await pageA.locator('#chat-input').waitFor({ state: 'visible' });
    await pageA.keyboard.type(`/${charB} secret`);
    await pageA.keyboard.press('Enter');

    await pageB.waitForFunction((l) => window.__mir2!.chat().includes(l as string), `${charA}=> secret`);
    await pageA.waitForFunction((l) => window.__mir2!.chat().includes(l as string), `=> ${charB} secret`);

    // Group: CharB enables allow-group, CharA creates group with CharB.
    await pageB.keyboard.press('s');
    await pageB.waitForFunction(() => window.__mir2!.windows()?.group === true);
    await clickUi(pageB, 'group-allow');
    await pageB.waitForFunction(() => window.__mir2!.group()?.allow === true);

    await pageA.keyboard.press('s');
    await pageA.waitForFunction(() => window.__mir2!.windows()?.group === true);
    await clickUi(pageA, 'group-create');
    await pageA.locator('#dlg-input').waitFor({ state: 'visible' });
    await pageA.fill('#dlg-input', charB);
    await pageA.click('#dlg-ok');

    await pageA.waitForFunction(
      ([a, b]) => {
        const m = window.__mir2!.group()?.members ?? [];
        return m.length === 2 && m[0] === a && m[1] === b;
      },
      [charA, charB] as const,
    );
    await pageB.waitForFunction(
      ([a, b]) => {
        const m = window.__mir2!.group()?.members ?? [];
        return m.length === 2 && m[0] === a && m[1] === b;
      },
      [charA, charB] as const,
    );
    await pageA.waitForTimeout(200);
    await shot(pageA, 'm5-group-dlg');

    // Wait past the 3s anti-flood window after normal say + whisper before group chat.
    await pageA.waitForTimeout(3_100);

    // Group chat !!party msg.
    await pageA.keyboard.press('Enter');
    await pageA.locator('#chat-input').waitFor({ state: 'visible' });
    await pageA.keyboard.type('!!party msg');
    await pageA.keyboard.press('Enter');
    const partyLine = `#${charA}: party msg`;
    await pageA.waitForFunction((l) => window.__mir2!.chat().includes(l as string), partyLine);
    await pageB.waitForFunction((l) => window.__mir2!.chat().includes(l as string), partyLine);

    // Close group dialog on pageA so it doesn't cover the deer beside CharA.
    await clickUi(pageA, 'group-close');
    await pageA.waitForFunction(() => !window.__mir2!.windows()?.group);

    // Spawn a 鹿 (hp: 3) beside CharA and kill it while CharB stands in range -> both gain EXP.
    const expA0 = await pageA.evaluate(() => window.__mir2!.status()!.exp);
    const expB0 = await pageB.evaluate(() => window.__mir2!.status()!.exp);
    const deerId = await spawn(request, charA, '鹿', 1, 0, { hp: 3 });
    await pageA.waitForFunction((id) => window.__mir2!.screenRect(id) !== null, deerId, { timeout: 10_000 });

    for (let attempt = 0; attempt < 15; attempt++) {
      const dead = await pageA.evaluate((id) => window.__mir2!.actors().find((a) => a.id === id)?.dead === true, deerId);
      if (dead) break;
      const rect = await pageA.evaluate((id) => window.__mir2!.screenRect(id), deerId);
      if (rect) {
        const pt = await gamePoint(pageA, rect.x + rect.w / 2, rect.y + rect.h / 2);
        await pageA.mouse.click(pt.x, pt.y);
      }
      await pageA
        .waitForFunction(
          (id) => window.__mir2!.actors().find((a) => a.id === id)?.dead === true,
          deerId,
          { timeout: 1_500 },
        )
        .catch(() => {});
    }

    await pageA.waitForFunction((id) => window.__mir2!.actors().find((a) => a.id === id)?.dead === true, deerId);
    await pageA.waitForFunction((e0) => window.__mir2!.status()!.exp > (e0 as number), expA0);
    await pageB.waitForFunction((e0) => window.__mir2!.status()!.exp > (e0 as number), expB0);

    expect(errorsA).toEqual([]);
    expect(errorsB).toEqual([]);
  } finally {
    await ctxA.close();
    await ctxB.close();
  }
});
