import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import { U_WEAPON } from '@mir2/shared/game/items';
import type { ClientItem, ClientMagic } from '@mir2/shared/protocol/bodies';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import { Inventory } from '../game/inventory';
import { Hud, type HudView } from './hud';
import { applyMagicKey, KeySelDlg } from './keySelDlg';
import type { LoadedLibrary, SubAbility } from './stateWindow';
import { MISSING_MAGICON_DOWN } from './uiLayout';
import { Control, UiManager } from './widgets';

const fakeLoader: LibraryLoader = {
  manifest: async () => ({ name: 'fake', frameCount: 0, chunkSize: 100, blend: 'normal', chunks: [] }),
  frame: async () => null,
} as unknown as LibraryLoader;

function makeMagic(id: number, name: string, effect: number, key = 0, level = 0, curTrain = 0): ClientMagic {
  return {
    key,
    level,
    curTrain,
    def: {
      id,
      name,
      effectType: effect === 0 || effect === 5 ? 0 : 1,
      effect,
      spell: 4,
      power: 8,
      maxPower: 8,
      defSpell: 1,
      defPower: 2,
      defMaxPower: 2,
      job: 1,
      needLevel: [7, 9, 11],
      maxTrain: [20, 35, 70],
      delay: 60,
    },
  };
}

function click(ui: UiManager, c: Control): void {
  const r = c.screenRect();
  const cx = r.x + Math.floor(r.w / 2);
  const cy = r.y + Math.floor(r.h / 2);
  expect(ui.mouseDown(cx, cy, 0)).toBe(true);
  expect(ui.mouseUp(cx, cy, 0)).toBe(true);
}

const ZERO_SUB: SubAbility = {
  hit: 0, speed: 0, antiMagic: 0, antiPoison: 0, poisonRecover: 0, healthRecover: 0, spellRecover: 0,
};

function hudView(magics: readonly ClientMagic[]): HudView {
  const zero = { lo: 0, hi: 0 };
  const me = { job: 1, level: 20, dc: zero, mc: zero, sc: zero };
  return {
    gold: 100,
    me,
    mouse: { x: 0, y: 0 },
    magics,
    state: { name: '法师', sex: 0, ability: null, sub: ZERO_SUB, me, magics },
  };
}

describe('KeySelDlg (FState.pas:3671-3701, 5473-5603)', () => {
  it('exposes control "keysel" and buttons keysel-f1..f8, keysel-none, keysel-ok at Delphi coordinates', () => {
    const dlg = new KeySelDlg(fakeLoader);
    expect([dlg.control.name, dlg.control.visible, dlg.control.screenRect()]).toEqual([
      'keysel',
      false,
      { x: 212, y: 210, w: 376, h: 179 },
    ]);
    expect(dlg.control.find('keysel-f1')?.screenRect()).toEqual({ x: 212 + 34, y: 210 + 83, w: 32, h: 30 });
    expect(dlg.control.find('keysel-f8')?.screenRect()).toEqual({ x: 212 + 267, y: 210 + 83, w: 32, h: 30 });
    expect(dlg.control.find('keysel-none')?.screenRect()).toEqual({ x: 212 + 299, y: 210 + 83, w: 40, h: 30 });
    expect(dlg.control.find('keysel-ok')?.screenRect()).toEqual({ x: 212 + 220, y: 210 + 129, w: 80, h: 34 });
  });

  it('clears a duplicate hotkey on another skill before assigning the selected key, and handles None without clearing others', () => {
    const fireball = makeMagic(1, '火球术', 1, 0x31);
    const heal = makeMagic(2, '治愈术', 2, 0);
    const shield = makeMagic(31, '魔法盾', 29, 0);
    const magics = [fireball, heal, shield];
    const changes: [number, number][] = [];

    const ui = new UiManager();
    const dlg = new KeySelDlg(fakeLoader, {
      getMagics: () => magics,
      onMagicKeyChange: (id, key) => changes.push([id, key]),
    });
    ui.add(dlg.control);

    // Open for heal (currently unbound -> selectedKey = 0), bind to F1 (0x31) which fireball currently holds.
    dlg.open(heal);
    expect([dlg.control.visible, dlg.selectedKey]).toEqual([true, 0]);
    click(ui, dlg.control.find('keysel-f1')!);
    expect(dlg.selectedKey).toBe(0x31);
    click(ui, dlg.control.find('keysel-ok')!);

    expect(dlg.control.visible).toBe(false);
    expect([fireball.key, heal.key, shield.key]).toEqual([0, 0x31, 0]);
    expect(changes).toEqual([
      [1, 0],
      [2, 0x31],
    ]);

    // Re-open for heal (now F1 -> selectedKey = 0x31), choose None (0), click OK: fireball & shield (both 0) are not re-sent.
    changes.length = 0;
    dlg.open(heal);
    expect(dlg.selectedKey).toBe(0x31);
    click(ui, dlg.control.find('keysel-none')!);
    expect(dlg.selectedKey).toBe(0);
    click(ui, dlg.control.find('keysel-ok')!);

    expect([dlg.control.visible, heal.key]).toEqual([false, 0]);
    expect(changes).toEqual([[2, 0]]);
  });

  it('applyMagicKey does not send a redundant clear when re-confirming the same key on the same skill', () => {
    const fireball = makeMagic(1, '火球术', 1, 0x34);
    const changes: [number, number][] = [];
    applyMagicKey([fireball], fireball, 0x34, (id, key) => changes.push([id, key]));
    expect([fireball.key, changes]).toEqual([0x34, [[1, 0x34]]]);
  });

  it('a letter key pressed in the dialog binds the skill to that letter and moves it off another skill', () => {
    const fireball = makeMagic(1, '火球术', 1, 0x41); // already on A
    const heal = makeMagic(2, '治愈术', 2, 0x31);
    const changes: [number, number][] = [];
    const dlg = new KeySelDlg(fakeLoader, { getMagics: () => [fireball, heal], onMagicKeyChange: (id, key) => changes.push([id, key]) });
    dlg.open(heal);
    expect(dlg.pressKey('a')).toBe(true);
    expect(dlg.selectedKey).toBe(0x41);
    expect(dlg.pressKey('s')).toBe(true); // reserved (group window): used by the dialog but not selected
    expect(dlg.selectedKey).toBe(0x41);
    expect(dlg.pressKey('Enter')).toBe(true);
    expect([dlg.control.visible, fireball.key, heal.key]).toEqual([false, 0, 0x41]);
    expect(changes).toEqual([[1, 0], [2, 0x41]]);
    expect(dlg.pressKey('a')).toBe(false); // closed: the key goes to the game
  });

  it('opens with a letter key selected, and Escape closes without a change', () => {
    const fireball = makeMagic(1, '火球术', 1, 0x51);
    const changes: [number, number][] = [];
    const dlg = new KeySelDlg(fakeLoader, { getMagics: () => [fireball], onMagicKeyChange: (id, key) => changes.push([id, key]) });
    dlg.open(fireball);
    expect(dlg.selectedKey).toBe(0x51);
    dlg.pressKey('Escape');
    expect([dlg.control.visible, fireball.key, changes]).toEqual([false, 0x51, []]);
  });
});

describe('StateWindow page 3 & Hud integration', () => {
  it('toggle(3) / openPage(3) switches from page 0 to page 3 without closing, and closes when already on page 3', () => {
    const inv = new Inventory();
    const hud = new Hud(fakeLoader, inv, {
      slot: () => {}, slotDbl: () => {}, gold: () => {}, beltClick: () => {}, beltDblClick: () => {},
      stateSlot: () => {}, logout: () => {},
    });

    // F10 opens page 0.
    hud.state.toggle(0);
    expect([hud.state.control.visible, hud.state.page]).toEqual([true, 0]);
    expect(hud.state.control.find('state-mag-0')?.shown()).toBe(false);
    expect(hud.state.control.find(`state-slot-${U_WEAPON}`)?.shown()).toBe(true);

    // F11 while open on page 0 switches to page 3 rather than closing.
    hud.state.toggle(3);
    expect([hud.state.control.visible, hud.state.page]).toEqual([true, 3]);
    expect(hud.state.control.find('state-mag-0')?.shown()).toBe(true);
    expect(hud.state.control.find(`state-slot-${U_WEAPON}`)?.shown()).toBe(false);

    // F11 again while already on page 3 closes it.
    hud.state.toggle(3);
    expect(hud.state.control.visible).toBe(false);

    // openPage(3) from closed opens directly on page 3.
    hud.state.openPage(3);
    expect([hud.state.control.visible, hud.state.page]).toEqual([true, 3]);
  });

  it('paginates 5 skills per magicPage, falls back when pressed MagIcon is missing, hides equipment hint, and opens KeySelDlg in front', () => {
    const requested: number[] = [];
    const magicon: LoadedLibrary = {
      frame(index: number): FrameTexture | null {
        requested.push(index);
        if (MISSING_MAGICON_DOWN.has(index)) return null;
        return { texture: Texture.EMPTY, width: 32, height: 30, offX: 0, offY: 0 };
      },
    };

    const inv = new Inventory();
    const sword: ClientItem = {
      makeIndex: 1, index: 1, name: '木剑', stdMode: 5, shape: 1, weight: 4, aniCount: 0, source: 0, reserved: 0,
      looks: 30, dura: 1000, duraMax: 1000, ac: { lo: 0, hi: 0 }, mac: { lo: 0, hi: 0 }, dc: { lo: 2, hi: 5 },
      mc: { lo: 0, hi: 0 }, sc: { lo: 0, hi: 0 }, need: 0, needLevel: 1, price: 50,
    };
    inv.setUse([{ slot: U_WEAPON, item: sword }]);

    const changes: [number, number][] = [];
    const hud = new Hud(
      fakeLoader,
      inv,
      {
        slot: () => {}, slotDbl: () => {}, gold: () => {}, beltClick: () => {}, beltDblClick: () => {},
        stateSlot: () => {}, logout: () => {},
      },
      { magicon, onMagicKeyChange: (id, key) => changes.push([id, key]) },
    );

    const skills = [
      makeMagic(3, '基本剑术', 0, 0, 1, 10),   // effect 0 -> up 0, down 1 (missing -> fallback 0)
      makeMagic(7, '攻杀剑术', 5, 0x31, 2, 5), // effect 5 -> up 10, down 11 (missing -> fallback 10)
      makeMagic(1, '火球术', 1, 0x32, 3, 0),   // effect 1 -> up 2, down 3 (present)
      makeMagic(12, '刺杀剑术', 13, 0, 0, 0),
      makeMagic(26, '烈火剑法', 24, 0, 0, 0),
      makeMagic(11, '雷电术', 9, 0, 0, 12),
      makeMagic(31, '魔法盾', 29, 0, 0, 0),
    ];

    hud.state.openPage(3);
    hud.state.hover = U_WEAPON; // even if hover were set, page 3 must not show equipment hint
    hud.update(hudView(skills));
    expect(hud.state.magicPage).toBe(0);

    // Hold mouse down on row 0 (Fencing, effect 0 -> pressed icon 1 missing -> falls back to 0) and row 2 (Fireball -> pressed 3).
    const mag0 = hud.state.control.find('state-mag-0')!;
    const r0 = mag0.screenRect();
    hud.ui.mouseDown(r0.x + 5, r0.y + 5, 0);
    requested.length = 0;
    hud.update(hudView(skills));
    expect(requested).toContain(1);
    expect(requested).toContain(0);
    // Releasing inside row 0 opens KeySelDlg for skills[0] and brings keysel to the front of ui.windows.
    hud.ui.mouseUp(r0.x + 5, r0.y + 5, 0);
    expect([hud.keySel.control.visible, hud.keySel.target?.def.id, hud.ui.windows.at(-1)]).toEqual([
      true,
      3,
      hud.keySel.control,
    ]);

    // Bind skills[0] to F1 (0x31), replacing skills[1] ('攻杀剑术').
    click(hud.ui, hud.keySel.control.find('keysel-f1')!);
    click(hud.ui, hud.keySel.control.find('keysel-ok')!);
    expect([hud.keySel.control.visible, skills[1].key, skills[0].key]).toEqual([false, 0, 0x31]);
    expect(changes).toEqual([
      [7, 0],
      [3, 0x31],
    ]);

    // Pagination: page down -> magicPage 1 (clamped at 1), click row 1 -> skills[6] ('魔法盾').
    click(hud.ui, hud.state.control.find('state-mag-down')!);
    expect(hud.state.magicPage).toBe(1);
    click(hud.ui, hud.state.control.find('state-mag-down')!);
    expect(hud.state.magicPage).toBe(1);

    click(hud.ui, hud.state.control.find('state-mag-1')!);
    expect(hud.keySel.target?.def.name).toBe('魔法盾');
    hud.keySel.hide();

    // Shrinking magics list clamps magicPage back to 0.
    hud.update(hudView(skills.slice(0, 5)));
    expect(hud.state.magicPage).toBe(0);
  });
});
