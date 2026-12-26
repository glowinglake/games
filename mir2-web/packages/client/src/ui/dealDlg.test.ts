import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import { Inventory, MOVING_GOLD } from '../game/inventory';
import { DealDlg } from './dealDlg';
import { DEAL_WINDOW } from './uiLayout';
import { type Control, UiManager } from './widgets';

function makeItem(makeIndex: number, name: string, looks = 10): ClientItem {
  return {
    makeIndex,
    index: makeIndex,
    name,
    stdMode: 5,
    shape: 0,
    weight: 5,
    aniCount: 0,
    source: 0,
    reserved: 0,
    looks,
    dura: 10000,
    duraMax: 10000,
    ac: { lo: 0, hi: 0 },
    mac: { lo: 0, hi: 0 },
    dc: { lo: 2, hi: 8 },
    mc: { lo: 0, hi: 0 },
    sc: { lo: 0, hi: 0 },
    need: 0,
    needLevel: 1,
    price: 500,
  };
}

function click(ui: UiManager, c: Control): void {
  const r = c.screenRect();
  const cx = r.x + Math.floor(r.w / 2);
  const cy = r.y + Math.floor(r.h / 2);
  expect(ui.mouseDown(cx, cy, 0)).toBe(true);
  expect(ui.mouseUp(cx, cy, 0)).toBe(true);
}

describe('DealDlg (FState.pas:1547-1582, 5818-5995)', () => {
  it('escrows offered items, gold, remote items and returns items on SM_DEALCANCEL', () => {
    const loader: LibraryLoader = {
      manifest: async () => ({ name: 'prguse', frameCount: 500, chunkSize: 100, blend: 'normal', chunks: [] }),
      frame: async () => ({ texture: Texture.EMPTY, width: 32, height: 32, offX: 0, offY: 0 }),
    } as unknown as LibraryLoader;

    const inv = new Inventory();
    const axe = makeItem(1001, '修罗', 42);
    inv.addItemBag(axe);

    const added: ClientItem[] = [];
    const events: string[] = [];
    const deal = new DealDlg(loader, inv, {
      onAddItem: (it) => added.push(it),
      onClickGold: () => events.push('gold'),
      onConfirm: () => events.push('ok'),
      onCancel: () => events.push('cancel'),
    });

    const ui = new UiManager();
    ui.add(deal.control);
    expect(deal.control.screenRect()).toEqual(DEAL_WINDOW);
    expect(deal.isOpen()).toBe(false);

    deal.open('Trader', 'Chief');
    expect(deal.isOpen()).toBe(true);

    // Pick axe from bag onto cursor, click self deal grid
    inv.clickBag(6);
    expect(inv.moving?.item.name).toBe('修罗');
    const slot0 = deal.selfGrid.cellRect(0, 0);
    expect(ui.mouseDown(slot0.x + 10, slot0.y + 10, 0)).toBe(true);
    expect(ui.mouseUp(slot0.x + 10, slot0.y + 10, 0)).toBe(true);
    expect(added.map((i) => i.name)).toEqual(['修罗']);
    expect(inv.moving).toBeNull();

    deal.addItemOk();
    expect(deal.debugState().myItems).toEqual(['修罗']);

    // Remote partner adds item and gold
    deal.remoteAddItem(makeItem(2002, '降魔', 43));
    deal.setRemoteGold(8888);
    expect(deal.debugState().remoteItems).toEqual(['降魔']);
    expect(deal.debugState().remoteGold).toBe(8888);

    // Click gold button (including with MOVING_GOLD)
    inv.moving = { index: MOVING_GOLD, item: makeItem(0, '金币', 0) };
    click(ui, deal.goldButton);
    expect(events).toContain('gold');
    expect(inv.moving).toBeNull();
    deal.setMyGold(500);

    // Cancel returns item to bag and closes
    click(ui, deal.closeButton);
    expect(events).toContain('cancel');
    deal.cancelAndReturnToBag();
    expect(deal.isOpen()).toBe(false);
    expect(inv.findItem(1001)?.name).toBe('修罗');

    // Re-open, confirm and completeDeal (no duplicate return)
    deal.open('Trader', 'Chief');
    inv.clickBag(6);
    ui.mouseDown(slot0.x + 10, slot0.y + 10, 0);
    ui.mouseUp(slot0.x + 10, slot0.y + 10, 0);
    deal.addItemOk();
    click(ui, deal.okButton);
    expect(deal.confirmed).toBe(true);
    expect(events).toContain('ok');
    deal.completeDeal();
    expect(deal.isOpen()).toBe(false);
    expect(inv.findItem(1001)).toBeNull();
  });
});
