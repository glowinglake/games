// M6 done-when (spec section 10): Guilds (King NPC creation, member invite, notice edit, !~ guild chat),
// face-to-face Trade, AttackMode & SafeZone & PK name colors, MiniMap, D401 Mining, and Sabuk Castle Siege.
// Screenshots go to /tmp/mir2-m6-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame as enterIntro } from './intro';
import { E2E_API_PORT } from './ports';

const SHOTS = '/tmp/mir2-m6-shots';
const HOOKS = `http://localhost:${E2E_API_PORT}/test`;

const RCC_MERCHANT = 50;
const NAME_COLOR_PK2 = 0xf9;
const AREA_SAFE = 2;
const AREA_FREEPK = 4;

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

async function hookSiege(request: APIRequestContext, data: object): Promise<void> {
  const r = await request.post(`${HOOKS}/siege`, { data });
  expect(r.status()).toBe(200);
}

async function gamePoint(page: Page, gx: number, gy: number): Promise<{ x: number; y: number }> {
  const box = (await page.locator('#stage canvas').boundingBox())!;
  const k = box.width / 800;
  return { x: box.x + gx * k, y: box.y + gy * k };
}

function cellPoint(page: Page, dx: number, dy: number): Promise<{ x: number; y: number }> {
  return gamePoint(page, 412 + 48 * dx, 224 + 32 * dy);
}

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

async function equipFromBag(page: Page, itemName: string): Promise<void> {
  if (!(await page.evaluate(() => window.__mir2!.windows()?.bag === true))) {
    await page.keyboard.press('F9');
    await page.waitForFunction(() => window.__mir2!.windows()?.bag === true);
  }
  const slot = await bagSlotOf(page, itemName);
  const pt = await uiPoint(page, `bag-slot-${slot}`);
  await page.mouse.dblclick(pt.x, pt.y);
  await page.waitForFunction((n) => window.__mir2!.useItems().includes(n), itemName, { timeout: 10_000 });
  if (await page.evaluate(() => window.__mir2!.windows()?.bag === true)) {
    await page.keyboard.press('F9');
    await page.waitForFunction(() => !window.__mir2!.windows()?.bag);
  }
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

async function clickMerchantCmd(page: Page, cmd: string): Promise<void> {
  await page.waitForFunction(
    (c) => !!window.__mir2!.merchant()?.links.some((l) => l.cmd === c),
    cmd,
    { timeout: 10_000 },
  );
  const linkName = await page.evaluate(
    (c) => window.__mir2!.merchant()!.links.find((l) => l.cmd === c)!.name,
    cmd,
  );
  await clickUi(page, linkName);
}

async function sendChat(page: Page, text: string): Promise<void> {
  await page.keyboard.press('Enter');
  await page.locator('#chat-input').waitFor({ state: 'visible' });
  await page.fill('#chat-input', text);
  await page.keyboard.press('Enter');
}

test('guilds and face-to-face trade: create guild at King (0122), edit notice, invite member, !~ guild chat, and atomic item+gold trade', async ({
  browser,
  request,
}) => {
  test.setTimeout(120_000);
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const chiefPage = await ctxA.newPage();
  const traderPage = await ctxB.newPage();
  const errA = watchErrors(chiefPage);
  const errB = watchErrors(traderPage);

  try {
    const tag = String(Date.now() % 10_000).padStart(4, '0');
    const chiefName = `C${tag}`;
    const traderName = `T${tag}`;
    const guildName = `霸主${tag}`;

    await enterGame(chiefPage, `m6a${tag}`, chiefName, '0');
    await enterGame(traderPage, `m6b${tag}`, traderName, '0');

    // Move Chief to King palace 0122 with 1.5M gold + 沃玛号角 + 修罗, create guild via King NPC.
    await hookPlayer(request, {
      player: chiefName,
      gold: 1_500_000,
      give: ['沃玛号角', '修罗'],
      move: { map: '0122', x: 27, y: 32 },
    });
    await chiefPage.waitForFunction(() => window.__mir2!.map() === '0122');

    await clickNpc(chiefPage, '国王');
    await clickMerchantCmd(chiefPage, '@@buildguildnow');
    await chiefPage.locator('#dlg-input').waitFor({ state: 'visible' });
    await chiefPage.fill('#dlg-input', guildName);
    await chiefPage.click('#dlg-ok');

    await chiefPage.waitForFunction(
      (gn) => !!window.__mir2!.self()?.name.includes(gn),
      guildName,
      { timeout: 10_000 },
    );
    if (await chiefPage.evaluate(() => window.__mir2!.windows()?.merchant === true)) {
      await clickUi(chiefPage, 'merchant-close');
      await chiefPage.waitForFunction(() => !window.__mir2!.windows()?.merchant);
    }

    // Open Guild dialog (G), edit notice, invite Trader, verify member list and !~ guild chat.
    await chiefPage.keyboard.press('g');
    await chiefPage.waitForFunction(
      () => window.__mir2!.windows()?.guild === true && window.__mir2!.guild()?.isMaster === true,
      { timeout: 10_000 },
    );

    await clickUi(chiefPage, 'guild-edit-notice');
    await chiefPage.locator('#guild-memo').waitFor({ state: 'visible' });
    await chiefPage.fill('#guild-memo', '今晚八点攻打沙巴克');
    await chiefPage.click('#dlg-ok');
    await chiefPage.waitForFunction(() =>
      window.__mir2!.guild()?.notices.some((n) => n.includes('今晚八点攻打沙巴克')),
    );

    await hookPlayer(request, {
      player: traderName,
      allowGuild: true,
      gold: 50_000,
      move: { map: '0122', x: 27, y: 33 },
    });
    await traderPage.waitForFunction(() => {
      const s = window.__mir2!.self();
      return window.__mir2!.map() === '0122' && s?.x === 27 && s?.y === 33;
    });
    await clickUi(chiefPage, 'guild-add-mem');
    await chiefPage.locator('#dlg-input').waitFor({ state: 'visible' });
    await chiefPage.fill('#dlg-input', traderName);
    await chiefPage.click('#dlg-ok');

    await clickUi(chiefPage, 'guild-list');
    await chiefPage.waitForFunction(
      (tn) => !!window.__mir2!.guild()?.lines.some((l) => l.includes(tn)),
      traderName,
      { timeout: 10_000 },
    );

    await clickUi(chiefPage, 'guild-chat');
    await sendChat(chiefPage, '!~兄弟们集合');
    await chiefPage.waitForFunction(() => window.__mir2!.chat().some((c) => c.includes('兄弟们集合')));
    await traderPage.waitForFunction(() => window.__mir2!.chat().some((c) => c.includes('兄弟们集合')));
    await shot(chiefPage, '01-guild-dialog');

    await clickUi(chiefPage, 'guild-close');
    await chiefPage.waitForFunction(() => !window.__mir2!.windows()?.guild);

    // Move Chief & Trader face-to-face on map 0 and complete atomic trade.
    await hookPlayer(request, { player: chiefName, move: { map: '0', x: 300, y: 600 } });
    await hookPlayer(request, { player: traderName, move: { map: '0', x: 300, y: 601 } });
    await chiefPage.waitForFunction(() => {
      const s = window.__mir2!.self();
      return window.__mir2!.map() === '0' && s?.x === 300 && s?.y === 600 && window.__mir2!.actors().length >= 1;
    });
    await traderPage.waitForFunction(() => {
      const s = window.__mir2!.self();
      return window.__mir2!.map() === '0' && s?.x === 300 && s?.y === 601 && window.__mir2!.actors().length >= 1;
    });

    const chiefSouth = await cellPoint(chiefPage, 0, 1);
    await chiefPage.mouse.click(chiefSouth.x, chiefSouth.y, { button: 'right' });
    await chiefPage.waitForFunction(() => window.__mir2!.self()?.dir === 4 && window.__mir2!.self()?.action === 'stand');

    const traderNorth = await cellPoint(traderPage, 0, -1);
    await traderPage.mouse.click(traderNorth.x, traderNorth.y, { button: 'right' });
    await traderPage.waitForFunction(() => window.__mir2!.self()?.dir === 0 && window.__mir2!.self()?.action === 'stand');

    const chiefGoldBefore = (await chiefPage.evaluate(() => window.__mir2!.status()!.gold));
    await chiefPage.keyboard.press('w');
    await chiefPage.waitForFunction(() => window.__mir2!.windows()?.deal === true, { timeout: 10_000 });
    await traderPage.waitForFunction(() => window.__mir2!.windows()?.deal === true, { timeout: 10_000 });

    const axeSlot = await bagSlotOf(chiefPage, '修罗');
    await clickUi(chiefPage, `bag-slot-${axeSlot}`);
    await chiefPage.waitForFunction(() => window.__mir2!.moving() === '修罗');
    await clickUi(chiefPage, 'deal-slot-0');
    await chiefPage.waitForFunction(() => window.__mir2!.deal()?.myItems.includes('修罗'));
    await traderPage.waitForFunction(() => window.__mir2!.deal()?.remoteItems.includes('修罗'));

    await clickUi(traderPage, 'deal-gold');
    await traderPage.locator('#dlg-input').waitFor({ state: 'visible' });
    await traderPage.fill('#dlg-input', '12345');
    await traderPage.click('#dlg-ok');
    await traderPage.waitForFunction(() => window.__mir2!.deal()?.myGold === 12345);
    await chiefPage.waitForFunction(() => window.__mir2!.deal()?.remoteGold === 12345);
    await shot(chiefPage, '02-deal-trade');

    // Wait > DEAL_OK_DELAY_MS (1000 ms) anti-scam delay before both sides click OK.
    await chiefPage.waitForTimeout(1150);
    await clickUi(chiefPage, 'deal-ok');
    await clickUi(traderPage, 'deal-ok');

    await chiefPage.waitForFunction(() => !window.__mir2!.windows()?.deal, { timeout: 10_000 });
    await traderPage.waitForFunction(() => !window.__mir2!.windows()?.deal, { timeout: 10_000 });

    await traderPage.waitForFunction(() => window.__mir2!.bag().some((b) => b.name === '修罗'));
    await chiefPage.waitForFunction(
      (before) => window.__mir2!.status()?.gold === before + 12345,
      chiefGoldBefore,
    );

    expect(errA).toEqual([]);
    expect(errB).toEqual([]);
  } finally {
    await ctxA.close();
    await ctxB.close();
  }
});

test('safe zone, minimap, attack mode cycling, and PK red name', async ({
  browser,
  request,
}) => {
  test.setTimeout(120_000);
  const ctxA = await browser.newContext();
  const ctxB = await browser.newContext();
  const killerPage = await ctxA.newPage();
  const victimPage = await ctxB.newPage();
  const errA = watchErrors(killerPage);
  const errB = watchErrors(victimPage);

  try {
    const tag = String(Date.now() % 10_000).padStart(4, '0');
    const killerName = `K${tag}`;
    const victimName = `V${tag}`;

    await enterGame(killerPage, `m6k${tag}`, killerName, '0');
    await enterGame(victimPage, `m6v${tag}`, victimName, '0');

    // Mengzhong safe zone (areaState & 2), minimap cycle (M -> mode 1 -> mode 2), and Ctrl+H attack mode cycle.
    await hookPlayer(request, { player: killerName, move: { map: '3', x: 330, y: 330 } });
    await killerPage.waitForFunction(
      (flag) => window.__mir2!.map() === '3' && (window.__mir2!.areaState() & flag) !== 0,
      AREA_SAFE,
      { timeout: 10_000 },
    );

    await killerPage.keyboard.press('m');
    await killerPage.waitForFunction(
      () => window.__mir2!.miniMap()?.visible === true && window.__mir2!.miniMap()?.mode === 1,
      { timeout: 10_000 },
    );
    await killerPage.keyboard.press('m');
    await killerPage.waitForFunction(() => window.__mir2!.miniMap()?.mode === 2);

    await killerPage.keyboard.press('Control+h');
    await killerPage.waitForFunction(() => window.__mir2!.attackMode() === '[攻击模式: 和平攻击]');
    for (let i = 0; i < 4; i++) await killerPage.keyboard.press('Control+h');
    await killerPage.waitForFunction(() => window.__mir2!.attackMode() === '[攻击模式: 全体攻击]');
    await shot(killerPage, '03-mengzhong-minimap');

    // Close minimap before PK test.
    await killerPage.keyboard.press('m');
    await killerPage.waitForFunction(() => window.__mir2!.miniMap()?.visible === false);

    // PK murder outside safe zone: pkPoint starts 100, slaying Victim increases PK >= 200 -> red name (0xf9 = 249).
    await hookPlayer(request, {
      player: killerName,
      level: 35,
      hp: 500,
      pkPoint: 100,
      give: ['裁决之杖'],
      move: { map: '0', x: 305, y: 600 },
    });
    await killerPage.waitForFunction(() => window.__mir2!.map() === '0');
    await equipFromBag(killerPage, '裁决之杖');

    await hookPlayer(request, {
      player: victimName,
      level: 15,
      hp: 15,
      move: { map: '0', x: 305, y: 601 },
    });
    await victimPage.waitForFunction(() => window.__mir2!.map() === '0' && window.__mir2!.self()?.y === 601);
    await killerPage.waitForFunction(
      (vn) => window.__mir2!.actors().some((a) => a.name === vn && !a.dead),
      victimName,
      { timeout: 10_000 },
    );

    // Wait out MAP_MOVE_PROTECT_MS (3000 ms) by swinging Shift+click until Victim falls.
    for (let i = 0; i < 12; i++) {
      if (await victimPage.evaluate(() => window.__mir2!.self()?.dead === true)) break;
      await killerPage.waitForFunction(() => window.__mir2!.self()?.action === 'stand');
      const pt = await cellPoint(killerPage, 0, 1);
      await killerPage.keyboard.down('Shift');
      await killerPage.mouse.click(pt.x, pt.y);
      await killerPage.keyboard.up('Shift');
      await killerPage.waitForTimeout(1150);
    }

    await victimPage.waitForFunction(() => window.__mir2!.self()?.dead === true, { timeout: 10_000 });
    await killerPage.waitForFunction(
      (c) => window.__mir2!.self()?.nameColor === c && window.__mir2!.chat().some((l) => l.includes('你犯了谋杀罪')),
      NAME_COLOR_PK2,
      { timeout: 10_000 },
    );

    expect(errA).toEqual([]);
    expect(errB).toEqual([]);
  } finally {
    await ctxA.close();
    await ctxB.close();
  }
});

test('D401 pickaxe mining spawns stone pile event and yields ore in bag', async ({ page, request }) => {
  const errors = watchErrors(page);
  const tag = String(Date.now() % 10_000).padStart(4, '0');
  const minerName = `M${tag}`;

  await enterGame(page, `m6m${tag}`, minerName, '0');
  await hookPlayer(request, {
    player: minerName,
    level: 35,
    hp: 500,
    give: ['鹤嘴锄'],
    move: { map: 'D401', x: 18, y: 26 },
    luckyMiner: true, // ore is a 1/48 chance per strike; the rates have unit tests
  });
  await page.waitForFunction(() => window.__mir2!.map() === 'D401');
  await equipFromBag(page, '鹤嘴锄');

  // Four blocked rock cells adjacent to D401 (18, 26); rotate so no single vein depletion can stall.
  const rocks: readonly [number, number][] = [[1, 0], [1, 1], [0, 1], [-1, 1]];
  for (let i = 0; i < 20; i++) {
    if (await page.evaluate(() => window.__mir2!.bag().some((b) => b.name.includes('矿')))) break;
    const [dx, dy] = rocks[i % rocks.length]!;
    const rock = await cellPoint(page, dx, dy);
    await page.mouse.click(rock.x, rock.y);
    await page.waitForTimeout(690);
  }

  await page.waitForFunction(
    () => window.__mir2!.events().length > 0 && window.__mir2!.bag().some((b) => b.name.includes('矿')),
    { timeout: 10_000 },
  );
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()?.bag === true);
  await shot(page, '04-mining-d401');

  expect(errors).toEqual([]);
});

test('Sabuk Castle siege: gate & wall rendering, gate breach, dynamic walkGrid, and 0150 palace capture', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 10_000).padStart(4, '0');
  const atkName = `A${tag}`;
  const atkGuild = `攻城${tag}`;
  const defGuild = `守城${tag}`;

  await enterGame(page, `m6s${tag}`, atkName, '0');
  await hookPlayer(request, {
    player: atkName,
    level: 40,
    hp: 800,
    buildGuild: atkGuild,
    give: ['屠龙'],
  });
  await equipFromBag(page, '屠龙');

  await hookSiege(request, { action: 'setOwner', guild: defGuild });
  await hookSiege(request, { action: 'start', guild: atkGuild, captureDelayMs: 0 });
  // The castle state is saved: an earlier run leaves the gate broken. Start from a whole gate (setDoorHp clamps to max).
  await hookSiege(request, { action: 'setDoorHp', hp: 1_000_000 });

  await hookPlayer(request, { player: atkName, move: { map: '3', x: 672, y: 332 } });
  await page.waitForFunction(
    (flag) =>
      window.__mir2!.map() === '3' &&
      (window.__mir2!.areaState() & flag) !== 0 &&
      window.__mir2!.actors().some((a) => a.race === 99 && !a.dead),
    AREA_FREEPK,
    { timeout: 10_000 },
  );
  await shot(page, '05-sabuk-gate');

  // Step adjacent to (672, 331) while SabukDoor still shows stage-0 sprite, then lower HP to 1 and breach via Shift+click.
  await walkTo(page, 672, 331);
  await hookSiege(request, { action: 'setDoorHp', hp: 1 });
  // Wait for SM_ALIVE (hp 1): before it arrives, the client can still show an old state of the gate.
  await page.waitForFunction(() => window.__mir2!.actors().some((a) => a.race === 99 && a.x === 672 && a.y === 330 && !a.dead), null, { timeout: 5_000 });
  const pt = await cellPoint(page, 0, -1);
  for (let i = 0; i < 40; i++) {
    const door = await page.evaluate(() => window.__mir2!.actors().find((a) => a.race === 99 && a.x === 672 && a.y === 330));
    if (door?.dead) break;
    // Natural HP fill (maxHp / 75 + 1 every 9 s) can lift the gate above 1 HP before a hit lands: set it back.
    // SM_ALIVE carries no HP, so the shown HP can be old; a reset on a live gate does no harm.
    if (door && door.hp > 1) await hookSiege(request, { action: 'setDoorHp', hp: 1 });
    await page.keyboard.down('Shift');
    await page.mouse.click(pt.x, pt.y);
    await page.keyboard.up('Shift');
    await page.waitForTimeout(700);
  }
  await page.waitForFunction(() => window.__mir2!.actors().find((a) => a.race === 99 && a.x === 672 && a.y === 330)?.dead === true, null, { timeout: 10_000 });

  // Dynamic WalkGrid unblocks (672, 330) when SabukDoor is broken.
  await walkTo(page, 672, 330);
  expect(await page.evaluate(() => [window.__mir2!.self()?.x, window.__mir2!.self()?.y])).toEqual([672, 330]);

  // Enter Sabuk Palace 0150 (no defenders present) and capture castle ownership.
  await hookPlayer(request, { player: atkName, move: { map: '0150', x: 12, y: 16 } });
  await page.waitForFunction(
    (g) =>
      window.__mir2!.map() === '0150' &&
      window.__mir2!.self()?.name.includes(`(沙巴克)${g}`) === true &&
      window.__mir2!.chat().some((c) => c.includes('沙巴克') && c.includes(g)),
    atkGuild,
    { timeout: 15_000 },
  );

  await walkTo(page, 9, 16);
  await clickNpc(page, '沙巴克城堡官员');
  await shot(page, '06-sabuk-palace-captured');

  expect(errors).toEqual([]);
});
