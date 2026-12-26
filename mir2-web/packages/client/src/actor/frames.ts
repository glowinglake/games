// Actor animation tables from MirClient/Actor.pas (lines 15-20 and 76-112).
// Frame index = offset + start + dir * (frame + skip) + n, dir 0..7.

export interface ActionFrames { start: number; frame: number; skip: number; ftime: number }

const a = (start: number, frame: number, skip: number, ftime: number): ActionFrames => ({ start, frame, skip, ftime });

export const HUMANFRAME = 600;

/** Human actions (Actor.pas HA). */
export const HA = {
  stand: a(0, 4, 4, 200),
  walk: a(64, 6, 2, 90),
  run: a(128, 6, 2, 120),
  rushLeft: a(128, 3, 5, 120),
  rushRight: a(131, 3, 5, 120),
  warMode: a(192, 1, 0, 200),
  hit: a(200, 6, 2, 85),
  heavyHit: a(264, 6, 2, 90),
  bigHit: a(328, 8, 0, 70),
  spell: a(392, 6, 2, 60),
  sitdown: a(456, 2, 0, 300),
  struck: a(472, 3, 5, 70),
  die: a(536, 4, 4, 120),
} as const;

/** TMonsterAction (Actor.pas:62-71) plus optional SM_DIGUP / closing critical animation. */
export interface MonsterFrames {
  stand: ActionFrames;
  walk: ActionFrames;
  attack: ActionFrames;
  critical?: ActionFrames;
  struck: ActionFrames;
  die: ActionFrames;
  death: ActionFrames;
  digup?: ActionFrames;
}

/** Actor.pas:95-103 MA9 (Guard). */
export const MA9: MonsterFrames = {
  stand: a(0, 1, 7, 200),
  walk: a(64, 6, 2, 120),
  attack: a(64, 6, 2, 150),
  struck: a(64, 6, 2, 100),
  die: a(0, 1, 7, 140),
  death: a(0, 1, 7, 0),
};

/** Standard monster actions (Actor.pas:104-111 MA10). */
export const MA10: MonsterFrames = {
  stand: a(0, 4, 4, 200),
  walk: a(64, 6, 2, 120),
  attack: a(128, 4, 4, 150),
  struck: a(192, 2, 0, 100),
  die: a(208, 4, 4, 140),
  death: a(272, 1, 0, 0),
};

/** Actor.pas:113-120 MA11 (hen, deer). */
export const MA11: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 120),
  attack: a(160, 6, 4, 100),
  struck: a(240, 2, 0, 100),
  die: a(260, 10, 0, 140),
  death: a(340, 1, 0, 0),
};

/** Actor.pas:122-130 MA12 (8-frame guard / woma warrior). */
export const MA12: MonsterFrames = {
  stand: a(0, 4, 4, 200),
  walk: a(64, 6, 2, 120),
  attack: a(128, 6, 2, 150),
  struck: a(192, 2, 0, 150),
  die: a(208, 4, 4, 160),
  death: a(272, 1, 0, 0),
};

/** 10-frame monster actions (Actor.pas:140-148 MA14), used for RaceImg 13, 14, 17, 18, 23 (Actor.pas:860-871). */
export const MA14: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 100),
  struck: a(240, 2, 0, 100),
  die: a(260, 10, 0, 120),
  death: a(340, 10, 0, 100),
  digup: a(340, 10, 0, 100),
};

/** Actor.pas:149-157 MA15 (DualAxe, ThornDark). */
export const MA15: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 100),
  struck: a(240, 2, 0, 100),
  die: a(260, 10, 0, 120),
  death: a(1, 1, 0, 100),
};

/** Actor.pas:158-166 MA16 (FlameDisruptor). */
export const MA16: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 160),
  struck: a(240, 2, 0, 100),
  die: a(260, 4, 6, 160),
  death: a(0, 1, 0, 160),
};

/** Actor.pas:167-175 MA17 (RaceImg 30, 31). */
export const MA17: MonsterFrames = {
  stand: a(0, 4, 6, 60),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 100),
  struck: a(240, 2, 0, 100),
  die: a(260, 10, 0, 100),
  death: a(340, 1, 0, 140),
};

/** Actor.pas:176-183 MA19 (half-orc, toad, bat, spider, archer, etc.). */
export const MA19: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 100),
  struck: a(240, 2, 0, 100),
  die: a(260, 10, 0, 140),
  death: a(340, 1, 0, 140),
};

/** Actor.pas:185-193 MA20 (Zuma statues RaceImg 41, 42). */
export const MA20: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 120),
  struck: a(240, 2, 0, 100),
  die: a(260, 10, 0, 100),
  death: a(340, 10, 0, 170),
};

/** Actor.pas:194-202 MA21 (RaceImg 43 BeeQueen / stationary brood). */
export const MA21: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(0, 0, 0, 0),
  attack: a(10, 6, 4, 120),
  struck: a(20, 2, 0, 100),
  die: a(30, 10, 0, 160),
  death: a(0, 0, 0, 0),
};

/** Actor.pas:203-211 MA22 (RaceImg 47 Centipede). */
export const MA22: MonsterFrames = {
  stand: a(80, 4, 6, 200),
  walk: a(160, 6, 4, 160),
  attack: a(240, 6, 4, 100),
  struck: a(320, 2, 0, 100),
  die: a(340, 10, 0, 160),
  death: a(0, 6, 4, 170),
};

/** Actor.pas:212-220 MA23 (RaceImg 48, 49). */
export const MA23: MonsterFrames = {
  stand: a(20, 4, 6, 200),
  walk: a(100, 6, 4, 160),
  attack: a(180, 6, 4, 100),
  struck: a(260, 2, 0, 100),
  die: a(280, 10, 0, 160),
  death: a(0, 20, 0, 100),
};

/** Actor.pas:221-228 MA24 (scorpion; ActCritical 240 not used in M2). */
export const MA24: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 100),
  struck: a(320, 2, 0, 100),
  die: a(340, 10, 0, 140),
  death: a(420, 1, 0, 140),
};

/** Actor.pas:241-249 MA25 (RaceImg 33 RedMoonEvil / EvilDemon). */
export const MA25: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(70, 10, 0, 200),
  attack: a(20, 6, 4, 120),
  critical: a(10, 6, 4, 120),
  struck: a(50, 2, 0, 100),
  die: a(60, 10, 0, 200),
  death: a(80, 10, 0, 200),
};

/** Actor.pas:251-259 MA26 (RaceImg 99 CastleDoor). */
export const MA26: MonsterFrames = {
  stand: a(0, 1, 7, 200),
  walk: a(0, 0, 0, 160),
  attack: a(56, 6, 2, 500),
  critical: a(64, 6, 2, 500),
  struck: a(0, 4, 4, 100),
  die: a(24, 10, 0, 120),
  death: a(0, 0, 0, 150),
  digup: a(56, 6, 2, 500),
};

/** Actor.pas:260-268 MA27 (RaceImg 98 WallStructure). */
export const MA27: MonsterFrames = {
  stand: a(0, 1, 7, 200),
  walk: a(0, 0, 0, 160),
  attack: a(0, 0, 0, 250),
  critical: a(0, 0, 0, 250),
  struck: a(0, 0, 0, 100),
  die: a(0, 10, 0, 120),
  death: a(0, 0, 0, 150),
};

/**
 * Actor.pas:266-274 MA28 (Shinsu RaceImg 54, Appr 170, mon18 offset 0).
 * In mir2-web Shinsu fights without transforming into RaceImg 55, while mon18[0..349] only decodes:
 * 30..39 (10-frame appear), 80..153 (8 dirs x 4 stand), 160..235 (8 dirs x 6 walk/lunge), and 270..279 / 310..319 (die).
 * Attack uses the 6-frame lunge (160) and struck uses the first 2 stand frames (80) so all 8 directions are non-empty.
 */
export const MA28: MonsterFrames = {
  stand: a(80, 4, 6, 200),
  walk: a(160, 6, 4, 160),
  attack: a(160, 6, 4, 100),
  struck: a(80, 2, 8, 100),
  die: a(270, 10, 0, 120),
  death: a(279, 1, 0, 0),
  digup: a(30, 10, 0, 100),
};

/** Actor.pas:278-286 MA29 (Shinsu morphed RaceImg 55). */
export const MA29: MonsterFrames = {
  stand: a(80, 4, 6, 200),
  walk: a(160, 6, 4, 160),
  attack: a(240, 6, 4, 100),
  critical: a(0, 10, 0, 100),
  struck: a(320, 2, 0, 100),
  die: a(340, 10, 0, 120),
  death: a(0, 10, 0, 100),
};

/** Actor.pas:287-295 MA30 (RaceImg 34). */
export const MA30: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(0, 10, 0, 200),
  attack: a(10, 6, 4, 120),
  critical: a(10, 6, 4, 120),
  struck: a(20, 2, 0, 100),
  die: a(30, 20, 0, 150),
  death: a(0, 10, 0, 200),
};

/** Actor.pas:296-304 MA31 (RaceImg 35). */
export const MA31: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(0, 10, 0, 200),
  attack: a(10, 6, 4, 120),
  critical: a(0, 6, 4, 120),
  struck: a(0, 2, 8, 100),
  die: a(20, 10, 0, 200),
  death: a(0, 10, 0, 200),
};

/** Actor.pas:306-314 MA32 (RaceImg 36). */
export const MA32: MonsterFrames = {
  stand: a(0, 1, 9, 200),
  walk: a(0, 6, 4, 200),
  attack: a(0, 6, 4, 120),
  critical: a(0, 6, 4, 120),
  struck: a(0, 2, 8, 100),
  die: a(80, 10, 0, 80),
  death: a(80, 10, 0, 200),
};

/** Actor.pas:316-324 MA33 (RaceImg 60..62, 70..72 Bull/Cangyue bosses). */
export const MA33: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 200),
  attack: a(160, 6, 4, 120),
  critical: a(340, 6, 4, 120),
  struck: a(240, 2, 0, 100),
  die: a(260, 10, 0, 200),
  death: a(260, 10, 0, 200),
};

/** Actor.pas:326-334 MA34 (RaceImg 63 Bull King). */
export const MA34: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 200),
  attack: a(160, 6, 4, 120),
  critical: a(320, 6, 4, 120),
  struck: a(400, 2, 0, 100),
  die: a(420, 20, 0, 200),
  death: a(420, 20, 0, 200),
};

/** Actor.pas:366-374 MA38 (RaceImg 76). */
export const MA38: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(0, 0, 0, 0),
  attack: a(80, 6, 4, 150),
  struck: a(0, 0, 0, 0),
  die: a(0, 0, 0, 0),
  death: a(0, 0, 0, 0),
};

/** Actor.pas:376-384 MA39 (RaceImg 75, 77). */
export const MA39: MonsterFrames = {
  stand: a(0, 4, 6, 300),
  walk: a(0, 0, 0, 0),
  attack: a(10, 6, 4, 150),
  struck: a(20, 2, 0, 150),
  die: a(30, 10, 0, 80),
  death: a(0, 0, 0, 0),
};

/** Actor.pas:386-394 MA40 (RaceImg 78 Chiyou / BloodGiant). */
export const MA40: MonsterFrames = {
  stand: a(0, 4, 6, 250),
  walk: a(80, 6, 4, 210),
  attack: a(160, 6, 4, 110),
  critical: a(580, 20, 0, 135),
  struck: a(240, 2, 0, 120),
  die: a(260, 20, 0, 130),
  death: a(260, 20, 0, 130),
};

/** Actor.pas:406-414 MA42. */
export const MA42: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(10, 8, 2, 160),
  attack: a(0, 0, 0, 0),
  struck: a(0, 0, 0, 0),
  die: a(30, 10, 0, 120),
  death: a(30, 10, 0, 150),
};

/** Actor.pas:416-424 MA43. */
export const MA43: MonsterFrames = {
  stand: a(0, 4, 6, 200),
  walk: a(80, 6, 4, 160),
  attack: a(160, 6, 4, 160),
  critical: a(160, 6, 4, 160),
  struck: a(240, 2, 0, 150),
  die: a(260, 10, 0, 120),
  death: a(340, 10, 0, 100),
};

/**
 * GetRaceByPM (Actor.pas:825-964) for all 1.76 CLIENT_RACE_IMGS.
 */
export function monsterFrames(raceImg: number): MonsterFrames | null {
  switch (raceImg) {
    case 9:
      return MA9;
    case 10:
      return MA10;
    case 11:
      return MA11;
    case 12:
    case 24:
      return MA12;
    case 13:
    case 14:
    case 17:
    case 18:
    case 23:
      return MA14;
    case 15:
    case 22:
      return MA15;
    case 16:
      return MA16;
    case 19:
    case 20:
    case 21:
    case 37:
    case 40:
    case 45:
    case 52:
    case 53:
    case 64:
    case 65:
    case 66:
    case 67:
    case 68:
    case 69:
    case 73:
    case 74:
    case 79:
      return MA19;
    case 30:
    case 31:
      return MA17;
    case 32:
      return MA24;
    case 33:
      return MA25;
    case 34:
      return MA30;
    case 35:
      return MA31;
    case 36:
      return MA32;
    case 41:
    case 42:
      return MA20;
    case 43:
      return MA21;
    case 47:
      return MA22;
    case 48:
    case 49:
      return MA23;
    case 54:
      return MA28;
    case 55:
      return MA29;
    case 60:
    case 61:
    case 62:
    case 70:
    case 71:
    case 72:
      return MA33;
    case 63:
      return MA34;
    case 75:
    case 77:
      return MA39;
    case 76:
      return MA38;
    case 78:
      return MA40;
    case 98:
      return MA27;
    case 99:
      return MA26;
    case 100:
      return MA22;
    case 101:
      return MA19;
    default:
      return null;
  }
}

/** Actor.pas:1015-1166 GetOffset: library image index of appearance `appr`. */
export function monsterOffset(appr: number): number {
  if (appr >= 1000) return 0;
  const race = Math.floor(appr / 10);
  const pos = appr % 10;
  const pick = (list: readonly number[]): number => list[pos] ?? 0;
  switch (race) {
    case 0:
      return pos * 280;
    case 1:
      return pos * 230;
    case 2: case 3: case 7: case 8: case 9: case 10: case 11: case 12: case 14: case 15: case 16:
      return pos * 360;
    case 4:
      return pos === 1 ? 600 : pos * 360;
    case 5:
      return pos * 430;
    case 6:
      return pos * 440;
    case 13:
      return pos <= 3 ? [0, 360, 440, 550][pos] : pos * 360;
    case 17:
      return pos === 2 ? 920 : pos * 350;
    case 18:
      return pick([0, 520, 950]);
    case 19:
      return pick([0, 370, 810, 1250, 1630, 2010, 2390]);
    case 20:
      return pick([0, 360, 720, 1080, 1440, 1800, 2350, 3060]);
    case 21:
      return pick([0, 460, 820, 1180, 1540, 1900, 2440, 2570, 2700]);
    case 22:
      return pick([0, 430, 1290, 1810]);
    case 23:
      return pick([0, 440, 820, 1360, 1420, 1450, 1560, 1670, 2270, 2700]);
    case 24:
      return pick([0, 350, 700, 1050, 1650, 3100, 3450, 3880, 4230, 4580]);
    case 25:
      return pick([0, 350, 700, 1050, 1400, 1750, 2180, 2530, 3000, 3810]);
    case 26:
      return pick([0, 370, 720, 1080, 1430, 1780, 2290, 2720, 3150, 4000]);
    case 27:
      return pick([0, 350, 700, 1210, 1720, 2170, 2250, 2720]);
    case 80:
      return pick([0, 80, 300, 301, 302, 320, 321, 322, 321]);
    case 90:
      return pick([80, 168, 184, 200]);
    default:
      return 0;
  }
}

export function frameIndex(offset: number, action: ActionFrames, dir: number, n: number): number {
  return offset + action.start + dir * (action.frame + action.skip) + n;
}

/** Frame number n inside an action after `elapsedMs` of looping. */
export function animationFrame(action: ActionFrames, elapsedMs: number): number {
  return action.ftime > 0 ? Math.floor(elapsedMs / action.ftime) % action.frame : 0;
}

/** MShare.pas:824-840 GetMonImg, for appr < 1000. */
export function monsterLibrary(appr: number): string {
  const unit = Math.floor(appr / 10);
  if (unit === 80) return 'dragon';
  if (unit === 90) return 'effect';
  return `mon${unit + 1}`;
}

/** Share.pas:62 NPCIMAGESFILE; MShare.pas:570,682 g_WNpcImgImages. */
export const NPC_LIB = 'npc';

const NPC_DEATH: ActionFrames = a(0, 1, 0, 0);
const npcTable = (stand: ActionFrames, attack: ActionFrames): MonsterFrames => ({
  stand,
  walk: stand,
  attack,
  struck: stand,
  die: stand,
  death: NPC_DEATH,
});

/** NPC actions (MirClient/Actor.pas:336-380). NPC sprites have 3 directions; stand/attack strides are 10. */
export const MA35: MonsterFrames = npcTable(a(0, 4, 6, 200), a(30, 10, 0, 150));
export const MA36: MonsterFrames = npcTable(a(0, 4, 6, 200), a(30, 20, 0, 150));
export const MA37: MonsterFrames = npcTable(a(30, 4, 6, 200), a(30, 4, 6, 200));
export const MA41: MonsterFrames = npcTable(a(0, 4, 6, 200), a(0, 4, 6, 200));
export const MA46: MonsterFrames = npcTable(a(0, 4, 6, 200), a(0, 4, 6, 200));

/** MirClient/Actor.pas:886-917 GetRaceByPM for RCC_MERCHANT (50) by Appr. */
export function npcFrames(appr: number): MonsterFrames {
  if (appr === 23) return MA36;
  if (appr === 24 || appr === 25 || appr === 27 || appr === 32) return MA37;
  if ((appr >= 35 && appr <= 41) || (appr >= 48 && appr <= 50) || appr === 52 || appr === 53) return MA41;
  if (appr >= 42 && appr <= 47) return MA46;
  return MA35;
}

/** MirClient/Actor.pas:1168-1216 GetNpcOffset. */
export function npcOffset(appr: number): number {
  if (appr < 0) return 0;
  if (appr <= 22) return appr * 60;
  if (appr === 23) return 1380;
  if (appr <= 25) return (appr - 24) * 60 + 1470;
  if (appr === 27 || appr === 32) return (appr - 26) * 60 + 1620 - 30;
  if (appr <= 41) return (appr - 26) * 60 + 1620;
  if (appr <= 43) return 2580;
  if (appr <= 47) return 2640;
  if (appr <= 50) return (appr - 48) * 60 + 2700;
  if (appr === 51) return 2880;
  if (appr === 52) return 2960;
  if (appr === 53) return 3020;
  if (appr <= 57) return (appr - 54) * 60 + 3070;
  if (appr === 58) return 3270;
  if (appr === 59) return 3290;
  if (appr === 60) return 3330;
  if (appr <= 64) return 3350;
  if (appr === 65) return 3430;
  if (appr === 66) return 3450;
  if (appr === 67) return 3500;
  if (appr === 68) return 3570;
  if (appr <= 74) return (appr - 69) * 20 + 3610;
  if (appr === 75) return 3730;
  if (appr === 76) return 3810;
  if (appr <= 80) return (appr - 77) * 20 + 3850;
  if (appr === 81) return 4070;
  if (appr === 82) return 4110;
  if (appr === 83) return 4150;
  return 0;
}
