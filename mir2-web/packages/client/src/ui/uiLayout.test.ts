import { describe, expect, it } from 'vitest';
import { U_ARMRINGL, U_DRESS, U_WEAPON } from '@mir2/shared/game/items';
import type { ClientMagicDef } from '@mir2/shared/protocol/bodies';
import {
  AREA_ICON_FIGHT, AREA_ICON_SAFE, ATTACK_MODE_BUTTON, BAG_DEFAULT_POS, BAG_MERCHANT_POS, bagIconPos, bagSlot, beltRect,
  BOARD_TOP, buyFailMessage, centred, DEAL_CLOSE, DEAL_COLS, DEAL_GOLD, DEAL_GOLD_IMAGE, DEAL_GRID, DEAL_OK,
  DEAL_REMOTE_BG, DEAL_ROWS, DEAL_SELF_BG, DEAL_WINDOW, expPercent, GROUP_ADD, GROUP_ALLOW, GROUP_BG, GROUP_BUTTON,
  GROUP_CLOSE, GROUP_CREATE, GROUP_DEL, GROUP_WINDOW, GUILD_ADD_MEM, GUILD_ALLY, GUILD_BG, GUILD_BREAK_ALLY,
  GUILD_BUTTON, GUILD_CHAT, GUILD_CLOSE, GUILD_DEL_MEM, GUILD_DOWN, GUILD_EDIT_GRADE, GUILD_EDIT_NOTICE, GUILD_HOME,
  GUILD_LIST, GUILD_UP, GUILD_WAR, GUILD_WINDOW, KEYSEL_BG, KEYSEL_F_IMAGES, KEYSEL_F_X, keyselFRect, KEYSEL_ICON,
  KEYSEL_NONE, KEYSEL_OK, KEYSEL_TITLE, KEYSEL_WINDOW, MAG_EXP_ICON, MAG_EXP_ICON_POS, MAG_ICON_Y, MAG_KEY_BADGE_POS,
  MAG_LV_ICON, MAG_LV_ICON_POS, MAG_LV_TEXT_POS, MAG_NAME_POS, MAG_PER_PAGE, MAG_ROW_STEP, MAG_TRAIN_TEXT_POS,
  MAGICON_LIB, magicIconIndex, magicKeyBadge, magicTrainText, magIconRect, maxMagicPage, MENU_BG, MENU_BUY, MENU_CLOSE,
  MENU_LIST_W, MENU_LIST_X, MENU_MAX_ROWS, MENU_NEXT, MENU_PREV, MENU_ROW_H, MENU_ROW_Y, MENU_WINDOW, MERCHANT_BG,
  MERCHANT_CLOSE, MERCHANT_TEXT, MERCHANT_WINDOW, MINIMAP_BUTTON, MINIMAP_RECT, MMAP_LIB, nameX, PAGE3_BG, SELL_BG,
  SELL_CLOSE, SELL_LABEL, SELL_OK, SELL_SPOT, SELL_WINDOW, STATE_MAG_DOWN, STATE_MAG_UP, STATE_SLOTS, STATE_WINDOW,
  TRADE_BUTTON,
} from './uiLayout';

describe('Delphi window geometry (FState.pas)', () => {
  it('bag slots: col + row * 8 + 6; icons centred with -1/+1', () => {
    expect([bagSlot(0, 0), bagSlot(7, 0), bagSlot(0, 1), bagSlot(7, 4)]).toEqual([6, 13, 14, 45]);
    expect(bagIconPos(20, 13, 30, 28)).toEqual({ x: 22, y: 16 });
    expect(bagIconPos(20, 13, 31, 27)).toEqual({ x: 21, y: 16 });
  });

  it('belt buttons at 285 + 43 i, 59 on the board (screen y 408)', () => {
    expect([beltRect(0), beltRect(5)]).toEqual([{ x: 285, y: 59, w: 32, h: 29 }, { x: 500, y: 59, w: 32, h: 29 }]);
    expect(BOARD_TOP + beltRect(0).y).toBe(408);
    expect(centred(beltRect(1), 24, 21)).toEqual({ x: 332, y: 63 });
  });

  it('state window at 800 - 232, 52; nine equipment buttons (slots 0-8)', () => {
    expect([STATE_WINDOW.x, STATE_WINDOW.y]).toEqual([568, 52]);
    expect(STATE_SLOTS.map((s) => s.slot).sort()).toEqual([0, 1, 2, 3, 4, 5, 6, 7, 8]);
    expect(STATE_SLOTS.find((s) => s.slot === U_DRESS)!.rect).toEqual({ x: 96, y: 122, w: 53, h: 112 });
    expect(STATE_SLOTS.find((s) => s.slot === U_WEAPON)!.onDoll).toBe(true);
    expect(STATE_SLOTS.find((s) => s.slot === U_ARMRINGL)!.rect.x).toBe(169);
  });

  it('exp percent with two decimals; the name centred over 90 px', () => {
    expect([expPercent(15, 100), expPercent(1, 3), expPercent(5, 0)]).toEqual(['15.00%', '33.33%', '0.00%']);
    expect([nameX(30), nameX(31)]).toEqual([107, 106]);
  });

  it('state window page 3 skill list geometry, pagination, badges, train text and icon fallback', () => {
    expect([MAGICON_LIB, PAGE3_BG, MAG_PER_PAGE, MAG_ROW_STEP]).toEqual(['magicon', 383, 5, 37]);
    expect(MAG_ICON_Y).toEqual([59, 96, 134, 171, 208]);
    expect([magIconRect(0), magIconRect(2), magIconRect(4)]).toEqual([
      { x: 46, y: 59, w: 31, h: 33 },
      { x: 46, y: 134, w: 31, h: 33 },
      { x: 46, y: 208, w: 31, h: 33 },
    ]);
    expect([MAG_NAME_POS, MAG_LV_ICON, MAG_LV_ICON_POS, MAG_LV_TEXT_POS, MAG_EXP_ICON, MAG_EXP_ICON_POS, MAG_TRAIN_TEXT_POS, MAG_KEY_BADGE_POS])
      .toEqual([{ x: 85, y: 62 }, 112, { x: 85, y: 77 }, { x: 103, y: 77 }, 111, { x: 111, y: 77 }, { x: 133, y: 77 }, { x: 183, y: 61 }]);
    expect([STATE_MAG_UP, STATE_MAG_DOWN]).toEqual([
      { x: 213, y: 113, w: 12, h: 21, image: 398 },
      { x: 213, y: 143, w: 12, h: 21, image: 396 },
    ]);
    expect([maxMagicPage(0), maxMagicPage(1), maxMagicPage(5), maxMagicPage(6), maxMagicPage(11)]).toEqual([0, 0, 0, 1, 2]);
    expect([magicKeyBadge(0), magicKeyBadge(0x31), magicKeyBadge(0x38), magicKeyBadge(0x39)]).toEqual([null, 248, 255, null]);

    const def: ClientMagicDef = {
      id: 1, name: '火球术', effectType: 1, effect: 1, spell: 4, power: 8, maxPower: 8, defSpell: 1, defPower: 2, defMaxPower: 2,
      job: 1, needLevel: [7, 9, 11], maxTrain: [20, 35, 70], delay: 60,
    };
    expect([
      magicTrainText({ level: 0, curTrain: 5, def }),
      magicTrainText({ level: 2, curTrain: 69, def }),
      magicTrainText({ level: 3, curTrain: 0, def }),
    ]).toEqual(['5/20', '69/70', '-']);

    // Pressed MagIcon fallback when down frame is missing (1, 11, 27, 49) or custom hasFrame.
    expect([magicIconIndex(1, false), magicIconIndex(1, true)]).toEqual([2, 3]);
    expect([magicIconIndex(0, true), magicIconIndex(5, true), magicIconIndex(13, true), magicIconIndex(24, true)]).toEqual([0, 10, 26, 48]);
    expect(magicIconIndex(1, true, () => false)).toBe(2);
    expect(magicIconIndex(1, true, () => true)).toBe(3);
  });

  it('DKeySelDlg centred geometry and button layout (FState.pas:1452-1492, 5473-5603)', () => {
    expect([KEYSEL_BG, KEYSEL_WINDOW]).toEqual([229, { x: 212, y: 210, w: 376, h: 179 }]);
    expect([KEYSEL_ICON, KEYSEL_TITLE]).toEqual([{ x: 51, y: 28 }, { x: 95, y: 38 }]);
    expect(KEYSEL_F_X).toEqual([34, 66, 98, 130, 171, 203, 235, 267]);
    expect(KEYSEL_F_IMAGES).toEqual([233, 235, 237, 239, 241, 243, 245, 247]);
    expect([keyselFRect(0), keyselFRect(4), keyselFRect(7)]).toEqual([
      { x: 34, y: 83, w: 32, h: 30 },
      { x: 171, y: 83, w: 32, h: 30 },
      { x: 267, y: 83, w: 32, h: 30 },
    ]);
    expect(KEYSEL_NONE).toEqual({ x: 299, y: 83, w: 40, h: 30, image: 230 });
    expect(KEYSEL_OK).toEqual({ x: 220, y: 129, w: 80, h: 34, upImage: 361, image: 362 });
  });

  it('M5 merchant, menu, sell and group dialog geometry (FState.pas:1375-1544, 4887-5780)', () => {
    expect([MERCHANT_BG, MERCHANT_WINDOW, MERCHANT_CLOSE, MERCHANT_TEXT]).toEqual([
      384,
      { x: 0, y: 0, w: 416, h: 176 },
      { x: 399, y: 1, w: 16, h: 23 },
      { x: 30, y: 18, lineH: 16 },
    ]);
    expect([BAG_MERCHANT_POS, BAG_DEFAULT_POS]).toEqual([{ x: 475, y: 0 }, { x: 0, y: 0 }]);

    expect([MENU_BG, MENU_WINDOW, MENU_CLOSE]).toEqual([
      385,
      { x: 0, y: 170, w: 308, h: 205 },
      { x: 291, y: 0, w: 16, h: 23 },
    ]);
    expect([MENU_PREV, MENU_NEXT, MENU_BUY]).toEqual([
      { x: 43, y: 175, w: 24, h: 24, image: 388 },
      { x: 90, y: 175, w: 24, h: 24, image: 387 },
      { x: 215, y: 171, w: 44, h: 16, image: 386 },
    ]);
    expect([MENU_MAX_ROWS, MENU_LIST_X, MENU_LIST_W, MENU_ROW_Y, MENU_ROW_H]).toEqual([10, 14, 265, 32, 13]);

    expect([SELL_BG, SELL_WINDOW, SELL_OK, SELL_CLOSE, SELL_SPOT, SELL_LABEL]).toEqual([
      392,
      { x: 260, y: 170, w: 140, h: 181 },
      { x: 85, y: 150, w: 24, h: 13, image: 393 },
      { x: 115, y: 0, w: 16, h: 23 },
      { x: 27, y: 67, w: 61, h: 52 },
      { x: 6, y: 6 },
    ]);

    expect([GROUP_BG, GROUP_WINDOW, GROUP_ALLOW, GROUP_CREATE, GROUP_ADD, GROUP_DEL, GROUP_CLOSE]).toEqual([
      120,
      { x: 262, y: 179, w: 276, h: 242 },
      { x: 20, y: 18, w: 20, h: 19, offImage: 121, onImage: 122 },
      { x: 21, y: 202, w: 72, h: 19, image: 123 },
      { x: 96, y: 202, w: 72, h: 19, image: 124 },
      { x: 171, y: 202, w: 72, h: 19, image: 125 },
      { x: 260, y: 0, w: 16, h: 23 },
    ]);

    expect([buyFailMessage(1), buyFailMessage(2), buyFailMessage(3)]).toEqual([
      '物品已售完。',
      '你不能携带更多的东西',
      '金钱不足，购买失败。',
    ]);
  });

  it('M6 deal, guild, minimap, area state and bottom-board geometry (FState.pas:1306-1636)', () => {
    expect([MINIMAP_BUTTON.x, TRADE_BUTTON.x, GUILD_BUTTON.x, GROUP_BUTTON.x]).toEqual([219, 249, 279, 309]);
    expect([DEAL_REMOTE_BG, DEAL_SELF_BG, DEAL_WINDOW, DEAL_COLS, DEAL_ROWS]).toEqual([
      390,
      389,
      { x: 464, y: 0, w: 236, h: 335 },
      5,
      2,
    ]);
    expect([DEAL_GRID, DEAL_GOLD_IMAGE, DEAL_GOLD.x, DEAL_OK.image, DEAL_CLOSE.image]).toEqual([
      { x: 21, y: 56, colW: 36, rowH: 33 },
      28,
      11,
      391,
      64,
    ]);
    expect([GUILD_BG, GUILD_WINDOW, GUILD_CLOSE.image, GUILD_HOME.image, GUILD_WAR.image, GUILD_UP.image, GUILD_DOWN.image]).toEqual([
      180,
      { x: 0, y: 0, w: 628, h: 453 },
      371,
      198,
      202,
      373,
      372,
    ]);
    expect([
      GUILD_ADD_MEM.x, GUILD_DEL_MEM.x, GUILD_EDIT_NOTICE.x, GUILD_EDIT_GRADE.x, GUILD_ALLY.x, GUILD_BREAK_ALLY.x, GUILD_LIST.image, GUILD_CHAT.image,
    ]).toEqual([243, 243, 325, 325, 407, 407, 200, 190]);
    expect([MMAP_LIB, MINIMAP_RECT, AREA_ICON_FIGHT, AREA_ICON_SAFE, ATTACK_MODE_BUTTON.x]).toEqual([
      'mmap',
      { x: 680, y: 0, w: 120, h: 120 },
      150,
      151,
      8,
    ]);
  });
});
