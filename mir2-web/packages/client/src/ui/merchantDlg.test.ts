import { describe, expect, it } from 'vitest';
import type { LibraryLoader } from '../assets/libLoader';
import { Inventory } from '../game/inventory';
import { Hud, type HudView } from './hud';
import { MerchantDlg } from './merchantDlg';
import type { SubAbility } from './stateWindow';
import { BAG_DEFAULT_POS, BAG_MERCHANT_POS, MERCHANT_TEXT } from './uiLayout';
import { type Control, UiManager } from './widgets';

const fakeLoader: LibraryLoader = {
  manifest: async () => ({ name: 'fake', frameCount: 0, chunkSize: 100, blend: 'normal', chunks: [] }),
  frame: async () => null,
} as unknown as LibraryLoader;

function click(ui: UiManager, c: Control): void {
  const r = c.screenRect();
  const cx = r.x + Math.floor(r.w / 2);
  const cy = r.y + Math.floor(r.h / 2);
  expect(ui.mouseDown(cx, cy, 0)).toBe(true);
  expect(ui.mouseUp(cx, cy, 0)).toBe(true);
}

describe('MerchantDlg (FState.pas:4887-5075, 5312-5358)', () => {
  it('parses dialog markup into clickable link buttons named merchant-cmd-<cmd> when unique', () => {
    let time = 1000;
    const ui = new UiManager();
    const dlg = new MerchantDlg(fakeLoader, { now: () => time });
    ui.add(dlg.control);

    const selected: [number, string][] = [];
    let closed = 0;
    dlg.open(
      42,
      '铁匠铺老板',
      '<C>欢迎光临</C>\\ <买/@buy> 武器\\ <卖/@sell> 武器\\<退出/@exit>',
      (npcId, cmd) => selected.push([npcId, cmd]),
      () => closed++,
    );

    expect(dlg.isOpen()).toBe(true);
    expect(dlg.current()).toEqual({
      npcId: 42,
      npcName: '铁匠铺老板',
      text: '<C>欢迎光临</C>\\ <买/@buy> 武器\\ <卖/@sell> 武器\\<退出/@exit>',
    });

    const buyBtn = dlg.control.find('merchant-cmd-@buy')!;
    const sellBtn = dlg.control.find('merchant-cmd-@sell')!;
    const exitBtn = dlg.control.find('merchant-cmd-@exit')!;
    expect(buyBtn).not.toBeNull();
    expect(sellBtn).not.toBeNull();
    expect(exitBtn).not.toBeNull();

    // Row 1 starts after leading space ' ' (7px) at y = MERCHANT_TEXT.y + 16
    expect(buyBtn.screenRect().y).toBe(MERCHANT_TEXT.y + MERCHANT_TEXT.lineH);
    expect(buyBtn.screenRect().x).toBe(MERCHANT_TEXT.x + 7);
    expect(buyBtn.screenRect().h).toBeGreaterThanOrEqual(14);
    expect(sellBtn.screenRect().y).toBe(MERCHANT_TEXT.y + 2 * MERCHANT_TEXT.lineH);
    expect(exitBtn.screenRect().y).toBe(MERCHANT_TEXT.y + 3 * MERCHANT_TEXT.lineH);

    // Click @buy -> triggers onSelect, then throttled for 5000ms until unlock() or timeout
    click(ui, buyBtn);
    expect(selected).toEqual([[42, '@buy']]);

    time += 1000;
    click(ui, sellBtn);
    expect(selected).toEqual([[42, '@buy']]);

    dlg.unlock();
    click(ui, sellBtn);
    expect(selected).toEqual([[42, '@buy'], [42, '@sell']]);

    // After 5000ms elapses naturally, clicking works again
    time += 5000;
    click(ui, exitBtn);
    expect(selected).toEqual([[42, '@buy'], [42, '@sell'], [42, '@exit']]);

    // Close button closes dialog and invokes onClose
    click(ui, dlg.closeButton);
    expect([dlg.isOpen(), dlg.current(), closed]).toEqual([false, null, 1]);
  });

  it('uses sequential merchant-link-<i> names for duplicate or empty commands and turns link red while downed', () => {
    let time = 1000;
    const ui = new UiManager();
    const dlg = new MerchantDlg(fakeLoader, { now: () => time });
    ui.add(dlg.control);

    const selected: string[] = [];
    dlg.open(9, 'NPC', '<去/@go> <再去/@go>\\<纯链接>', (_id, cmd) => selected.push(cmd));

    expect(dlg.control.find('merchant-cmd-@go')).toBeNull();
    const link0 = dlg.control.find('merchant-link-0')!;
    const link1 = dlg.control.find('merchant-link-1')!;
    const link2 = dlg.control.find('merchant-link-2')!;
    expect([link0, link1, link2].every(Boolean)).toBe(true);

    const r0 = link0.screenRect();
    ui.mouseDown(r0.x + 2, r0.y + 2, 0);
    dlg.update();
    expect(dlg.links[0].button.downed).toBe(true);
    ui.mouseUp(r0.x + 2, r0.y + 2, 0);
    dlg.update();
    expect(selected).toEqual(['@go']);

    time += 5000;
    click(ui, link2);
    expect(selected).toEqual(['@go', '']);

    // Debug state returns open flag and links
    expect(dlg.debugState().links.map((l) => l.name)).toEqual(['merchant-link-0', 'merchant-link-1', 'merchant-link-2']);
  });

  it('Hud positions bag at BAG_MERCHANT_POS while merchant dialog is visible, restores on close, and closes child menu/sell', () => {
    const inv = new Inventory();
    const zero = { lo: 0, hi: 0 };
    const sub: SubAbility = {
      hit: 0, speed: 0, antiMagic: 0, antiPoison: 0, poisonRecover: 0, healthRecover: 0, spellRecover: 0,
    };
    const me = { job: 0, level: 1, dc: zero, mc: zero, sc: zero };
    const view: HudView = {
      gold: 100,
      me,
      mouse: { x: 0, y: 0 },
      magics: [],
      state: { name: '战士', sex: 0, ability: null, sub, me, magics: [] },
    };

    const hud = new Hud(fakeLoader, inv, {
      slot: () => {}, slotDbl: () => {}, gold: () => {}, beltClick: () => {}, beltDblClick: () => {},
      stateSlot: () => {}, logout: () => {},
    });

    hud.update(view);
    expect([hud.bag.control.x, hud.bag.control.y]).toEqual([BAG_DEFAULT_POS.x, BAG_DEFAULT_POS.y]);

    hud.openMerchant(1, '药店老板', '<买/@buy>');
    hud.menu.openGoods(1, [{ name: '金创药(小量)', subMenu: 0, price: 44, stock: 50 }]);
    hud.update(view);
    expect([hud.bag.control.x, hud.bag.control.y]).toEqual([BAG_MERCHANT_POS.x, BAG_MERCHANT_POS.y]);

    // Clicking group brings it to front without error in viewOf z-order sorting
    hud.group.toggle();
    hud.ui.toFront(hud.group.control);
    hud.update(view);

    // Closing merchant closes menu & sell and restores bag position
    hud.merchant.close();
    hud.update(view);
    expect([hud.merchant.isOpen(), hud.menu.isOpen(), hud.sell.isOpen()]).toEqual([false, false, false]);
    expect([hud.bag.control.x, hud.bag.control.y]).toEqual([BAG_DEFAULT_POS.x, BAG_DEFAULT_POS.y]);
  });
});
