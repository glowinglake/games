// M7: the Delphi intro screens drawn on the canvas (login, new account, message box; select and create follow).
// Screenshots go to /tmp/mir2-m7-shots (the art is not ours; never commit it).
import { mkdirSync, writeFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';
import { clickUi, createAccount, createChar, expectMsg, login, startChar, uiPoint } from './intro';
import './mir2Debug';
import { E2E_API_PORT } from './ports';

const SHOTS = '/tmp/mir2-m7-shots';
const HOOKS = `http://localhost:${E2E_API_PORT}/test`;

async function shot(page: Page, name: string): Promise<void> {
  mkdirSync(SHOTS, { recursive: true });
  writeFileSync(`${SHOTS}/${name}.png`, await page.locator('#stage canvas').screenshot());
}

test('login screen: panel, new-account panel, message box, wrong password, account creation', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  const tag = String(Date.now() % 1_000_000).padStart(6, '0');
  const account = `m7a${tag}`;

  await page.goto('/');
  await page.waitForFunction(() => window.__mir2?.scene() === 'login');
  await page.waitForLoadState('networkidle');
  await shot(page, '01-login');

  // A held button shows its pressed art; releasing outside it does not click (facts 5.1).
  const nw = await uiPoint(page, 'login-new');
  await page.mouse.move(nw.x, nw.y);
  await page.mouse.down();
  await shot(page, '04-login-new-pressed');
  await page.mouse.move(nw.x, nw.y - 400);
  await page.mouse.up();
  expect(await page.evaluate(() => window.__mir2!.uiRect('login-ok'))).not.toBeNull();

  // An unknown account: the box says so, the edits are hidden while it is open, Ok closes it.
  await page.fill('#login-account', account);
  await page.fill('#login-password', 'pw1234');
  await clickUi(page, 'login-ok');
  await page.waitForFunction(() => window.__mir2!.msgBox() !== null);
  await page.waitForLoadState('networkidle');
  await expect(page.locator('#login-account')).toBeHidden();
  await expect(page.locator('#login-password')).toBeHidden();
  await shot(page, '03-msgbox');
  await expectMsg(page, 'does not exist');
  await expect(page.locator('#login-account')).toBeVisible();

  // The new-account panel: a different confirmation is refused, then the account is made.
  await clickUi(page, 'login-new');
  await page.waitForLoadState('networkidle');
  await expect(page.locator('#newacc-account')).toBeVisible();
  expect(await page.evaluate(() => window.__mir2!.uiRect('login-ok'))).toBeNull();
  await page.fill('#newacc-account', account);
  await page.fill('#newacc-password', 'pw1234');
  await page.fill('#newacc-confirm', 'pw9999');
  await shot(page, '02-newaccount');
  await clickUi(page, 'newacc-ok');
  await expectMsg(page, 'not the same');
  await clickUi(page, 'newacc-cancel');
  await expect(page.locator('#login-account')).toBeVisible();
  await createAccount(page, account);
  await expect(page.locator('#login-account')).toHaveValue(account);
  await login(page, account);
  expect(errors).toEqual([]);
});

test('select scene: four characters on two pages, create dialog, slot switch, limit, delete, start', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => {
    if (m.type() === 'error') errors.push(m.text());
  });
  const account = `m7b${String(Date.now() % 1_000_000).padStart(6, '0')}`;
  const chars = (): Promise<{ name: string; selected: boolean }[]> => page.evaluate(() => window.__mir2!.introChars());

  await page.goto('/');
  await page.waitForFunction(() => window.__mir2?.scene() === 'login');
  await createAccount(page, account);
  await login(page, account);
  await page.waitForLoadState('networkidle');

  // No character yet: Start says so.
  await clickUi(page, 'chr-start');
  await expectMsg(page, 'Make a character first');

  // The create dialog opens over the empty side; job and sex buttons show their selected art; the preview stands.
  await clickUi(page, 'chr-new');
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(900); // dark fade (30 x 25 ms) done
  await shot(page, '03a-create-dialog-first');
  await createChar(page, 'M7War', { job: 0, sex: 0 }); // chr-new is pressed again: with the dialog open it does nothing

  await createChar(page, 'M7Tao', { job: 2, sex: 1 });
  await expect.poll(async () => (await chars()).map((c) => c.name)).toEqual(['M7War', 'M7Tao']);
  await page.waitForTimeout(1200); // unfreeze (13 x 50 ms) of the new figure done
  await shot(page, '02-select-two');

  // Not Delphi: 4 characters on 2 pages. The third opens on page 2; a fifth is refused.
  await createChar(page, 'M7Wiz', { job: 1, sex: 0 });
  await expect.poll(async () => (await chars()).map((c) => c.selected)).toEqual([false, false, true]);
  expect(await page.evaluate(() => window.__mir2!.uiRect('chr-page-prev'))).not.toBeNull();
  expect(await page.evaluate(() => window.__mir2!.uiRect('chr-page-next'))).toBeNull();
  await createChar(page, 'M7War2', { job: 0, sex: 1 });
  await expect.poll(async () => (await chars()).map((c) => c.name)).toEqual(['M7War', 'M7Tao', 'M7Wiz', 'M7War2']);
  await page.waitForTimeout(1200);
  await shot(page, '02b-select-page2');
  await clickUi(page, 'chr-new');
  await expectMsg(page, 'four characters only');
  // Back to page 1: its first character is selected; then delete the two on page 2 again.
  await clickUi(page, 'chr-page-prev');
  expect((await chars()).map((c) => c.selected)).toEqual([true, false, false, false]);
  await clickUi(page, 'chr-page-next');
  expect((await chars()).map((c) => c.selected)).toEqual([false, false, true, false]);
  await clickUi(page, 'chr-select-1');
  await clickUi(page, 'chr-delete');
  await expectMsg(page, 'Delete M7War2', 'msg-yes');
  await expect.poll(async () => (await chars()).length).toBe(3);
  await clickUi(page, 'chr-select-0');
  await clickUi(page, 'chr-delete');
  await expectMsg(page, 'Delete M7Wiz', 'msg-yes');
  await expect.poll(async () => (await chars()).map((c) => c.name)).toEqual(['M7War', 'M7Tao']);
  expect(await page.evaluate(() => window.__mir2!.uiRect('chr-page-prev'))).toBeNull();

  // Switch slots: the old figure freezes, the new one unfreezes with the light effect.
  await clickUi(page, 'chr-select-0');
  await page.waitForTimeout(1200);
  await clickUi(page, 'chr-select-1');
  await page.waitForTimeout(250); // mid-unfreeze: light effect
  await shot(page, '05-mid-unfreeze');
  await page.waitForTimeout(1200);
  await shot(page, '04-slot1-selected');
  expect((await chars()).map((c) => c.selected)).toEqual([false, true]);

  // Delete slot 0: select it, "No" keeps it, "Yes" removes it.
  await clickUi(page, 'chr-select-0');
  await clickUi(page, 'chr-delete');
  await expectMsg(page, 'Delete M7War', 'msg-no');
  expect((await chars()).length).toBe(2);
  await clickUi(page, 'chr-delete');
  await expectMsg(page, 'cannot be undone', 'msg-yes');
  await expect.poll(async () => (await chars()).map((c) => c.name)).toEqual(['M7Tao']);

  // Cancel a dialog with the X, then start the remaining character.
  await clickUi(page, 'chr-new');
  await page.waitForTimeout(900);
  await shot(page, '03-create-dialog');
  await clickUi(page, 'chr-create-close');
  expect(await page.evaluate(() => window.__mir2!.uiRect('chr-create-ok'))).toBeNull();
  await startChar(page);
  expect(errors).toEqual([]);
});

test('play screen: map title and position at the bottom left (DrawScrn.pas:557), updated on a map change', async ({ page, request }) => {
  const id = Date.now().toString(36).slice(-6);
  const account = `pos${id}`;
  const name = `Pos${id}`;
  await page.goto('/');
  await page.waitForFunction(() => window.__mir2?.scene() === 'login');
  await createAccount(page, account);
  await login(page, account);
  await createChar(page, name);
  await startChar(page);
  const expected = (title: string) =>
    page.waitForFunction((t) => {
      const me = window.__mir2!.self();
      return me !== null && window.__mir2!.mapPosition() === `${t} ${me.x}:${me.y}`;
    }, title);
  await expected('比奇省');

  const r = await request.post(`${HOOKS}/player`, { data: { player: name, move: { map: '3', x: 330, y: 330 } } });
  expect(r.status()).toBe(200);
  await page.waitForFunction(() => window.__mir2!.map() === '3');
  await expected('盟重省');
  await shot(page, '20-map-position');
});
