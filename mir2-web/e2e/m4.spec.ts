// M4 done-when: all three classes learn skills from books, bind hotkeys in DStateWin page 3 + DKeySelDlg, and fight
// with effects, ground events, summons, status visuals and Web Audio sounds:
// 1) Wizard: Fireball (bolt + XP + skill train + 10010 sound), Fire Wall (5 ET_FIRE events), Magic Shield (CS_BUBBLE).
// 2) Taoist: Summon Skeleton (amulet dura -> 9900, skeleton race 23 fights monster), Poisoning (CS_GREEN_POISON), Hide (CS_HIDE).
// 3) Warrior: Thrusting (CM_LONGHIT on an adjacent target with one behind it), Flaming Sword (fir flag armed, consumed on hit, sound 137).
// Screenshots go to /tmp/mir2-m4-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from '@playwright/test';
import './mir2Debug';
import { enterGame as enterIntro } from './intro';
import { E2E_API_PORT } from './ports';

const SHOTS = '/tmp/mir2-m4-shots';
const HOOKS = `http://localhost:${E2E_API_PORT}/test`;

const U_DRESS = 0;
const U_WEAPON = 1;
const U_ARMRINGL = 5;

const CS_GREEN_POISON = 0x80000000;
const CS_HIDE = 0x00800000;
const CS_BUBBLE = 0x00100000;
const ET_FIRE = 5;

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

async function enterGame(page: Page, account: string, charName: string, job: '0' | '1' | '2'): Promise<void> {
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

async function bagSlotOf(page: Page, name: string): Promise<number> {
  await page.waitForFunction((n) => window.__mir2!.bag().some((b) => b.name === n), name);
  return page.evaluate((n) => window.__mir2!.bag().find((b) => b.name === n)!.slot, name);
}

async function learnBook(page: Page, bookName: string): Promise<void> {
  const slot = await bagSlotOf(page, bookName);
  const p = await uiPoint(page, `bag-slot-${slot}`);
  await page.mouse.dblclick(p.x, p.y);
  await page.waitForFunction(
    (n) =>
      window.__mir2!.magics().some((m) => m.name === n) &&
      !window.__mir2!.bag().some((b) => b.name === n) &&
      window.__mir2!.moving() === null,
    bookName,
    { timeout: 10_000 },
  );
  await page.waitForTimeout(80);
}

async function wearFromBag(page: Page, itemName: string, useSlot: number): Promise<void> {
  const slot = await bagSlotOf(page, itemName);
  const p = await uiPoint(page, `bag-slot-${slot}`);
  await page.mouse.dblclick(p.x, p.y);
  await page.waitForFunction(
    ([s, n]) => window.__mir2!.useItems()[s as number] === n && window.__mir2!.moving() === null,
    [useSlot, itemName] as const,
    { timeout: 10_000 },
  );
}

async function bindMagicRow(page: Page, row: number, fNum: number, screenshotBeforeOk?: string): Promise<void> {
  const magBtn = await uiPoint(page, `state-mag-${row}`);
  await page.mouse.click(magBtn.x, magBtn.y);
  await page.waitForFunction(() => window.__mir2!.windows()!.keySel);

  const fBtn = await uiPoint(page, `keysel-f${fNum}`);
  await page.mouse.click(fBtn.x, fBtn.y);

  if (screenshotBeforeOk) {
    await page.waitForTimeout(250);
    await shot(page, screenshotBeforeOk);
  }

  const okBtn = await uiPoint(page, 'keysel-ok');
  await page.mouse.click(okBtn.x, okBtn.y);
  const keyCode = 0x30 + fNum;
  await page.waitForFunction(
    ([r, k]) => !window.__mir2!.windows()!.keySel && window.__mir2!.magics()[r as number]?.key === k,
    [row, keyCode] as const,
  );
}

test('wizard learns Fireball, Fire Wall and Magic Shield, binds F1-F3, kills a monster, burns ground and shields', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Wiz${tag}`;
  await enterGame(page, `w${tag}`, name, '1');

  await hookPlayer(request, { player: name, level: 35, give: ['火球术', '火墙', '魔法盾'] });
  await page.waitForFunction(() => window.__mir2!.status()!.level === 35 && window.__mir2!.bag().length === 7);

  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  for (const book of ['火球术', '火墙', '魔法盾']) {
    await learnBook(page, book);
  }
  expect(await page.evaluate(() => window.__mir2!.magics().map((m) => m.name))).toEqual(['火球术', '火墙', '魔法盾']);
  await page.keyboard.press('F9');
  await page.waitForFunction(() => !window.__mir2!.windows()!.bag);

  // F11 opens StateWindow on page 3 (skills).
  await page.keyboard.press('F11');
  await page.waitForFunction(() => window.__mir2!.windows()!.state && window.__mir2!.windows()!.statePage === 3);

  await bindMagicRow(page, 0, 1, 'keysel-dialog');
  await bindMagicRow(page, 1, 2);
  await bindMagicRow(page, 2, 3);
  await page.waitForTimeout(300);
  await shot(page, 'skill-window');

  await page.keyboard.press('F11');
  await page.waitForFunction(() => !window.__mir2!.windows()!.state);

  // Spawn a 1-HP hen, hover it, and press F1 (Fireball).
  const henId = await spawn(request, name, '鸡', 3, 0, { hp: 1 });
  await page.waitForFunction((i) => window.__mir2!.screenRect(i) !== null, henId, { timeout: 10_000 });
  const henRect = (await page.evaluate((i) => window.__mir2!.screenRect(i), henId))!;
  const hoverPt = await gamePoint(page, henRect.x + henRect.w / 2, henRect.y + henRect.h / 2);
  await page.mouse.move(hoverPt.x, hoverPt.y);
  await page.keyboard.press('F1');

  await page.waitForFunction(
    (i) => window.__mir2!.actors().find((a) => a.id === i)?.dead === true,
    henId,
    { timeout: 10_000 },
  );
  await page.waitForFunction(() => window.__mir2!.status()!.exp > 0, null, { timeout: 5_000 });
  await page.waitForFunction(
    () => (window.__mir2!.magics().find((m) => m.name === '火球术')?.curTrain ?? 0) > 0,
    null,
    { timeout: 5_000 },
  );
  expect(await page.evaluate(() => window.__mir2!.sounds())).toContain(10010);

  // Cast F2 (Fire Wall) on an open cell -> 5 ET_FIRE ground events.
  await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand');
  const fireCell = await cellPoint(page, 2, -1);
  await page.mouse.move(fireCell.x, fireCell.y);
  await page.waitForTimeout(300);
  await page.keyboard.press('F2');
  await page.waitForFunction(
    () => window.__mir2!.events().filter((e) => e.type === 5).length === 5,
    ET_FIRE,
    { timeout: 10_000 },
  );

  // Cast F3 (Magic Shield) -> CS_BUBBLE set on own actor.
  await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand');
  await page.waitForTimeout(400);
  await page.keyboard.press('F3');
  await page.waitForFunction(
    (bit) => ((window.__mir2!.self()!.status >>> 0) & (bit as number)) !== 0,
    CS_BUBBLE,
    { timeout: 10_000 },
  );
  await page.waitForTimeout(400);
  await shot(page, 'wizard-fire-shield');

  expect(errors).toEqual([]);
});

test('taoist summons a skeleton with an amulet, poisons a monster with grey powder, and hides', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `Tao${tag}`;
  await enterGame(page, `t${tag}`, name, '2');

  await hookPlayer(request, {
    player: name,
    level: 28,
    give: ['召唤骷髅', '施毒术', '隐身术', '护身符', '灰色药粉(少量)'],
  });
  await page.waitForFunction(() => window.__mir2!.status()!.level === 28 && window.__mir2!.bag().length === 9);

  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  for (const book of ['召唤骷髅', '施毒术', '隐身术']) {
    await learnBook(page, book);
  }
  await wearFromBag(page, '护身符', U_ARMRINGL);
  expect(await page.evaluate((s) => window.__mir2!.useDura()[s], U_ARMRINGL)).toBe(10000);
  await page.keyboard.press('F9');
  await page.waitForFunction(() => !window.__mir2!.windows()!.bag);

  await page.keyboard.press('F11');
  await page.waitForFunction(() => window.__mir2!.windows()!.state && window.__mir2!.windows()!.statePage === 3);
  await bindMagicRow(page, 0, 1);
  await bindMagicRow(page, 1, 2);
  await bindMagicRow(page, 2, 3);
  await page.keyboard.press('F11');
  await page.waitForFunction(() => !window.__mir2!.windows()!.state);

  // Cast F1 (Summon Skeleton): amulet dura drops to 9900 and skeleton (race 23) appears.
  const aimPt = await cellPoint(page, 0, -1);
  await page.mouse.move(aimPt.x, aimPt.y);
  await page.keyboard.press('F1');
  await page.waitForFunction((s) => window.__mir2!.useDura()[s as number] === 9900, U_ARMRINGL, { timeout: 10_000 });
  await page.waitForFunction(() => window.__mir2!.actors().some((a) => a.race === 23), null, { timeout: 10_000 });

  // Swap grey poison powder into U_ARMRINGL.
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await wearFromBag(page, '灰色药粉(少量)', U_ARMRINGL);
  expect(await page.evaluate(() => window.__mir2!.bag().find((b) => b.name === '护身符')?.dura)).toBe(9900);
  await page.keyboard.press('F9');
  await page.waitForFunction(() => !window.__mir2!.windows()!.bag);

  // Spawn a monster, poison it (CS_GREEN_POISON), and verify the skeleton fights it.
  const mobId = await spawn(request, name, '鹿', 2, 0, { hp: 500 });
  await page.waitForFunction((i) => window.__mir2!.screenRect(i) !== null, mobId, { timeout: 10_000 });
  for (let attempt = 0; attempt < 5; attempt++) {
    await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand', null, { timeout: 5_000 });
    const mobRect = (await page.evaluate((i) => window.__mir2!.screenRect(i), mobId))!;
    const mobPt = await gamePoint(page, mobRect.x + mobRect.w / 2, mobRect.y + mobRect.h / 2);
    await page.mouse.move(mobPt.x, mobPt.y);
    await page.waitForTimeout(80);
    await page.keyboard.press('F2');
    const poisoned = await page
      .waitForFunction(
        ([id, bit]) => (((window.__mir2!.actors().find((a) => a.id === id)?.status ?? 0) >>> 0) & (bit as number)) !== 0,
        [mobId, CS_GREEN_POISON] as const,
        { timeout: 2_500 },
      )
      .then(() => true)
      .catch(() => false);
    if (poisoned) break;
  }
  expect(
    await page.evaluate(
      ([id, bit]) => (((window.__mir2!.actors().find((a) => a.id === id)?.status ?? 0) >>> 0) & (bit as number)) !== 0,
      [mobId, CS_GREEN_POISON] as const,
    ),
  ).toBe(true);
  // Skeleton attacks the poisoned monster (SM_STRUCK updates monster hp from -1 to < 500).
  await page.waitForFunction(
    (id) => {
      const m = window.__mir2!.actors().find((a) => a.id === id);
      return !!m && m.hp > 0 && m.hp < 500;
    },
    mobId,
    { timeout: 25_000 },
  );
  await page.waitForTimeout(300);
  await shot(page, 'taoist-skeleton-poison');

  // Re-equip amulet and cast F3 (Hide) -> CS_HIDE on own actor.
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await wearFromBag(page, '护身符', U_ARMRINGL);
  await page.keyboard.press('F9');
  await page.waitForFunction(() => !window.__mir2!.windows()!.bag);

  const selfCell = await cellPoint(page, 0, 0);
  await page.mouse.move(selfCell.x, selfCell.y);
  for (let attempt = 0; attempt < 5; attempt++) {
    await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand', null, { timeout: 5_000 });
    await page.keyboard.press('F3');
    const hidden = await page
      .waitForFunction(
        (bit) => ((window.__mir2!.self()!.status >>> 0) & (bit as number)) !== 0,
        CS_HIDE,
        { timeout: 2_000 },
      )
      .then(() => true)
      .catch(() => false);
    if (hidden) break;
  }
  expect(await page.evaluate((bit) => ((window.__mir2!.self()!.status >>> 0) & bit) !== 0, CS_HIDE)).toBe(true);
  await page.waitForTimeout(300);
  await shot(page, 'taoist-hide');

  expect(errors).toEqual([]);
});

test('warrior Thrusting hits the cell behind an adjacent target and trains; Flaming Sword plays sound 137', async ({
  page,
  request,
}) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `War${tag}`;
  await enterGame(page, `r${tag}`, name, '0');

  await hookPlayer(request, { player: name, level: 35, give: ['刺杀剑术', '烈火剑法'] });
  await page.waitForFunction(() => window.__mir2!.status()!.level === 35 && window.__mir2!.bag().length === 6);

  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await wearFromBag(page, '木剑', U_WEAPON);
  await wearFromBag(page, '布衣(男)', U_DRESS);
  await learnBook(page, '刺杀剑术');
  await learnBook(page, '烈火剑法');
  await page.keyboard.press('F9');
  await page.waitForFunction(() => !window.__mir2!.windows()!.bag);

  // Reading Thrusting enables lng automatically.
  await page.waitForFunction(() => window.__mir2!.skillFlags()?.lng === true);

  // Bind Flaming Sword (row 1) to F1.
  await page.keyboard.press('F11');
  await page.waitForFunction(() => window.__mir2!.windows()!.state && window.__mir2!.windows()!.statePage === 3);
  await bindMagicRow(page, 1, 1);
  await page.keyboard.press('F11');
  await page.waitForFunction(() => !window.__mir2!.windows()!.state);

  // ClMain.pas:2691-2722, 2566-2579: hitting an adjacent monster with a living one 2 cells behind it swings CM_LONGHIT.
  // The thrust hits the far one without AC (DirectAttack); the main hit on the adjacent one trains Thrusting.
  const startPos = (await page.evaluate(() => {
    const s = window.__mir2!.self()!;
    return { x: s.x, y: s.y };
  }))!;
  // Thrusting is random as in Delphi: the thrust has a hit roll (DirectAttack) and Round(power * 2 / 5) damage at
  // level 0, and it trains only when the main hit on the adjacent scarecrow lands. A 1-HP hen dies to the first thrust
  // that lands (a hurt hen would walk round to fight back, off the line). One round may end with no training, so the
  // fight repeats (up to 4 rounds) until 刺杀剑术 has trained; every round checks the thrust and that the player stays.
  const trained = () => page.evaluate(() => (window.__mir2!.magics().find((m) => m.name === '刺杀剑术')?.curTrain ?? 0) > 0);
  for (let round = 0; round < 4 && (round === 0 || !(await trained())); round++) {
    const nearId = await spawn(request, name, '稻草人', 1, 0, { hp: 40 });
    const farId = await spawn(request, name, '鸡', 2, 0, { hp: 1 });
    await page.waitForFunction((ids) => ids.every((i) => window.__mir2!.screenRect(i) !== null), [nearId, farId], { timeout: 10_000 });
    await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand', null, { timeout: 10_000 });
    const nearRect = (await page.evaluate((i) => window.__mir2!.screenRect(i), nearId))!;
    const nearPt = await gamePoint(page, nearRect.x + nearRect.w / 2, nearRect.y + nearRect.h / 2);
    await page.mouse.click(nearPt.x, nearPt.y);

    await page.waitForFunction(() => window.__mir2!.self()!.action === 'longHit', null, { timeout: 10_000, polling: 20 });
    expect(await page.evaluate(() => window.__mir2!.sounds())).toContain(132);
    await page.waitForFunction((id) => window.__mir2!.actors().find((a) => a.id === id)?.dead === true, farId, { timeout: 20_000 });
    await page.waitForFunction((id) => window.__mir2!.actors().find((a) => a.id === id)?.dead !== false, nearId, { timeout: 20_000 });
    expect(
      await page.evaluate(() => {
        const s = window.__mir2!.self()!;
        return { x: s.x, y: s.y };
      }),
    ).toEqual(startPos);
    await page.waitForTimeout(3_500); // LVEXP_MELEE_DELAY_MS: the training message comes 3 s after the hit
  }
  expect(await trained()).toBe(true);

  // Arm Flaming Sword with F1, then attack an adjacent monster -> fir consumed and sound 137 played.
  await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand', null, { timeout: 10_000 });
  await page.keyboard.press('F1');
  await page.waitForFunction(() => window.__mir2!.skillFlags()?.fir === true, null, { timeout: 10_000 });

  const adjId = await spawn(request, name, '稻草人', 1, 0, { hp: 50 });
  await page.waitForFunction((i) => window.__mir2!.screenRect(i) !== null, adjId, { timeout: 10_000 });
  await page.waitForFunction(() => window.__mir2!.self()!.action === 'stand');
  const adjRect = (await page.evaluate((i) => window.__mir2!.screenRect(i), adjId))!;
  const adjPt = await gamePoint(page, adjRect.x + adjRect.w / 2, adjRect.y + adjRect.h / 2);
  await page.mouse.click(adjPt.x, adjPt.y);

  await page.waitForFunction(() => window.__mir2!.self()!.action === 'fireHit', null, { timeout: 10_000, polling: 20 });
  await shot(page, 'warrior-skills');
  expect(await page.evaluate(() => window.__mir2!.skillFlags()?.fir)).toBe(false);
  expect(await page.evaluate(() => window.__mir2!.sounds())).toContain(137);
  await page.waitForFunction(
    (id) => {
      const m = window.__mir2!.actors().find((a) => a.id === id);
      return !!m && (m.dead || (m.hp >= 0 && m.hp < 50));
    },
    adjId,
    { timeout: 15_000 },
  );

  expect(errors).toEqual([]);
});

test('warrior binds 烈火剑法 to a letter key and lights it while running (ClMain.pas:2373-2398)', async ({ page, request }) => {
  test.setTimeout(120_000);
  const errors = watchErrors(page);
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const name = `War${tag}`;
  await enterGame(page, `wr${tag}`, name, '0');
  await hookPlayer(request, { player: name, level: 40, give: ['烈火剑法'], move: { map: '0', x: 220, y: 600 } });
  await page.waitForFunction(() => window.__mir2!.status()!.level === 40 && window.__mir2!.bag().some((b) => b.name === '烈火剑法'));
  await page.keyboard.press('F9');
  await page.waitForFunction(() => window.__mir2!.windows()!.bag);
  await learnBook(page, '烈火剑法');
  await page.keyboard.press('F9');

  // Bind Q in the key dialog: a letter key selects it, Enter confirms (not Delphi; spellKeys.ts).
  await page.keyboard.press('F11');
  await page.waitForFunction(() => window.__mir2!.windows()!.state && window.__mir2!.windows()!.statePage === 3);
  const magBtn = await uiPoint(page, 'state-mag-0');
  await page.mouse.click(magBtn.x, magBtn.y);
  await page.waitForFunction(() => window.__mir2!.windows()!.keySel);
  await page.keyboard.press('q');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.__mir2!.magics()[0]?.key === 0x51);
  await page.keyboard.press('F11');
  await page.waitForFunction(() => !window.__mir2!.windows()!.state);

  // Run with the right button held; press Q mid-run. A warrior skill does not wait for the move to end.
  const far = await cellPoint(page, 6, 0);
  await page.mouse.move(far.x, far.y);
  await page.mouse.down({ button: 'right' });
  await page.waitForFunction(() => window.__mir2!.self()!.action === 'run', null, { timeout: 10_000, polling: 10 });
  await page.keyboard.press('q');
  await page.waitForFunction(() => window.__mir2!.skillFlags()?.fir === true, null, { timeout: 5_000 });
  await page.mouse.up({ button: 'right' });
  expect(errors).toEqual([]);
});
