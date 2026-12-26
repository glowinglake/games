// 炼药 and 武器修炼 (ObjNpc.pas MakeDurg / ClientMakeDrugItem / UpgradeWapon / GetBackupgWeapon).
// 沓水店老板 (0109) makes 灰色药粉(少量) from the MakeItem.txt materials for 100 gold; 兵器店老板 (0151) answers
// ~@upgradenow_fail without a weapon and ~@getbackupgnow_fail when it keeps nothing (the success paths are unit tests).
import { expect, test } from '@playwright/test';
import { clickNpc, clickUi, enterAsTester, hookPlayer } from './gates';

test('炼药: the drug list, a make, and the 药品制作成功 box', async ({ page, request }) => {
  test.setTimeout(60_000);
  const name = await enterAsTester(page, request, 'Dr');
  await hookPlayer(request, {
    player: name,
    gold: 1000,
    give: ['食人树叶', '食人树叶', '食人树叶', '食人树叶', '毒蜘蛛牙齿', '毒蜘蛛牙齿', '食人树的果实'],
    move: { map: '0109', x: 5, y: 9 },
  });
  await page.waitForFunction(() => window.__mir2!.map() === '0109' && window.__mir2!.self()?.y === 9);
  await clickNpc(page, '沓水店老板');
  await clickUi(page, 'merchant-cmd-@makedrug');
  await page.waitForFunction(() => window.__mir2!.menuRows().some((r) => r.name === '灰色药粉(少量)'));
  const row = await page.evaluate(() => window.__mir2!.menuRows().findIndex((r) => r.name === '灰色药粉(少量)'));
  await clickUi(page, `menu-row-${row}`);
  await clickUi(page, 'menu-buy');
  await expect(page.locator('#dlg-text')).toHaveText('药品制作成功', { timeout: 10_000 });
  const s = await page.evaluate(() => ({ bag: window.__mir2!.bag().map((b) => b.name), gold: window.__mir2!.status()!.gold }));
  expect(s.bag).toContain('灰色药粉(少量)');
  expect(s.bag).not.toContain('食人树叶');
  expect(s.gold).toBe(900);
});

test('武器修炼: 兵器店老板 answers the upgrade and get-back links', async ({ page, request }) => {
  test.setTimeout(60_000);
  const name = await enterAsTester(page, request, 'Up');
  await hookPlayer(request, { player: name, gold: 20000, move: { map: '0151', x: 12, y: 9 } });
  await page.waitForFunction(() => window.__mir2!.map() === '0151' && window.__mir2!.self()?.y === 9);
  await clickNpc(page, '兵器店老板');
  await clickUi(page, 'merchant-cmd-@getbackupgnow');
  await page.waitForFunction(() => window.__mir2!.merchant()?.text.includes('以前你是不是寄存了很多东西') === true);
  await clickUi(page, 'merchant-cmd-@main');
  await clickUi(page, 'merchant-cmd-@upgrade');
  await clickUi(page, 'merchant-cmd-@confirmupgrade');
  await clickUi(page, 'merchant-cmd-@upgradenow');
  await page.waitForFunction(() => window.__mir2!.merchant()?.text.includes('材料不够') === true);
});
