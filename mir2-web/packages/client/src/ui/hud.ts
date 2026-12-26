// The M3/M4/M5/M6 screen widgets in one place: the bottom board, the bag window, the state window
// (equipment/stats/skills), DKeySelDlg, M5 dialogs (DMerchantDlg, DMenuDlg, DSellDlg, DGroupDlg), M6
// dialogs & HUD (DDealDlg, DGuildDlg, DMiniMap, SM_AREASTATE & AttackMode), their z-order (g_DWinMan),
// and the item on the cursor (ClMain.pas:1646-1667).
import { Container, Sprite, type Text } from 'pixi.js';
import { AREA_FIGHT, AREA_FREEPK, AREA_SAFE } from '@mir2/shared/protocol/idents';
import type { ClientItem, ClientMagic, GoodsEntry } from '@mir2/shared/protocol/bodies';
import type { GuildRankEntry } from '@mir2/shared/protocol/bodies';
import type { MarketRow } from '@mir2/shared/protocol/market';
import type { LibraryLoader } from '../assets/libLoader';
import type { Inventory } from '../game/inventory';
import { BagWindow, type BagHandlers } from './bagWindow';
import { BeltBar } from './beltBar';
import { DealDlg } from './dealDlg';
import { GroupWindow } from './groupWindow';
import { GuildDlg } from './guildDlg';
import { IconSprite, setText, uiText } from './iconSprite';
import type { HintSelf } from './itemHint';
import { KeySelDlg } from './keySelDlg';
import { MenuDlg } from './menuDlg';
import { MerchantDlg } from './merchantDlg';
import { type MiniMapActorDot, MiniMapView } from './miniMapView';
import type { Overlay } from './overlay';
import { PriceBox } from './priceBox';
import { SellDlg, type SellMode } from './sellDlg';
import { StateWindow, type LoadedLibrary, type StateView } from './stateWindow';
import { UserStateWindow } from './userStateWindow';
import {
  AREA_ICON_FIGHT, AREA_ICON_SAFE, ATTACK_MODE_BUTTON, BAG_BUTTON, BAG_DEFAULT_POS, BAG_MERCHANT_POS, BOARD,
  GROUP_BUTTON, GUILD_BUTTON, ITEMS_LIB, LOGOUT_BUTTON, MAGIC_BUTTON, MINIMAP_BUTTON, PRGUSE, STATE_BUTTON,
  TRADE_BUTTON,
} from './uiLayout';
import { Button, Control, UiManager } from './widgets';

export type { LoadedLibrary };

export interface HudOptions {
  magicon?: LoadedLibrary;
  /** For the market price box's edit (ui/priceBox.ts); without it the box is not made. */
  overlay?: Overlay;
  onMagicKeyChange?: (magicId: number, key: number) => void;
}

export interface HudHandlers extends BagHandlers, HudOptions {
  beltClick(idx: number): void;
  beltDblClick(idx: number): void;
  stateSlot(slot: number): void;
  logout(): void;
  merchantSelect?: (npcId: number, cmd: string) => void;
  merchantClose?: () => void;
  menuSelectGoods?: (npcId: number, row: GoodsEntry) => void;
  menuMakeDrug?: (npcId: number, itemName: string) => void;
  menuGetDetail?: (npcId: number, itemName: string, topLine: number) => void;
  menuBuyDetail?: (npcId: number, item: ClientItem) => void;
  menuTakeBackStorage?: (npcId: number, item: ClientItem) => void;
  menuRequestDetailPage?: (npcId: number, itemName: string, newTopLine: number) => void;
  marketBuy?: (npcId: number, row: MarketRow, kind: number, page: number) => void;
  marketTakeBack?: (npcId: number, row: MarketRow) => void;
  marketPage?: (npcId: number, kind: number, page: number) => void;
  menuClose?: () => void;
  sellQueryPrice?: (mode: SellMode, npcId: number, item: ClientItem) => void;
  sellConfirm?: (mode: SellMode, npcId: number, item: ClientItem) => void;
  sellClose?: () => void;
  groupToggleAllow?: (allow: boolean) => void;
  groupCreate?: () => void;
  groupAdd?: () => void;
  groupDelete?: () => void;
  groupClose?: () => void;
  dealTry?: () => void;
  dealAddItem?: (item: ClientItem) => void;
  dealClickGold?: () => void;
  dealConfirm?: () => void;
  dealCancel?: () => void;
  guildToggle?: () => void;
  guildHome?: () => void;
  guildList?: () => void;
  guildAddMem?: () => void;
  guildDelMem?: () => void;
  guildEditNotice?: (notices: readonly string[]) => void;
  guildEditGrade?: (ranks: readonly GuildRankEntry[]) => void;
  guildAlly?: () => void;
  guildBreakAlly?: () => void;
  guildWar?: () => void;
  requestMiniMap?: () => void;
  cycleAttackMode?: () => void;
}

export interface HudView {
  gold: number;
  me: HintSelf;
  state: StateView;
  mouse: { x: number; y: number };
  magics?: readonly ClientMagic[];
  self?: { x: number; y: number; name: string } | null;
  actors?: readonly MiniMapActorDot[];
  groupMembers?: ReadonlySet<string>;
  now?: number;
}

const MAP_POS = { x: 8, y: 600 - 20 } as const;
/** Delphi Canvas.Font.Size 10 (points) at 96 dpi. */
const MAP_POS_FONT_SIZE = 13;

/** DrawScrn.pas:557 text: map title, a space, then `x:y`. */
export function mapPositionLabel(title: string, x: number, y: number): string {
  return `${title} ${x}:${y}`;
}

export class Hud {
  readonly ui = new UiManager();
  /** Board sprites & minimap, then the windows (re-sorted to the z-order), then the cursor item. */
  readonly view = new Container();
  readonly board = new Control('board', BOARD.x, BOARD.y, BOARD.w, BOARD.h);
  readonly attackModeBadge: Button;
  readonly bag: BagWindow;
  readonly belt: BeltBar;
  readonly state: StateWindow;
  /** DUserState1: another player's equipment (Ctrl + right-click). */
  readonly userState: UserStateWindow;
  readonly keySel: KeySelDlg;
  readonly merchant: MerchantDlg;
  readonly menu: MenuDlg;
  /** Market 寄售 price box (null without HudOptions.overlay). */
  readonly priceBox: PriceBox | null;
  readonly sell: SellDlg;
  readonly group: GroupWindow;
  readonly deal: DealDlg;
  readonly guild: GuildDlg;
  readonly miniMap: MiniMapView;
  onMagicKeyChange?: (magicId: number, key: number) => void;
  private _magicon?: LoadedLibrary;
  private lastMagics: readonly ClientMagic[] = [];
  private areaStateMask = 0;
  private attackModeLabel = '[攻击模式: 全体攻击]';
  private readonly boardLayer = new Container();
  private readonly areaFightIcon: IconSprite;
  private readonly areaSafeIcon: IconSprite;
  private readonly siegeAreaText: Text;
  private readonly attackModeText: Text;
  private readonly windowLayer = new Container();
  /** DrawHint text drawn over the windows (ClMain.pas:1629-1632 DrawScreen, DWinMan, DrawScreenTop, DrawHint). */
  private readonly topLayer = new Container();
  private readonly mapPosText: Text;
  private mapTitle = '';
  private readonly cursorLayer = new Container();
  private readonly cursor: IconSprite;
  private readonly cursorName;
  private readonly downSprites: { button: Button; up: Sprite | null; down: Sprite }[] = [];

  constructor(loader: LibraryLoader, private readonly inv: Inventory, h: HudHandlers, opts: HudOptions = {}) {
    this._magicon = opts.magicon ?? h.magicon;
    this.onMagicKeyChange = opts.onMagicKeyChange ?? h.onMagicKeyChange;

    this.miniMap = new MiniMapView(loader, () => h.requestMiniMap?.());
    this.view.addChild(this.boardLayer, this.miniMap.view, this.windowLayer, this.topLayer, this.cursorLayer);
    this.mapPosText = uiText(this.topLayer, 0xffffff, MAP_POS_FONT_SIZE);
    this.topLayer.addChild(this.miniMap.fullView); // the full region map covers the windows and the map title
    this.mapPosText.style.stroke = { color: 0x000000, width: 2 };
    this.mapPosText.visible = false;

    this.attackModeBadge = new Button(
      'attack-mode-button',
      ATTACK_MODE_BUTTON.x,
      ATTACK_MODE_BUTTON.y,
      ATTACK_MODE_BUTTON.w,
      ATTACK_MODE_BUTTON.h,
    );
    this.attackModeBadge.onClick = () => h.cycleAttackMode?.();
    this.ui.add(this.attackModeBadge);
    this.ui.add(this.board);
    this.belt = new BeltBar(loader, inv, this.board, { click: h.beltClick, dblClick: h.beltDblClick });
    this.boardLayer.addChild(this.belt.view);

    this.areaFightIcon = new IconSprite(loader, this.boardLayer);
    this.areaSafeIcon = new IconSprite(loader, this.boardLayer);
    this.siegeAreaText = uiText(this.boardLayer, 0xffffff);
    this.siegeAreaText.style.stroke = { color: 0x000000, width: 2 };
    this.attackModeText = uiText(this.boardLayer, 0xffff99);
    this.attackModeText.style.stroke = { color: 0x000000, width: 2 };

    this.bag = new BagWindow(loader, inv, h);
    this.ui.add(this.bag.control);

    this.keySel = new KeySelDlg(loader, {
      magicon: this._magicon,
      getMagics: () => this.lastMagics,
      onMagicKeyChange: (magicId, key) => this.onMagicKeyChange?.(magicId, key),
    });

    this.state = new StateWindow(loader, inv, h.stateSlot, {
      magicon: this._magicon,
      onMagicClick: (m) => {
        this.keySel.open(m, this.lastMagics);
        this.ui.toFront(this.keySel.control);
      },
    });
    this.merchant = new MerchantDlg(loader, {
      onSelect: (npcId, cmd) => h.merchantSelect?.(npcId, cmd),
      onClose: () => {
        this.menu.close();
        this.sell.close();
        this.bag.setPosition(BAG_DEFAULT_POS.x, BAG_DEFAULT_POS.y);
        h.merchantClose?.();
      },
    });
    this.menu = new MenuDlg(loader, {
      onSelectGoods: (npcId, row) => h.menuSelectGoods?.(npcId, row),
      onMakeDrug: (npcId, itemName) => h.menuMakeDrug?.(npcId, itemName),
      onGetDetail: (npcId, itemName, topLine) => h.menuGetDetail?.(npcId, itemName, topLine),
      onBuyDetail: (npcId, item) => h.menuBuyDetail?.(npcId, item),
      onTakeBackStorage: (npcId, item) => h.menuTakeBackStorage?.(npcId, item),
      onRequestDetailPage: (npcId, itemName, newTopLine) => h.menuRequestDetailPage?.(npcId, itemName, newTopLine),
      onMarketBuy: (npcId, row, kind, page) => h.marketBuy?.(npcId, row, kind, page),
      onMarketTakeBack: (npcId, row) => h.marketTakeBack?.(npcId, row),
      onMarketPage: (npcId, kind, page) => h.marketPage?.(npcId, kind, page),
      onClose: () => h.menuClose?.(),
    });
    const overlay = opts.overlay ?? h.overlay;
    this.priceBox = overlay ? new PriceBox(loader, overlay) : null;
    this.sell = new SellDlg(loader, inv, {
      onQueryPrice: (mode, npcId, item) => h.sellQueryPrice?.(mode, npcId, item),
      onConfirm: (mode, npcId, item) => h.sellConfirm?.(mode, npcId, item),
      onClose: () => h.sellClose?.(),
    });
    this.group = new GroupWindow(loader, {
      onToggleAllow: (allow) => h.groupToggleAllow?.(allow),
      onCreateGroup: () => h.groupCreate?.(),
      onAddMember: () => h.groupAdd?.(),
      onDeleteMember: () => h.groupDelete?.(),
      onClose: () => h.groupClose?.(),
    });
    this.deal = new DealDlg(loader, inv, {
      onAddItem: (item) => h.dealAddItem?.(item),
      onClickGold: () => h.dealClickGold?.(),
      onConfirm: () => h.dealConfirm?.(),
      onCancel: () => h.dealCancel?.(),
    });
    this.guild = new GuildDlg(loader, {
      onHome: () => h.guildHome?.(),
      onMemberList: () => h.guildList?.(),
      onAddMember: () => h.guildAddMem?.(),
      onDeleteMember: () => h.guildDelMem?.(),
      onEditNotice: (notices) => h.guildEditNotice?.(notices),
      onEditGrade: (ranks) => h.guildEditGrade?.(ranks),
      onAlly: () => h.guildAlly?.(),
      onBreakAlly: () => h.guildBreakAlly?.(),
      onWar: () => h.guildWar?.(),
    });
    this.userState = new UserStateWindow(loader);
    this.ui.add(this.state.control);
    this.ui.add(this.userState.control);
    this.ui.add(this.keySel.control);
    this.ui.add(this.merchant.control);
    this.ui.add(this.menu.control);
    this.ui.add(this.sell.control);
    this.ui.add(this.group.control);
    this.ui.add(this.deal.control);
    this.ui.add(this.guild.control);
    if (this.priceBox) this.ui.add(this.priceBox.control);
    // FState.dfm Floating = True (DItemBag, DStateWin, DKeySelDlg, DGroupDlg, DDealDlg, DGuildDlg): drag by the window.
    for (const c of [this.bag.control, this.state.control, this.userState.control, this.keySel.control, this.group.control, this.deal.control, this.guild.control]) {
      c.floating = true;
    }
    this.windowLayer.addChild(
      this.bag.view,
      this.state.view,
      this.userState.view,
      this.keySel.view,
      this.merchant.view,
      this.menu.view,
      this.sell.view,
      this.group.view,
      this.deal.view,
      this.guild.view,
    );
    if (this.priceBox) this.windowLayer.addChild(this.priceBox.view);

    // DMyState / DMyBag / DMyMagic draw their image only while pressed; DBot* draw normal + pressed (image + 1).
    this.boardButton(loader, 'state-button', STATE_BUTTON, false, () => {
      this.state.toggle();
      if (this.state.control.visible) this.ui.toFront(this.state.control);
    });
    this.boardButton(loader, 'bag-button', BAG_BUTTON, false, () => {
      this.bag.toggle();
      if (this.bag.control.visible) this.ui.toFront(this.bag.control);
    });
    this.boardButton(loader, 'magic-button', MAGIC_BUTTON, false, () => {
      this.state.openPage(3);
      if (this.state.control.visible) this.ui.toFront(this.state.control);
    });
    this.boardButton(loader, 'minimap-button', MINIMAP_BUTTON, true, () => this.miniMap.cycleMode());
    this.boardButton(loader, 'trade-button', TRADE_BUTTON, true, () => h.dealTry?.());
    this.boardButton(loader, 'guild-button', GUILD_BUTTON, true, () => h.guildToggle?.());
    this.boardButton(loader, 'group-button', GROUP_BUTTON, true, () => {
      this.group.toggle();
      if (this.group.control.visible) this.ui.toFront(this.group.control);
    });
    this.boardButton(loader, 'logout-button', LOGOUT_BUTTON, true, () => h.logout());
    this.cursor = new IconSprite(loader, this.cursorLayer);
    this.cursorName = uiText(this.cursorLayer, 0xffff00);
  }

  /** SM_MAPDESCRIPTION title (ClMain.pas:5820-5829 g_sMapTitle). */
  setMapTitle(title: string): void {
    this.mapTitle = title;
  }

  /** The bottom-left `title x:y` text, or '' when it is not shown. */
  get mapPosition(): string {
    return this.mapPosText.visible ? this.mapPosText.text : '';
  }

  setAreaState(mask: number): void {
    this.areaStateMask = mask;
  }

  getAreaState(): number {
    return this.areaStateMask;
  }

  setAttackMode(modeLabel: string): void {
    this.attackModeLabel = modeLabel;
  }

  getAttackMode(): string {
    return this.attackModeLabel;
  }

  get magicon(): LoadedLibrary | undefined {
    return this._magicon;
  }

  set magicon(lib: LoadedLibrary | undefined) {
    this._magicon = lib;
    this.state.magicon = lib;
    this.keySel.magicon = lib;
  }

  private boardButton(loader: LibraryLoader, name: string, r: { x: number; y: number; w: number; h: number; image: number }, upImage: boolean, click: () => void): void {
    const b = this.board.add(new Button(name, r.x, r.y, r.w, r.h));
    b.onClick = click;
    const at = (s: Sprite): Sprite => {
      s.position.set(this.board.x + r.x, this.board.y + r.y);
      s.visible = false;
      this.boardLayer.addChild(s);
      return s;
    };
    const up = upImage ? at(new Sprite()) : null;
    const down = at(new Sprite());
    void loader.frame(PRGUSE, r.image).then((f) => {
      if (f && up && !up.destroyed) up.texture = f.texture;
      if (f && !upImage && !down.destroyed) down.texture = f.texture;
    });
    if (upImage) {
      void loader.frame(PRGUSE, r.image + 1).then((f) => {
        if (f && !down.destroyed) down.texture = f.texture;
      });
    }
    this.downSprites.push({ button: b, up, down });
  }

  /** The window and control under a point; true when the map below must not get the event. */
  /** SM_MERCHANTSAY: opens the NPC dialog and moves the bag beside it (BAG_MERCHANT_POS; closing moves it back). */
  openMerchant(npcId: number, npcName: string, text: string): void {
    this.merchant.open(npcId, npcName, text);
    this.bag.setPosition(BAG_MERCHANT_POS.x, BAG_MERCHANT_POS.y);
  }

  covers(x: number, y: number): boolean {
    return this.ui.covers(x, y);
  }

  update(v: HudView): void {
    for (const d of this.downSprites) {
      if (d.up) d.up.visible = !d.button.downed;
      d.down.visible = d.button.downed;
    }
    if (!this.ui.covers(v.mouse.x, v.mouse.y)) {
      this.bag.hover = -1;
      this.belt.hover = -1;
      this.state.hover = -1;
      this.userState.hover = -1;
    } else if (this.ui.hit(v.mouse.x, v.mouse.y)?.name.startsWith('belt-') !== true) {
      this.belt.hover = -1;
    }
    const magics = v.magics ?? v.state.magics ?? [];
    this.lastMagics = magics;
    this.belt.update();
    this.bag.update(v.gold, v.me, this.belt.hover);
    this.state.update(v.state.magics !== undefined ? v.state : { ...v.state, magics });
    this.userState.update(v.me);
    this.keySel.update();
    this.merchant.update();
    this.menu.update(v.me);
    this.priceBox?.update();
    this.sell.update();
    this.group.update();
    this.deal.update(v.me, v.state.name);
    this.guild.update();
    this.miniMap.update(v.self ?? null, v.actors ?? [], v.groupMembers ?? new Set(), v.now ?? 0, this.mapTitle);

    const mmShown = this.miniMap.mode > 0 && this.miniMap.mapIndex >= 0;
    let rightEdge = mmShown ? 680 : 800;
    const showFight = (this.areaStateMask & AREA_FIGHT) !== 0;
    const showSafe = (this.areaStateMask & AREA_SAFE) !== 0;
    this.areaFightIcon.show(
      PRGUSE,
      showFight ? AREA_ICON_FIGHT : null,
      (f) => ({ x: rightEdge - f.width, y: 0 }),
      `fight-${rightEdge}`,
    );
    if (showFight) rightEdge -= 28;
    this.areaSafeIcon.show(
      PRGUSE,
      showSafe ? AREA_ICON_SAFE : null,
      (f) => ({ x: rightEdge - f.width, y: 0 }),
      `safe-${rightEdge}`,
    );
    const showSiege = (this.areaStateMask & AREA_FREEPK) !== 0;
    this.siegeAreaText.visible = showSiege;
    if (showSiege) setText(this.siegeAreaText, '攻城区域', 8, 26, 0xffffff);
    // DrawScrn.pas:557: g_sMapTitle + ' ' + X + ':' + Y at (8, SCREENHEIGHT - 20), 10 pt white on black.
    this.mapPosText.visible = v.self != null;
    if (v.self) setText(this.mapPosText, mapPositionLabel(this.mapTitle, v.self.x, v.self.y), MAP_POS.x, MAP_POS.y);
    setText(this.attackModeText, this.attackModeLabel, ATTACK_MODE_BUTTON.x, ATTACK_MODE_BUTTON.y, 0xffff99);

    // Window z-order follows g_DWinMan.
    const viewOf = new Map<Control, Container>([
      [this.bag.control, this.bag.view],
      [this.state.control, this.state.view],
      [this.userState.control, this.userState.view],
      [this.keySel.control, this.keySel.view],
      [this.merchant.control, this.merchant.view],
      [this.menu.control, this.menu.view],
      [this.sell.control, this.sell.view],
      [this.group.control, this.group.view],
      [this.deal.control, this.deal.view],
      [this.guild.control, this.guild.view],
      ...(this.priceBox ? [[this.priceBox.control, this.priceBox.view] as [Control, Container]] : []),
    ]);
    let z = 0;
    for (const w of this.ui.windows) {
      const view = viewOf.get(w);
      if (view) this.windowLayer.setChildIndex(view, z++);
    }
    const mv = this.inv.moving;
    this.cursor.show(ITEMS_LIB, mv ? mv.item.looks : null, (f) => ({ x: -Math.floor(f.width / 2), y: -Math.floor(f.height / 2) }));
    this.cursorLayer.position.set(v.mouse.x, v.mouse.y);
    this.cursorName.visible = mv !== null && mv.item.name !== '金币';
    if (mv) setText(this.cursorName, mv.item.name, 9, 3);
  }
}
