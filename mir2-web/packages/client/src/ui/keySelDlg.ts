// The skill hotkey dialog DKeySelDlg (MirClient/FState.pas:1452-1492 layout, 3671-3701 DStMag1Click, 5473-5603
// SetMagicKeyDlg / DKeySelDlgDirectPaint / DKsF1DirectPaint / DKsF1Click / DKsOkClick): Prguse[229] centred on 800 x 600,
// skill icon MagIcon[effect * 2] at (51, 28), title at (95, 38), F1..F8 buttons at y = 83, None at (299, 83) and OK at
// (220, 129).
import { Container, Sprite, type Text } from 'pixi.js';
import type { ClientMagic } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import { IconSprite, setText, uiText } from './iconSprite';
import type { LoadedLibrary } from './stateWindow';
import {
  KEYSEL_BG, KEYSEL_BTN_Y, KEYSEL_F_IMAGES, KEYSEL_F_X, keyselFRect, KEYSEL_ICON, KEYSEL_NONE, KEYSEL_OK, KEYSEL_TITLE,
  KEYSEL_WINDOW, MAGICON_LIB, PRGUSE,
} from './uiLayout';
import { isBindableKey, isLetterKey, keyLabel, letterCode, RESERVED_LETTERS } from './spellKeys';
import { Button, Control } from './widgets';

const SILVER = 0xc0c0c0;
const YELLOW = 0xffff00;
/** Not Delphi: the letter-key line under the F buttons (left of OK). */
const LETTER_TEXT = { x: 34, y: 137 };

export interface KeySelDlgOptions {
  magicon?: LoadedLibrary;
  getMagics?: () => readonly ClientMagic[];
  onMagicKeyChange?: (magicId: number, key: number) => void;
  onConfirm?: (target: ClientMagic, key: number) => void;
}

/**
 * DStMag1Click (FState.pas:3685-3698): when binding `selectedKey` ('1'..'8', 0x31..0x38, or a free letter 'A'..'Z',
 * see spellKeys.ts), first clear any other skill with the same key (sending key = 0), then assign `selectedKey` to
 * `target` and notify `onMagicKeyChange`.
 */
export function applyMagicKey(
  magics: readonly ClientMagic[],
  target: ClientMagic,
  selectedKey: number,
  onMagicKeyChange?: (magicId: number, key: number) => void,
): void {
  const key = isBindableKey(selectedKey) ? selectedKey : 0;
  if (key !== 0) {
    for (const other of magics) {
      if (other !== target && other.def.id !== target.def.id && other.key === key) {
        other.key = 0;
        onMagicKeyChange?.(other.def.id, 0);
      }
    }
  }
  const inList = magics.find((m) => m.def.id === target.def.id);
  if (inList && inList !== target) inList.key = key;
  target.key = key;
  onMagicKeyChange?.(target.def.id, key);
}

export class KeySelDlg {
  readonly view = new Container();
  readonly control = new Control('keysel', KEYSEL_WINDOW.x, KEYSEL_WINDOW.y, KEYSEL_WINDOW.w, KEYSEL_WINDOW.h);
  readonly fButtons: readonly Button[];
  readonly noneButton: Button;
  readonly okButton: Button;
  selectedKey = 0;
  target: ClientMagic | null = null;
  magicon?: LoadedLibrary;
  getMagics?: () => readonly ClientMagic[];
  onMagicKeyChange?: (magicId: number, key: number) => void;
  onConfirm?: (target: ClientMagic, key: number) => void;
  private openMagics: readonly ClientMagic[] | null = null;
  private readonly directIcon = new Sprite();
  private readonly asyncIcon: IconSprite;
  private readonly titleText: Text;
  private readonly letterText: Text;
  private readonly fIcons: IconSprite[];
  private readonly noneIcon: IconSprite;
  private readonly okIcon: IconSprite;

  constructor(private readonly loader: LibraryLoader, opts: KeySelDlgOptions = {}) {
    this.magicon = opts.magicon;
    this.getMagics = opts.getMagics;
    this.onMagicKeyChange = opts.onMagicKeyChange;
    this.onConfirm = opts.onConfirm;

    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, KEYSEL_BG, () => ({ x: 0, y: 0 }));

    this.directIcon.visible = false;
    this.view.addChild(this.directIcon);
    this.asyncIcon = new IconSprite(loader, this.view);
    this.titleText = uiText(this.view, SILVER);
    this.letterText = uiText(this.view, YELLOW);

    const fButtons: Button[] = [];
    this.fIcons = [];
    for (let i = 0; i < KEYSEL_F_X.length; i++) {
      const r = keyselFRect(i);
      const b = this.control.add(new Button(`keysel-f${i + 1}`, r.x, r.y, r.w, r.h));
      const key = 0x31 + i;
      b.onClick = () => {
        this.selectedKey = key;
      };
      fButtons.push(b);
      this.fIcons.push(new IconSprite(loader, this.view));
    }
    this.fButtons = fButtons;

    this.noneButton = this.control.add(new Button('keysel-none', KEYSEL_NONE.x, KEYSEL_NONE.y, KEYSEL_NONE.w, KEYSEL_NONE.h));
    this.noneButton.onClick = () => {
      this.selectedKey = 0;
    };
    this.noneIcon = new IconSprite(loader, this.view);

    this.okButton = this.control.add(new Button('keysel-ok', KEYSEL_OK.x, KEYSEL_OK.y, KEYSEL_OK.w, KEYSEL_OK.h));
    this.okButton.onClick = () => this.confirm();
    this.okIcon = new IconSprite(loader, this.view);
  }

  /** DKsOkClick: binds the selected key and closes. */
  confirm(): void {
    const target = this.target;
    const selectedKey = this.selectedKey;
    const magics = this.getMagics?.() ?? this.openMagics ?? [];
    this.hide();
    if (target) {
      applyMagicKey(magics, target, selectedKey, this.onMagicKeyChange);
      this.onConfirm?.(target, selectedKey);
    }
  }

  /**
   * Not Delphi: a key press while the dialog is open. A free letter selects it, Enter confirms, Escape closes.
   * Returns true when the dialog used the key.
   */
  pressKey(eventKey: string, eventCode?: string): boolean {
    if (!this.control.visible) return false;
    if (eventKey === 'Enter') {
      this.confirm();
      return true;
    }
    if (eventKey === 'Escape') {
      this.hide();
      return true;
    }
    const code = letterCode(eventKey, eventCode);
    if (code !== null && isLetterKey(code)) this.selectedKey = code;
    return code !== null;
  }

  /** SetMagicKeyDlg (FState.pas:5473-5484): open for `magic` with its current key selected. */
  open(magic: ClientMagic, magics?: readonly ClientMagic[]): void {
    this.target = magic;
    if (magics !== undefined) this.openMagics = magics;
    this.selectedKey = isBindableKey(magic.key) ? magic.key : 0;
    this.control.visible = true;
  }

  /** DKsOkClick (FState.pas:5579-5582): hide the dialog. */
  hide(): void {
    this.control.visible = false;
    this.target = null;
    this.openMagics = null;
  }

  close(): void {
    this.hide();
  }

  update(): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible || !this.target) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());

    const iconIdx = this.target.def.effect * 2;
    if (this.magicon) {
      this.asyncIcon.show(MAGICON_LIB, null, () => KEYSEL_ICON);
      const f = this.magicon.frame(iconIdx);
      if (f) {
        this.directIcon.texture = f.texture;
        this.directIcon.position.set(KEYSEL_ICON.x, KEYSEL_ICON.y);
        this.directIcon.visible = true;
      } else {
        this.directIcon.visible = false;
      }
    } else {
      this.directIcon.visible = false;
      this.asyncIcon.show(MAGICON_LIB, iconIdx, () => KEYSEL_ICON);
    }

    setText(this.titleText, `${this.target.def.name} 快捷键盘设置为.`, KEYSEL_TITLE.x, KEYSEL_TITLE.y, SILVER);

    for (let i = 0; i < KEYSEL_F_X.length; i++) {
      const active = this.selectedKey === 0x31 + i || this.fButtons[i].downed;
      this.fIcons[i].show(PRGUSE, active ? KEYSEL_F_IMAGES[i] : null, () => ({ x: KEYSEL_F_X[i], y: KEYSEL_BTN_Y }));
    }

    const noneActive = this.selectedKey === 0 || this.noneButton.downed;
    this.noneIcon.show(PRGUSE, noneActive ? KEYSEL_NONE.image : null, () => ({ x: KEYSEL_NONE.x, y: KEYSEL_NONE.y }));

    const letter = isLetterKey(this.selectedKey) ? keyLabel(this.selectedKey) : '';
    const hint = letter ? `字母键: ${letter}` : `或按字母键 (${RESERVED_LETTERS.split('').join(' ')} 除外)`;
    setText(this.letterText, hint, LETTER_TEXT.x, LETTER_TEXT.y, letter ? YELLOW : SILVER);

    this.okIcon.show(
      PRGUSE,
      this.okButton.downed ? KEYSEL_OK.image : KEYSEL_OK.upImage,
      () => ({ x: KEYSEL_OK.x, y: KEYSEL_OK.y }),
    );
  }
}
