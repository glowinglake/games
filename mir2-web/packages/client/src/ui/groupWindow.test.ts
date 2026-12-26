import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import type { LibraryLoader } from '../assets/libLoader';
import { groupMemberPos, GroupWindow } from './groupWindow';
import { GROUP_ADD, GROUP_ALLOW, GROUP_CLOSE, GROUP_CREATE, GROUP_DEL, GROUP_WINDOW } from './uiLayout';
import { type Control, UiManager } from './widgets';

function click(ui: UiManager, c: Control): void {
  const r = c.screenRect();
  const cx = r.x + Math.floor(r.w / 2);
  const cy = r.y + Math.floor(r.h / 2);
  expect(ui.mouseDown(cx, cy, 0)).toBe(true);
  expect(ui.mouseUp(cx, cy, 0)).toBe(true);
}

describe('GroupWindow (FState.pas:5651-5780)', () => {
  it('exposes Delphi geometry, checkbox images 121/122, and 2-column member layout', async () => {
    const requested: number[] = [];
    const loader: LibraryLoader = {
      manifest: async () => ({ name: 'prguse', frameCount: 500, chunkSize: 100, blend: 'normal', chunks: [] }),
      frame: async (_lib: string, index: number) => {
        requested.push(index);
        return { texture: Texture.EMPTY, width: 20, height: 19, offX: 0, offY: 0 };
      },
    } as unknown as LibraryLoader;

    const ui = new UiManager();
    const calls: string[] = [];
    const allowToggles: boolean[] = [];
    const grp = new GroupWindow(loader, {
      onToggleAllow: (v) => allowToggles.push(v),
      onCreateGroup: () => calls.push('create'),
      onAddMember: () => calls.push('add'),
      onDeleteMember: () => calls.push('del'),
      onClose: () => calls.push('close'),
    });
    ui.add(grp.control);

    expect(grp.control.screenRect()).toEqual(GROUP_WINDOW);
    expect(grp.control.find('group-allow')?.screenRect()).toEqual({
      x: GROUP_WINDOW.x + GROUP_ALLOW.x,
      y: GROUP_WINDOW.y + GROUP_ALLOW.y,
      w: GROUP_ALLOW.w,
      h: GROUP_ALLOW.h,
    });
    expect(grp.control.find('group-create')?.screenRect().x).toBe(GROUP_WINDOW.x + GROUP_CREATE.x);
    expect(grp.control.find('group-add')?.screenRect().x).toBe(GROUP_WINDOW.x + GROUP_ADD.x);
    expect(grp.control.find('group-del')?.screenRect().x).toBe(GROUP_WINDOW.x + GROUP_DEL.x);
    expect(grp.control.find('group-close')?.screenRect().x).toBe(GROUP_WINDOW.x + GROUP_CLOSE.x);

    expect(grp.isOpen()).toBe(false);
    grp.toggle();
    expect(grp.isOpen()).toBe(true);

    // Checkbox starts false (121) -> update requests 121
    requested.length = 0;
    grp.update();
    await Promise.resolve();
    expect(requested).toContain(121);

    // Toggle allow -> calls onToggleAllow(true), requests 122
    click(ui, grp.allowButton);
    expect(allowToggles).toEqual([true]);
    requested.length = 0;
    grp.update();
    await Promise.resolve();
    expect(requested).toContain(122);

    // Toggle allow again -> calls onToggleAllow(false), requests 121
    click(ui, grp.allowButton);
    expect(allowToggles).toEqual([true, false]);
    requested.length = 0;
    grp.update();
    await Promise.resolve();
    expect(requested).toContain(121);

    // Server confirmation setAllowGroup(true) updates checkbox image to 122
    grp.setAllowGroup(true);
    requested.length = 0;
    grp.update();
    await Promise.resolve();
    expect(requested).toContain(122);

    // When members is empty: create works; add/del are ignored
    click(ui, grp.addButton);
    click(ui, grp.delButton);
    click(ui, grp.createButton);
    expect(calls).toEqual(['create']);

    // When members is non-empty: create is ignored; add/del work
    grp.setMembers(['队长', '队员1', '队员2', '队员3']);
    grp.update();
    expect([
      groupMemberPos(0),
      groupMemberPos(1),
      groupMemberPos(2),
      groupMemberPos(3),
    ]).toEqual([
      { x: 28, y: 80 },
      { x: 28, y: 96 },
      { x: 128, y: 96 },
      { x: 28, y: 112 },
    ]);
    expect([grp.memberTexts[0].text, grp.memberTexts[0].x, grp.memberTexts[0].y]).toEqual(['队长', 28, 80]);
    expect([grp.memberTexts[2].text, grp.memberTexts[2].x, grp.memberTexts[2].y]).toEqual(['队员2', 128, 96]);
    expect(grp.memberTexts[4].visible).toBe(false);

    click(ui, grp.createButton);
    click(ui, grp.addButton);
    click(ui, grp.delButton);
    expect(calls).toEqual(['create', 'add', 'del']);

    click(ui, grp.closeButton);
    expect([grp.isOpen(), calls]).toEqual([false, ['create', 'add', 'del', 'close']]);
  });
});
