// The Delphi window geometry of the M3/M4 screens (MirClient/FState.pas), as plain numbers so they can be tested
// without Pixi. Screen 800 x 600; the bottom board Prguse[1] (800 x 251) starts at y = 349.
import {
  U_ARMRINGL, U_ARMRINGR, U_DRESS, U_HELMET, U_NECKLACE, U_RIGHTHAND, U_RINGL, U_RINGR, U_WEAPON,
} from '@mir2/shared/game/items';
import { nextTrain } from '@mir2/shared/game/magic';
import type { ClientMagic } from '@mir2/shared/protocol/bodies';
import { BELT_COUNT } from '../game/inventory';
import type { UiRect } from './widgets';

export const PRGUSE = 'prguse';
export const ITEMS_LIB = 'items';
export const STATE_ITEM_LIB = 'stateitem';
export const MAGICON_LIB = 'magicon';
/** Prguse[371]: the [X] close button of the bag and state windows (drawn only while pressed). */
export const CLOSE_BUTTON = 371;

// Bag window DItemBag (FState.pas:1244-1272).
export const BAG_BG = 3;
export const BAG_GOLD = 29;
export const BAG_COLS = 8;
export const BAG_ROWS = 5;
export const BAG_WINDOW: UiRect = { x: 0, y: 0, w: 336, h: 270 };
export const BAG_GRID = { x: 20, y: 13, colW: 36, rowH: 32 };
export const BAG_GOLD_BUTTON: UiRect = { x: 10, y: 190, w: 36, h: 21 };
export const BAG_CLOSE: UiRect = { x: 309, y: 202, w: 16, h: 23 };
/** DItemBagDirectPaint (FState.pas:4643-4655): gold text and hint positions inside the window. */
export const BAG_GOLD_TEXT = { x: 65, y: 185 };
export const BAG_HINT = { x: 70, y: 215, line: 14 };

/** Bag slot of a grid cell (FState.pas:4710): col + row * 8 + 6. */
export function bagSlot(col: number, row: number): number {
  return col + row * BAG_COLS + BELT_COUNT;
}

/** DItemGridGridPaint (FState.pas:4831-4850): the icon centred in the cell, 1 px left and 1 px down. */
export function bagIconPos(cellX: number, cellY: number, w: number, h: number): { x: number; y: number } {
  return { x: cellX + Math.floor((BAG_GRID.colW - w) / 2) - 1, y: cellY + Math.floor((BAG_GRID.rowH - h) / 2) + 1 };
}

// Bottom board and belt (FState.pas:1276-1366).
export const BOARD_TOP = 349;
export const BOARD: UiRect = { x: 0, y: BOARD_TOP, w: 800, h: 251 };
export const BELT_X = 285;
export const BELT_STEP = 43;
export const BELT_Y = 59;
export const BELT_SIZE = { w: 32, h: 29 };
/** The board buttons, relative to the board: DMyState Prguse[8], DMyBag Prguse[9], DMyMagic Prguse[10] (drawn only
 * while pressed), and DBotLogout Prguse[136] (137 while pressed) (FState.pas:1290-1335, DlgConf defaults). */
export const STATE_BUTTON = { x: 643, y: 61, w: 24, h: 24, image: 8 };
export const BAG_BUTTON = { x: 682, y: 41, w: 24, h: 22, image: 9 };
export const MAGIC_BUTTON = { x: 722, y: 21, w: 24, h: 23, image: 10 };
export const MINIMAP_BUTTON = { x: 219, y: 104, w: 28, h: 13, image: 130 };
export const TRADE_BUTTON = { x: 249, y: 104, w: 28, h: 13, image: 132 };
export const GUILD_BUTTON = { x: 279, y: 104, w: 28, h: 13, image: 134 };
export const GROUP_BUTTON = { x: 309, y: 104, w: 28, h: 13, image: 128 };
export const LOGOUT_BUTTON = { x: 530, y: 104, w: 28, h: 13, image: 136 };

/** DBelt{i+1} relative to the board. */
export function beltRect(i: number): UiRect {
  return { x: BELT_X + BELT_STEP * i, y: BELT_Y, w: BELT_SIZE.w, h: BELT_SIZE.h };
}

/** A frame of size (w, h) centred in a rectangle (DSWLightDirectPaint, DBelt1DirectPaint: Delphi div). */
export function centred(r: UiRect, w: number, h: number): { x: number; y: number } {
  return { x: r.x + Math.floor((r.w - w) / 2), y: r.y + Math.floor((r.h - h) / 2) };
}

// State window DStateWin (FState.pas:1015-1160, 2896-3180).
export const STATE_BG = 370;
export const STATE_PAGES = 4;
/** Left = 800 - Prguse[370].Width (232), Top = 52. */
export const STATE_WINDOW: UiRect = { x: 800 - 232, y: 52, w: 232, h: 325 };
export const STATE_CLOSE: UiRect = { x: 8, y: 39, w: 16, h: 23 };
export const STATE_PREV = { x: 7, y: 128, w: 24, h: 23, image: 373 };
export const STATE_NEXT = { x: 7, y: 187, w: 24, h: 23, image: 372 };
/** Page backgrounds at (38, 52) inside the window: the doll (male 376, female 377), page 2 382, page 3 383. */
export const STATE_PAGE_ORIGIN = { x: 38, y: 52 };
export const DOLL_MALE = 376;
export const DOLL_FEMALE = 377;
export const PAGE2_BG = 382;
export const PAGE3_BG = 383;
/** The doll layers are drawn at (31, 96) plus each frame's own offset (FState.pas:2930-2975). */
export const DOLL_ORIGIN = { x: 31, y: 96 };
/**
 * Doll hair. Delphi draws Prguse[440 + hair div 2] (male) / [441 + hair div 2] (female) (FState.pas:2934-2936) for the
 * 1.76 hair values; with the mir2-web styles 3-10 most of those frames are empty (444, 448, 449) or a picture (450), so
 * the doll uses Prguse[442] (short hair) for men and [441] (long hair) for women.
 */
export const DOLL_HAIR = [442, 441] as const;
/** Page 1 values (FState.pas:2958-2970): AC, MAC, DC, MC, SC, HP, MP at (115, 98) + 20 per row. */
export const PAGE1_TEXT = { x: 115, y: 98, row: 20 };
/** Page 2 (FState.pas:2985-3040): labels at (60, 70), values at (145, 70), 14 per row. */
export const PAGE2_TEXT = { x: 60, valueX: 145, y: 70, row: 14 };
/** The hint of the worn item under the mouse (FState.pas:3124-3153) and the character name (3160-3166). */
export const STATE_HINT = { x: 37, y: 272, line: 14 };
export const STATE_NAME = { x: 77, w: 90, y: 22 };

/** The equipment buttons DSW* of page 0 (FState.pas:1024-1070), relative to the window. */
export const STATE_SLOTS: readonly { slot: number; rect: UiRect; onDoll: boolean }[] = [
  { slot: U_NECKLACE, rect: { x: 169, y: 88, w: 34, h: 30 }, onDoll: false },
  { slot: U_HELMET, rect: { x: 115, y: 85, w: 18, h: 18 }, onDoll: true },
  { slot: U_RIGHTHAND, rect: { x: 169, y: 127, w: 34, h: 30 }, onDoll: false },
  { slot: U_ARMRINGR, rect: { x: 43, y: 177, w: 34, h: 30 }, onDoll: false },
  { slot: U_ARMRINGL, rect: { x: 169, y: 177, w: 34, h: 30 }, onDoll: false },
  { slot: U_RINGR, rect: { x: 43, y: 217, w: 34, h: 30 }, onDoll: false },
  { slot: U_RINGL, rect: { x: 169, y: 217, w: 34, h: 30 }, onDoll: false },
  { slot: U_WEAPON, rect: { x: 47, y: 70, w: 47, h: 87 }, onDoll: true },
  { slot: U_DRESS, rect: { x: 96, y: 122, w: 53, h: 112 }, onDoll: true },
];

/** FloatToStrFixFmt(100 * Exp / MaxExp, 3, 2) + '%' (FState.pas:2991). */
export function expPercent(exp: number, maxExp: number): string {
  return `${maxExp > 0 ? ((100 * exp) / maxExp).toFixed(2) : '0.00'}%`;
}

/** The character name centred over 90 px from x = 77 (FState.pas:3164). */
export function nameX(width: number): number {
  return STATE_NAME.x + Math.floor((STATE_NAME.w - width) / 2);
}

// State window page 3: skills (FState.pas:1106-1139, 3049-3122, 3644-3715).
export const MAG_PER_PAGE = 5;
export const MAG_ICON_X = 46;
export const MAG_ICON_Y: readonly number[] = [59, 96, 134, 171, 208];
export const MAG_ICON_SIZE = { w: 31, h: 33 };
export const MAG_ROW_STEP = 37;
export const MAG_LV_ICON = 112;
export const MAG_EXP_ICON = 111;
export const MAG_KEY_BADGE_BASE = 248;
export const MAG_NAME_POS = { x: 85, y: 62 };
export const MAG_LV_ICON_POS = { x: 85, y: 77 };
export const MAG_LV_TEXT_POS = { x: 103, y: 77 };
export const MAG_EXP_ICON_POS = { x: 111, y: 77 };
export const MAG_TRAIN_TEXT_POS = { x: 133, y: 77 };
export const MAG_KEY_BADGE_POS = { x: 183, y: 61 };
/** DStPageUp Prguse[398] (399 pressed) at (213, 113), DStPageDown Prguse[396] (397 pressed) at (213, 143) (12 x 21). */
export const STATE_MAG_UP = { x: 213, y: 113, w: 12, h: 21, image: 398 };
export const STATE_MAG_DOWN = { x: 213, y: 143, w: 12, h: 21, image: 396 };
/** Missing pressed frames in MagIcon.wil (Fencing/Spirit 1, Slaying 11, Thrusting 27, Flaming Sword 49). */
export const MISSING_MAGICON_DOWN: ReadonlySet<number> = new Set([1, 11, 27, 49]);

/** DStMag{row+1} relative to the state window (row = 0..4). */
export function magIconRect(row: number): UiRect {
  return { x: MAG_ICON_X, y: MAG_ICON_Y[row], w: MAG_ICON_SIZE.w, h: MAG_ICON_SIZE.h };
}

/** DStPageUpClick (FState.pas:3711): max MagicPage for `count` skills (5 per page). */
export function maxMagicPage(count: number): number {
  return Math.max(0, Math.ceil(count / MAG_PER_PAGE) - 1);
}

/** Bound-key badge Prguse[248..255] for '1'..'8' (0x31..0x38), else null (FState.pas:3064-3089). */
export function magicKeyBadge(key: number): number | null {
  return key >= 0x31 && key <= 0x38 ? MAG_KEY_BADGE_BASE + (key - 0x31) : null;
}

/** Train text at (133, 77 + m * 37) (FState.pas:3114-3118): curTrain/maxTrain, or '-' at level 3. */
export function magicTrainText(m: Pick<ClientMagic, 'level' | 'curTrain' | 'def'>): string {
  const lv = m.level < 0 ? 0 : m.level;
  const max = nextTrain(m.def, lv);
  return max === null ? '-' : `${m.curTrain}/${max}`;
}

/** DStMag1DirectPaint (FState.pas:3655-3665): MagIcon[effect * 2], pressed effect * 2 + 1 with fallback to effect * 2. */
export function magicIconIndex(effect: number, downed: boolean, hasFrame?: (index: number) => boolean): number {
  const up = effect * 2;
  if (!downed) return up;
  const down = up + 1;
  if (hasFrame) return hasFrame(down) ? down : up;
  return MISSING_MAGICON_DOWN.has(down) ? up : down;
}

// Skill hotkey dialog DKeySelDlg (FState.pas:1452-1492, 5473-5603).
export const KEYSEL_BG = 229;
/** Prguse[229] is 376 x 179, centred on 800 x 600: ((800 - 376) div 2, (600 - 179) div 2) = (212, 210). */
export const KEYSEL_WINDOW: UiRect = { x: Math.floor((800 - 376) / 2), y: Math.floor((600 - 179) / 2), w: 376, h: 179 };
export const KEYSEL_ICON = { x: 51, y: 28 };
export const KEYSEL_TITLE = { x: 95, y: 38 };
export const KEYSEL_F_X: readonly number[] = [34, 66, 98, 130, 171, 203, 235, 267];
export const KEYSEL_BTN_Y = 83;
export const KEYSEL_F_SIZE = { w: 32, h: 30 };
/** Prguse lit/selected frames for F1..F8 (FState.pas:1461-1485, 5565: {+1} is commented out; unlit buttons are in Prguse[229]). */
export const KEYSEL_F_IMAGES: readonly number[] = [233, 235, 237, 239, 241, 243, 245, 247];
/** DKsNone (FState.pas:1487-1489): Prguse[230] lit/selected at (299, 83), 40 x 30. */
export const KEYSEL_NONE = { x: 299, y: 83, w: 40, h: 30, image: 230 };
/** DKsOk (FState.pas:1490-1492, 5518-5520): Prguse[361] up, Prguse[362] pressed at (220, 129), 80 x 34. */
export const KEYSEL_OK = { x: 220, y: 129, w: 80, h: 34, upImage: 361, image: 362 };

/** DKsF{i+1} relative to DKeySelDlg (i = 0..7). */
export function keyselFRect(i: number): UiRect {
  return { x: KEYSEL_F_X[i], y: KEYSEL_BTN_Y, w: KEYSEL_F_SIZE.w, h: KEYSEL_F_SIZE.h };
}

// Merchant dialog DMerchantDlg (MirClient/FState.pas:1375-1384, 4887-4904, 4978-4980, 5010-5065).
export const MERCHANT_BG = 384;
export const MERCHANT_WINDOW: UiRect = { x: 0, y: 0, w: 416, h: 176 };
export const MERCHANT_CLOSE: UiRect = { x: 399, y: 1, w: 16, h: 23 };
export const MERCHANT_TEXT = { x: 30, y: 18, lineH: 16 };
export const BAG_MERCHANT_POS = { x: 475, y: 0 };
export const BAG_DEFAULT_POS = { x: 0, y: 0 };

// Shop menu / detail / storage list DMenuDlg (MirClient/FState.pas:1402-1424, 4941-4943, 5077-5270).
export const MENU_BG = 385;
export const MENU_WINDOW: UiRect = { x: 0, y: 170, w: 308, h: 205 };
export const MENU_PREV = { x: 43, y: 175, w: 24, h: 24, image: 388 };
export const MENU_NEXT = { x: 90, y: 175, w: 24, h: 24, image: 387 };
export const MENU_BUY = { x: 215, y: 171, w: 44, h: 16, image: 386 };
export const MENU_CLOSE: UiRect = { x: 291, y: 0, w: 16, h: 23 };
export const MENU_MAX_ROWS = 10;
export const MENU_LIST_X = 14;
export const MENU_LIST_W = 265;
export const MENU_ROW_Y = 32;
export const MENU_ROW_H = 13;

// Sell / repair / storage spot dialog DSellDlg (MirClient/FState.pas:1428-1446, 4953-4956, 5360-5460).
export const SELL_BG = 392;
export const SELL_WINDOW: UiRect = { x: 260, y: 170, w: 140, h: 181 };
export const SELL_OK = { x: 85, y: 150, w: 24, h: 13, image: 393 };
export const SELL_CLOSE: UiRect = { x: 115, y: 0, w: 16, h: 23 };
export const SELL_SPOT: UiRect = { x: 27, y: 67, w: 61, h: 52 };
export const SELL_LABEL = { x: 6, y: 6 };

// Group dialog DGroupDlg (MirClient/FState.pas:1521-1544, 5651-5780).
export const GROUP_BG = 120;
export const GROUP_WINDOW: UiRect = { x: 262, y: 179, w: 276, h: 242 };
export const GROUP_ALLOW = { x: 20, y: 18, w: 20, h: 19, offImage: 121, onImage: 122 };
export const GROUP_CREATE = { x: 21, y: 202, w: 72, h: 19, image: 123 };
export const GROUP_ADD = { x: 96, y: 202, w: 72, h: 19, image: 124 };
export const GROUP_DEL = { x: 171, y: 202, w: 72, h: 19, image: 125 };
export const GROUP_CLOSE: UiRect = { x: 260, y: 0, w: 16, h: 23 };

/**
 * Maps server SM_BUYITEM_FAIL recog codes (ObjNpc.pas:1922-2030) to player-facing texts
 * (Delphi ClMain.pas:5244-5248 swaps 1 and 3 vs what M2Server actually sends).
 */
/** ClMain.pas:5250 SM_MAKEDRUG_SUCCESS text. */
export const MAKE_DRUG_OK_MESSAGE = '药品制作成功';

/** ClMain.pas:5256-5264 SM_MAKEDRUG_FAIL texts (recog 1..4). */
export function makeDrugFailMessage(code: number): string {
  switch (code) {
    case 1: return '药品制作失败.';
    case 2: return '发生了错误';
    case 3: return '金币不足。';
    case 4: return '你缺少所需的物品。';
    default: return '药品制作失败.';
  }
}

export function buyFailMessage(code: number): string {
  switch (code) {
    case 1:
      return '物品已售完。';
    case 2:
      return '你不能携带更多的东西';
    case 3:
      return '金钱不足，购买失败。';
    default:
      return '购买失败。';
  }
}

// M6 Deal dialogs DDealRemoteDlg & DDealDlg (MirClient/FState.pas:1547-1582, 5818-5995).
export const DEAL_REMOTE_BG = 390; // 220 x 175
export const DEAL_SELF_BG = 389; // 236 x 175
export const DEAL_SELF_OFFSET_Y = 175 - 15; // DDealRemoteDlg.Height - 15 = 160
export const DEAL_WINDOW: UiRect = { x: 800 - 236 - 100, y: 0, w: 236, h: DEAL_SELF_OFFSET_Y + 175 };
export const DEAL_COLS = 5;
export const DEAL_ROWS = 2;
export const DEAL_GRID = { x: 21, y: 56, colW: 36, rowH: 33 };
export const DEAL_GOLD_IMAGE = 28;
export const DEAL_GOLD = { x: 11, y: 202 - 65, w: 36, h: 21 };
export const DEAL_GOLD_TEXT = { x: 64, y: 196 - 65 };
export const DEAL_NAME_BOX = { x: 59, y: 6, w: 106 };
export const DEAL_OK = { x: 155, y: DEAL_SELF_OFFSET_Y + 193 - 65, w: 44, h: 16, image: 391 };
export const DEAL_CLOSE = { x: 220, y: DEAL_SELF_OFFSET_Y + 42, w: 16, h: 23, image: 64 };

// Guild dialog DGuildDlg (MirClient/FState.pas:1585-1636, 6436-6678).
export const GUILD_BG = 180; // 628 x 453
export const GUILD_WINDOW: UiRect = { x: 0, y: 0, w: 628, h: 453 };
export const GUILD_CLOSE = { x: 584, y: 6, w: 16, h: 23, image: CLOSE_BUTTON };
export const GUILD_HOME = { x: 13, y: 411, w: 64, h: 16, image: 198 };
export const GUILD_LIST = { x: 13, y: 429, w: 64, h: 16, image: 200 };
export const GUILD_CHAT = { x: 94, y: 429, w: 64, h: 16, image: 190 };
export const GUILD_ADD_MEM = { x: 243, y: 411, w: 64, h: 16, image: 182 };
export const GUILD_DEL_MEM = { x: 243, y: 429, w: 64, h: 16, image: 192 };
export const GUILD_EDIT_NOTICE = { x: 325, y: 411, w: 64, h: 16, image: 196 };
export const GUILD_EDIT_GRADE = { x: 325, y: 429, w: 64, h: 16, image: 194 };
export const GUILD_ALLY = { x: 407, y: 411, w: 64, h: 16, image: 184 };
export const GUILD_BREAK_ALLY = { x: 407, y: 429, w: 64, h: 16, image: 186 };
export const GUILD_WAR = { x: 529, y: 411, w: 64, h: 16, image: 202 };
export const GUILD_UP = { x: 595, y: 239, w: 24, h: 23, image: 373 };
export const GUILD_DOWN = { x: 595, y: 291, w: 24, h: 23, image: 372 };
export const GUILD_TITLE_POS = { x: 320, y: 13 };
export const GUILD_TEXT = { x: 24, y: 41, lineH: 14, maxRows: 25 };

// MiniMap overlay & AreaState icons (PlayScn.pas:800-912, DrawScrn.pas:388-404).
export const MMAP_LIB = 'mmap';
export const MINIMAP_RECT: UiRect = { x: 800 - 120, y: 0, w: 120, h: 120 };
export const AREA_ICON_FIGHT = 150;
export const AREA_ICON_SAFE = 151;
export const ATTACK_MODE_BUTTON: UiRect = { x: 8, y: 6, w: 128, h: 18 };
