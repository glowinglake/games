// The equipment / status / skill window DStateWin (MirClient/FState.pas:1015-1160 layout, 2896-3180 DStateWinDirectPaint,
// 3181-3330 DSWLightDirectPaint, 3332-3490 DSWWeaponClick, 3508-3566 close and page buttons, 3570-3640 hints,
// 3644-3715 skill rows and page buttons).
// Page 0: the paper doll (Prguse 376/377), hair, dress, weapon and helmet from StateItem with their own offsets, the
// jewels centred in their buttons; page 1: AC, MAC, DC, MC, SC, HP, MP; page 2: exp, weights and sub-stats on Prguse 382;
// page 3: learned skills (5 per page) on Prguse 383 with MagIcon icons, Lv/Exp badges and F1..F8 key markers.
import { Container, Sprite, type Text } from 'pixi.js';
import type { Ability, ClientMagic } from '@mir2/shared/protocol/bodies';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import type { Inventory } from '../game/inventory';
import { IconSprite, setText, uiText } from './iconSprite';
import { itemHint, type HintSelf } from './itemHint';
import {
  centred, CLOSE_BUTTON, DOLL_FEMALE, DOLL_HAIR, DOLL_MALE, DOLL_ORIGIN, expPercent, MAG_EXP_ICON, MAG_EXP_ICON_POS,
  MAG_ICON_X, MAG_ICON_Y, MAG_KEY_BADGE_POS, MAG_LV_ICON, MAG_LV_ICON_POS, MAG_LV_TEXT_POS, MAG_NAME_POS, MAG_PER_PAGE,
  MAG_ROW_STEP, MAG_TRAIN_TEXT_POS, MAGICON_LIB, magicIconIndex, magicKeyBadge, magicTrainText, magIconRect, maxMagicPage,
  nameX, PAGE1_TEXT, PAGE2_BG, PAGE2_TEXT, PAGE3_BG, PRGUSE, STATE_BG, STATE_CLOSE, STATE_HINT, STATE_ITEM_LIB,
  STATE_MAG_DOWN, STATE_MAG_UP, STATE_NAME, STATE_NEXT, STATE_PAGE_ORIGIN, STATE_PAGES, STATE_PREV, STATE_SLOTS,
  STATE_WINDOW,
} from './uiLayout';
import { isLetterKey, keyLabel } from './spellKeys';
import { Button, Control } from './widgets';

/** SM_SUBABILITY values (ClMain.pas:4800-4809: g_nMyHitPoint, g_nMySpeedPoint, g_nMyAntiMagic, ...). */
export interface SubAbility {
  hit: number;
  speed: number;
  antiMagic: number;
  antiPoison: number;
  poisonRecover: number;
  healthRecover: number;
  spellRecover: number;
}

export interface StateView {
  name: string;
  sex: number;
  ability: Ability | null;
  sub: SubAbility;
  me: HintSelf;
  magics?: readonly ClientMagic[];
}

/** Synchronous preloaded library handle (used when `magicon` is supplied directly). */
export interface LoadedLibrary {
  frame(index: number): FrameTexture | null | undefined;
}

export interface StateWindowOptions {
  onSlot?: (slot: number) => void;
  magicon?: LoadedLibrary;
  onMagicClick?: (m: ClientMagic) => void;
}

interface MagicRow {
  directIcon: Sprite;
  iconKey: string;
  iconSeq: number;
  lvIcon: IconSprite;
  expIcon: IconSprite;
  keyBadge: IconSprite;
  /** Not Delphi: a letter hotkey (no badge art), drawn as text at the badge position. */
  keyLetter: Text;
  nameText: Text;
  lvText: Text;
  trainText: Text;
}

const SILVER = 0xc0c0c0;
const RED = 0xff0000;
const PAGE2_LABELS = ['经验值', '背包负重', '装备负重', '手执负重', '精确度', '敏捷度', '魔法防御', '中毒防御', '中毒恢复', '体力恢复', '魔法恢复'];
const textWidth = (t: Text): number => (typeof document === 'undefined' ? 0 : t.width);

export class StateWindow {
  readonly view = new Container();
  readonly control = new Control('state', STATE_WINDOW.x, STATE_WINDOW.y, STATE_WINDOW.w, STATE_WINDOW.h);
  readonly slotButtons = new Map<number, Button>();
  readonly magButtons: readonly Button[];
  readonly magUpButton: Button;
  readonly magDownButton: Button;
  /** g_MouseStateItem: the worn slot under the mouse, -1 = none. */
  hover = -1;
  magicon?: LoadedLibrary;
  onMagicClick?: (m: ClientMagic) => void;
  private _page = 0;
  private _magicPage = 0;
  private lastMagics: readonly ClientMagic[] = [];
  private readonly closeButton: Button;
  private readonly prevButton: Button;
  private readonly nextButton: Button;
  private readonly pageBg: IconSprite;
  private readonly hair: IconSprite;
  private readonly dollLayers: IconSprite[];
  private readonly jewels = new Map<number, IconSprite>();
  private readonly downSprites: { button: Button; sprite: Sprite }[] = [];
  private readonly page0 = new Container();
  private readonly page1 = new Container();
  private readonly page2 = new Container();
  private readonly page3 = new Container();
  private readonly page1Text: Text[];
  private readonly page2Values: Text[];
  private readonly magRows: MagicRow[];
  private readonly magUpIcon: IconSprite;
  private readonly magDownIcon: IconSprite;
  private readonly nameText: Text;
  private readonly hintName: Text;
  private readonly hint1: Text;
  private readonly hint2: Text;
  private readonly hint3: Text;

  constructor(
    private readonly loader: LibraryLoader,
    private readonly inv: Inventory,
    onSlotOrOpts: ((slot: number) => void) | StateWindowOptions = {},
    opts: StateWindowOptions = {},
  ) {
    const resolved: StateWindowOptions = typeof onSlotOrOpts === 'function' ? { ...opts, onSlot: onSlotOrOpts } : { ...onSlotOrOpts, ...opts };
    const onSlot = resolved.onSlot ?? (() => {});
    this.magicon = resolved.magicon;
    this.onMagicClick = resolved.onMagicClick;

    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, STATE_BG, () => ({ x: 0, y: 0 }));
    this.pageBg = new IconSprite(loader, this.view);
    this.view.addChild(this.page0, this.page1, this.page2, this.page3);
    this.hair = new IconSprite(loader, this.page0);
    // Dress, weapon, helmet in this order (FState.pas:2938-2975).
    this.dollLayers = [new IconSprite(loader, this.page0), new IconSprite(loader, this.page0), new IconSprite(loader, this.page0)];
    for (const s of STATE_SLOTS) {
      const b = this.control.add(new Button(`state-slot-${s.slot}`, s.rect.x, s.rect.y, s.rect.w, s.rect.h));
      b.onClick = () => {
        if (this._page === 0) onSlot(s.slot);
      };
      b.onMouseMove = () => {
        this.hover = this._page === 0 ? s.slot : -1;
      };
      this.slotButtons.set(s.slot, b);
      if (!s.onDoll) this.jewels.set(s.slot, new IconSprite(loader, this.page0));
    }

    const magButtons: Button[] = [];
    this.magRows = [];
    for (let m = 0; m < MAG_PER_PAGE; m++) {
      const r = magIconRect(m);
      const b = this.control.add(new Button(`state-mag-${m}`, r.x, r.y, r.w, r.h));
      b.onClick = () => {
        if (this._page !== 3) return;
        const magic = this.lastMagics[this._magicPage * MAG_PER_PAGE + m];
        if (magic) this.onMagicClick?.(magic);
      };
      magButtons.push(b);

      const directIcon = new Sprite();
      directIcon.visible = false;
      this.page3.addChild(directIcon);
      this.magRows.push({
        directIcon,
        iconKey: '',
        iconSeq: 0,
        lvIcon: new IconSprite(loader, this.page3),
        expIcon: new IconSprite(loader, this.page3),
        keyBadge: new IconSprite(loader, this.page3),
        keyLetter: uiText(this.page3, 0xffff00),
        nameText: uiText(this.page3, SILVER),
        lvText: uiText(this.page3, SILVER),
        trainText: uiText(this.page3, SILVER),
      });
    }
    this.magButtons = magButtons;

    this.magUpButton = this.control.add(new Button('state-mag-up', STATE_MAG_UP.x, STATE_MAG_UP.y, STATE_MAG_UP.w, STATE_MAG_UP.h));
    this.magUpButton.onClick = () => {
      if (this._page === 3 && this._magicPage > 0) this._magicPage--;
    };
    this.magDownButton = this.control.add(new Button('state-mag-down', STATE_MAG_DOWN.x, STATE_MAG_DOWN.y, STATE_MAG_DOWN.w, STATE_MAG_DOWN.h));
    this.magDownButton.onClick = () => {
      if (this._page === 3 && this._magicPage < maxMagicPage(this.lastMagics.length)) this._magicPage++;
    };
    this.magUpIcon = new IconSprite(loader, this.page3);
    this.magDownIcon = new IconSprite(loader, this.page3);

    this.control.onMouseMove = () => {
      this.hover = -1;
    };
    this.closeButton = this.addDownButton('state-close', STATE_CLOSE, CLOSE_BUTTON, () => {
      this.control.visible = false;
    });
    this.prevButton = this.addDownButton('state-prev', STATE_PREV, STATE_PREV.image, () => this.turn(-1));
    this.nextButton = this.addDownButton('state-next', STATE_NEXT, STATE_NEXT.image, () => this.turn(1));
    this.page1Text = Array.from({ length: 7 }, () => uiText(this.page1));
    PAGE2_LABELS.forEach((l, i) => setText(uiText(this.page2, SILVER), l, PAGE2_TEXT.x, PAGE2_TEXT.y + PAGE2_TEXT.row * i));
    this.page2Values = PAGE2_LABELS.map(() => uiText(this.page2, SILVER));
    this.nameText = uiText(this.view);
    this.hintName = uiText(this.view, 0xffff00);
    this.hint1 = uiText(this.view);
    this.hint2 = uiText(this.view);
    this.hint3 = uiText(this.view);

    this.syncPageControls();
  }

  get page(): number {
    return this._page;
  }

  set page(next: number) {
    const normalized = ((next % STATE_PAGES) + STATE_PAGES) % STATE_PAGES;
    const changed = normalized !== this._page;
    this._page = normalized;
    this.hover = -1;
    if (changed && normalized === 3) this._magicPage = 0;
    this.syncPageControls();
  }

  get magicPage(): number {
    return this._magicPage;
  }

  /** PageChanged (FState.pas:3529-3549): only the active page's hit controls are enabled. */
  private syncPageControls(): void {
    const onEquip = this._page === 0;
    const onMagic = this._page === 3;
    for (const b of this.slotButtons.values()) b.visible = onEquip;
    for (const b of this.magButtons) b.visible = onMagic;
    this.magUpButton.visible = onMagic;
    this.magDownButton.visible = onMagic;
  }

  private addDownButton(name: string, r: { x: number; y: number; w: number; h: number }, image: number, click: () => void): Button {
    const b = this.control.add(new Button(name, r.x, r.y, r.w, r.h));
    b.onClick = click;
    const sprite = new Sprite();
    sprite.position.set(r.x, r.y);
    sprite.visible = false;
    this.view.addChild(sprite);
    this.downSprites.push({ button: b, sprite });
    void this.loader.frame(PRGUSE, image).then((f) => {
      if (f && !sprite.destroyed) sprite.texture = f.texture;
    });
    return b;
  }

  /** DPrevStateClick / DNextStateClick (FState.pas:3552-3566). */
  turn(step: number): void {
    this.page = (this._page + step + STATE_PAGES) % STATE_PAGES;
  }

  /**
   * Opens `page`, switches to `page` when the window is already open on a different page, or closes it when already
   * open on `page` (ClMain.pas:2052-2060 F10 / F11).
   */
  openPage(page: number): void {
    if (this.control.visible && this._page === page) {
      this.control.visible = false;
      return;
    }
    this.page = page;
    this.control.visible = true;
  }

  /** OpenMyStatus (FState.pas:1872-1876): with `page`, switches to or toggles that page; without, toggles visibility. */
  toggle(page?: number): void {
    if (page !== undefined) {
      this.openPage(page);
      return;
    }
    this.control.visible = !this.control.visible;
    this.syncPageControls();
  }

  update(v: StateView): void {
    if (v.magics !== undefined) {
      this.lastMagics = v.magics;
      this._magicPage = Math.min(this._magicPage, maxMagicPage(this.lastMagics.length));
    }
    this.syncPageControls();
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    for (const d of this.downSprites) d.sprite.visible = d.button.downed;
    this.page0.visible = this._page === 0;
    this.page1.visible = this._page === 1;
    this.page2.visible = this._page === 2;
    this.page3.visible = this._page === 3;
    const O = STATE_PAGE_ORIGIN;
    const bg = [v.sex === 1 ? DOLL_FEMALE : DOLL_MALE, null, PAGE2_BG, PAGE3_BG][this._page];
    this.pageBg.show(PRGUSE, bg, () => O);
    if (this._page === 0) this.drawDoll(v);
    if (this._page === 1) this.drawPage1(v.ability);
    if (this._page === 2) this.drawPage2(v);
    if (this._page === 3) this.drawPage3(this.lastMagics);
    setText(this.nameText, v.name, 0, STATE_NAME.y);
    this.nameText.x = nameX(textWidth(this.nameText));
    this.drawHint(v.me);
  }

  private drawDoll(v: StateView): void {
    const D = DOLL_ORIGIN;
    const atOffset = (f: { offX: number; offY: number }): { x: number; y: number } => ({ x: D.x + f.offX, y: D.y + f.offY });
    this.hair.show(PRGUSE, DOLL_HAIR[v.sex === 1 ? 1 : 0], atOffset);
    [0, 1, 4].forEach((slot, i) => {
      const it = this.inv.use[slot];
      this.dollLayers[i].show(STATE_ITEM_LIB, it ? it.looks : null, atOffset);
    });
    for (const [slot, icon] of this.jewels) {
      const it = this.inv.use[slot];
      const rect = this.slotButtons.get(slot)!;
      icon.show(STATE_ITEM_LIB, it ? it.looks : null, (f) => centred({ x: rect.x, y: rect.y, w: rect.w, h: rect.h }, f.width, f.height));
    }
  }

  private drawPage1(a: Ability | null): void {
    if (!a) return;
    const T = PAGE1_TEXT;
    const rows = [
      `${a.ac.lo}-${a.ac.hi}`, `${a.mac.lo}-${a.mac.hi}`, `${a.dc.lo}-${a.dc.hi}`, `${a.mc.lo}-${a.mc.hi}`, `${a.sc.lo}-${a.sc.hi}`,
      `${a.hp}/${a.maxHp}`, `${a.mp}/${a.maxMp}`,
    ];
    rows.forEach((r, i) => setText(this.page1Text[i], r, T.x, T.y + T.row * i));
  }

  private drawPage2(v: StateView): void {
    const a = v.ability;
    if (!a) return;
    const s = v.sub;
    const T = PAGE2_TEXT;
    const values: [string, boolean][] = [
      [expPercent(a.exp, a.maxExp), false],
      [`${a.weight}/${a.maxWeight}`, a.weight > a.maxWeight],
      [`${a.wearWeight}/${a.maxWearWeight}`, a.wearWeight > a.maxWearWeight],
      [`${a.handWeight}/${a.maxHandWeight}`, a.handWeight > a.maxHandWeight],
      [String(s.hit), false],
      [String(s.speed), false],
      [`+${s.antiMagic * 10}%`, false],
      [`+${s.antiPoison * 10}%`, false],
      [`+${s.poisonRecover * 10}%`, false],
      [`+${s.healthRecover * 10}%`, false],
      [`+${s.spellRecover * 10}%`, false],
    ];
    values.forEach(([text, red], i) => setText(this.page2Values[i], text, T.valueX, T.y + T.row * i, red ? RED : SILVER));
  }

  /** FState.pas:3049-3122, 3644-3669: 5 skills per MagicPage on Prguse[383]. */
  private drawPage3(magics: readonly ClientMagic[]): void {
    this._magicPage = Math.min(this._magicPage, maxMagicPage(magics.length));
    this.magUpIcon.show(
      PRGUSE,
      this.magUpButton.downed ? STATE_MAG_UP.image + 1 : STATE_MAG_UP.image,
      () => ({ x: STATE_MAG_UP.x, y: STATE_MAG_UP.y }),
    );
    this.magDownIcon.show(
      PRGUSE,
      this.magDownButton.downed ? STATE_MAG_DOWN.image + 1 : STATE_MAG_DOWN.image,
      () => ({ x: STATE_MAG_DOWN.x, y: STATE_MAG_DOWN.y }),
    );

    const top = this._magicPage * MAG_PER_PAGE;
    for (let m = 0; m < MAG_PER_PAGE; m++) {
      const row = this.magRows[m];
      const magic = magics[top + m];
      if (!magic) {
        row.iconKey = '';
        row.iconSeq++;
        row.directIcon.visible = false;
        row.lvIcon.show(PRGUSE, null, () => ({ x: 0, y: 0 }));
        row.expIcon.show(PRGUSE, null, () => ({ x: 0, y: 0 }));
        row.keyBadge.show(PRGUSE, null, () => ({ x: 0, y: 0 }));
        row.keyLetter.visible = false;
        row.nameText.visible = false;
        row.lvText.visible = false;
        row.trainText.visible = false;
        continue;
      }

      const downed = this.magButtons[m].downed;
      this.showMagicIcon(row, magic.def.effect, downed, MAG_ICON_X, MAG_ICON_Y[m]);

      const yOff = m * MAG_ROW_STEP;
      setText(row.nameText, magic.def.name, MAG_NAME_POS.x, MAG_NAME_POS.y + yOff, SILVER);
      row.nameText.visible = true;

      row.lvIcon.show(PRGUSE, MAG_LV_ICON, () => ({ x: MAG_LV_ICON_POS.x, y: MAG_LV_ICON_POS.y + yOff }), String(m));
      const lv = magic.level >= 0 && magic.level <= 3 ? magic.level : 0;
      setText(row.lvText, String(lv), MAG_LV_TEXT_POS.x, MAG_LV_TEXT_POS.y + yOff, SILVER);
      row.lvText.visible = true;

      row.expIcon.show(PRGUSE, MAG_EXP_ICON, () => ({ x: MAG_EXP_ICON_POS.x, y: MAG_EXP_ICON_POS.y + yOff }), String(m));
      setText(row.trainText, magicTrainText(magic), MAG_TRAIN_TEXT_POS.x, MAG_TRAIN_TEXT_POS.y + yOff, SILVER);
      row.trainText.visible = true;

      row.keyBadge.show(PRGUSE, magicKeyBadge(magic.key), () => ({ x: MAG_KEY_BADGE_POS.x, y: MAG_KEY_BADGE_POS.y + yOff }), String(m));
      const letter = isLetterKey(magic.key) ? keyLabel(magic.key) : '';
      setText(row.keyLetter, letter, MAG_KEY_BADGE_POS.x + 4, MAG_KEY_BADGE_POS.y + yOff + 2, 0xffff00);
      row.keyLetter.visible = letter !== '';
    }
  }

  private showMagicIcon(row: MagicRow, effect: number, downed: boolean, x: number, y: number): void {
    if (this.magicon) {
      const idx = magicIconIndex(effect, downed, (i) => Boolean(this.magicon!.frame(i)));
      const f = this.magicon.frame(idx);
      row.iconKey = '';
      row.iconSeq++;
      if (f) {
        row.directIcon.texture = f.texture;
        row.directIcon.position.set(x, y);
        row.directIcon.visible = true;
      } else {
        row.directIcon.visible = false;
      }
      return;
    }

    const idx = magicIconIndex(effect, downed);
    const key = `${idx}@${x},${y}`;
    if (key === row.iconKey) return;
    row.iconKey = key;
    const mine = ++row.iconSeq;
    const upIdx = effect * 2;
    void this.loader.frame(MAGICON_LIB, idx).then(async (f) => {
      const resolved = f ?? (idx !== upIdx ? await this.loader.frame(MAGICON_LIB, upIdx) : null);
      if (mine !== row.iconSeq || row.directIcon.destroyed) return;
      if (!resolved) {
        row.directIcon.visible = false;
        return;
      }
      row.directIcon.texture = resolved.texture;
      row.directIcon.position.set(x, y);
      row.directIcon.visible = true;
    }, () => {});
  }

  /** FState.pas:3124-3153: the hint of g_MouseStateItem at (37, 272) on page 0 only, white, red when Dura = 0. */
  private drawHint(me: HintSelf): void {
    const it = this._page === 0 && this.hover >= 0 ? this.inv.use[this.hover] : null;
    const texts = [this.hintName, this.hint1, this.hint2, this.hint3];
    if (!it) {
      for (const t of texts) t.visible = false;
      return;
    }
    for (const t of texts) t.visible = true;
    const h = itemHint(it, me);
    const color = it.dura === 0 ? RED : 0xffffff;
    const H = STATE_HINT;
    setText(this.hintName, h.name, H.x, H.y);
    setText(this.hint1, h.line1, H.x + textWidth(this.hintName), H.y, color);
    setText(this.hint2, h.line2, H.x, H.y + H.line, color);
    setText(this.hint3, h.line3, H.x, H.y + 2 * H.line, color);
  }
}
