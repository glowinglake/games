// Group dialog DGroupDlg (MirClient/FState.pas:1521-1544 layout, 5651-5780 paint/buttons/members):
// Prguse[120] centred at (262, 179), allow-group checkbox Prguse[121/122] at (20, 18), create/add/del buttons
// Prguse[123/124/125] at y = 202, close Prguse[371] at (260, 0). Leader at (28, 80); rest in 2 columns from y = 96.
import { Container, Sprite, type Text } from 'pixi.js';
import { GROUP_MAX } from '@mir2/shared/game/shop';
import type { LibraryLoader } from '../assets/libLoader';
import { IconSprite, setText, uiText } from './iconSprite';
import {
  CLOSE_BUTTON, GROUP_ADD, GROUP_ALLOW, GROUP_BG, GROUP_CLOSE, GROUP_CREATE, GROUP_DEL, GROUP_WINDOW, PRGUSE,
} from './uiLayout';
import { Button, Control } from './widgets';

export interface GroupHandlers {
  onToggleAllow?: (allow: boolean) => void;
  onCreateGroup?: () => void;
  onAddMember?: () => void;
  onDeleteMember?: () => void;
  onClose?: () => void;
}

const SILVER = 0xc0c0c0;
const LEADER_POS = { x: 28, y: 80 };
const MEMBER_START_Y = 96;
const MEMBER_COL_W = 100;
const MEMBER_ROW_H = 16;

export function groupMemberPos(index: number): { x: number; y: number } {
  if (index === 0) return { x: LEADER_POS.x, y: LEADER_POS.y };
  const n = index - 1;
  return {
    x: LEADER_POS.x + (n % 2) * MEMBER_COL_W,
    y: MEMBER_START_Y + Math.floor(n / 2) * MEMBER_ROW_H,
  };
}

export class GroupWindow {
  readonly view = new Container();
  readonly control = new Control('group', GROUP_WINDOW.x, GROUP_WINDOW.y, GROUP_WINDOW.w, GROUP_WINDOW.h);
  readonly allowButton: Button;
  readonly createButton: Button;
  readonly addButton: Button;
  readonly delButton: Button;
  readonly closeButton: Button;
  readonly memberTexts: readonly Text[];
  allowGroup = false;
  members: string[] = [];
  private readonly allowIcon: IconSprite;
  private readonly downSprites: { button: Button; sprite: Sprite }[] = [];

  constructor(private readonly loader: LibraryLoader, private readonly handlers: GroupHandlers = {}) {
    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, GROUP_BG, () => ({ x: 0, y: 0 }));

    this.allowButton = this.control.add(
      new Button('group-allow', GROUP_ALLOW.x, GROUP_ALLOW.y, GROUP_ALLOW.w, GROUP_ALLOW.h),
    );
    this.allowButton.onClick = () => {
      const next = !this.allowGroup;
      this.allowGroup = next;
      this.handlers.onToggleAllow?.(next);
    };
    this.allowIcon = new IconSprite(loader, this.view);

    this.createButton = this.addDownButton('group-create', GROUP_CREATE, GROUP_CREATE.image, () => {
      if (this.members.length === 0) this.handlers.onCreateGroup?.();
    });
    this.addButton = this.addDownButton('group-add', GROUP_ADD, GROUP_ADD.image, () => {
      if (this.members.length > 0) this.handlers.onAddMember?.();
    });
    this.delButton = this.addDownButton('group-del', GROUP_DEL, GROUP_DEL.image, () => {
      if (this.members.length > 0) this.handlers.onDeleteMember?.();
    });
    this.closeButton = this.addDownButton('group-close', GROUP_CLOSE, CLOSE_BUTTON, () => this.close());

    this.memberTexts = Array.from({ length: GROUP_MAX }, () => {
      const t = uiText(this.view, SILVER);
      t.visible = false;
      return t;
    });
  }

  /** ToggleShowGroupDlg (FState.pas:5661-5664). */
  toggle(): void {
    this.control.visible = !this.control.visible;
  }

  close(): void {
    const wasOpen = this.control.visible;
    this.control.visible = false;
    if (wasOpen) this.handlers.onClose?.();
  }

  isOpen(): boolean {
    return this.control.visible;
  }

  setAllowGroup(v: boolean): void {
    this.allowGroup = v;
  }

  setMembers(list: readonly string[]): void {
    this.members = [...list];
  }

  update(): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());

    const allowImage = this.allowButton.downed
      ? GROUP_ALLOW.offImage
      : this.allowGroup
        ? GROUP_ALLOW.onImage
        : GROUP_ALLOW.offImage;
    this.allowIcon.show(PRGUSE, allowImage, () => ({ x: GROUP_ALLOW.x, y: GROUP_ALLOW.y }));

    for (const d of this.downSprites) d.sprite.visible = d.button.downed;

    for (let i = 0; i < this.memberTexts.length; i++) {
      const t = this.memberTexts[i];
      const name = this.members[i];
      if (!name) {
        t.visible = false;
        continue;
      }
      const p = groupMemberPos(i);
      t.visible = true;
      setText(t, name, p.x, p.y, SILVER);
    }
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
}
