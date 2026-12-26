// Top-right minimap overlay (MirClient/PlayScn.pas:800-912 DrawMiniMap & FState.pas:5614-5628).
// Modes cycle 0 (hidden) -> 1 (translucent) -> 2 (opaque) -> 0; draws 120x120 mmap crop + 3x3 radar dots.
import { Container, Graphics, Rectangle, Sprite, Text, Texture } from 'pixi.js';
import type { BossArea } from '@mir2/shared/game/bosses';
import { RCC_MERCHANT } from '@mir2/shared/protocol/idents';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';
import { mirRgb } from './palette';
import { MINIMAP_RECT, MMAP_LIB } from './uiLayout';

export type MiniMapMode = 0 | 1 | 2;

export interface MiniMapActorDot {
  x: number;
  y: number;
  name: string;
  race: number;
  dead: boolean;
  isSelf: boolean;
}

export interface DebugMiniMapState {
  visible: boolean;
  mode: MiniMapMode;
  /** Gate markers on the current map (entrances only). */
  gates: number;
  /** The destination titles written beside the gate markers of the full map (empty while it is closed). */
  gateTitles: string[];
  /** Boss spawn areas on the current map. */
  bosses: number;
  /** The boss names written beside the areas of the full map (empty while it is closed). */
  bossTitles: string[];
  mapIndex: number;
  /** Full region map (Tab) drawn. */
  full: boolean;
}

export interface MiniMapViewport {
  srcX: number;
  srcY: number;
  w: number;
  h: number;
}

const DOT_COLOR_NPC = 218;
const DOT_COLOR_HOSTILE = 249;
const DOT_COLOR_GROUP = 251;
const DOT_COLOR_PET = 252;
const DOT_COLOR_HUMAN = 255;
const RADAR_RADIUS = 20;
/** The server's VIEW_RANGE: inside it the client knows every monster itself, as a live actor. */
const LIVE_RANGE = 12;
const BLINK_MS = 300;

/**
 * Full region map (client option, not Delphi: the 1.76 client only has the 120x120 crop). Tab shows the whole mmap
 * picture scaled into this screen area (800x600 game screen, title line above it).
 */
export const FULL_MAP_AREA = { x: 20, y: 40, w: 760, h: 540 } as const;

export interface FullMapLayout {
  scale: number;
  x: number;
  y: number;
  w: number;
  h: number;
}

/** Scale (never above 1:1) and centred position of a `texW` x `texH` mmap picture inside FULL_MAP_AREA. */
export function fullMapLayout(texW: number, texH: number): FullMapLayout {
  const scale = Math.min(1, FULL_MAP_AREA.w / texW, FULL_MAP_AREA.h / texH);
  const w = Math.round(texW * scale);
  const h = Math.round(texH * scale);
  return {
    scale, w, h,
    x: FULL_MAP_AREA.x + Math.floor((FULL_MAP_AREA.w - w) / 2),
    y: FULL_MAP_AREA.y + Math.floor((FULL_MAP_AREA.h - h) / 2),
  };
}

/** Computes clamped 120x120 source rectangle centred on player map cell (`(x * 48) / 32, y`). */
export function miniMapViewport(texW: number, texH: number, selfX: number, selfY: number): MiniMapViewport {
  const w = Math.min(MINIMAP_RECT.w, texW);
  const h = Math.min(MINIMAP_RECT.h, texH);
  const mx = Math.floor((selfX * 48) / 32);
  const my = selfY;
  const srcX = Math.max(0, Math.min(Math.max(0, texW - w), mx - Math.floor(MINIMAP_RECT.w / 2)));
  const srcY = Math.max(0, Math.min(Math.max(0, texH - h), my - Math.floor(MINIMAP_RECT.h / 2)));
  return { srcX, srcY, w, h };
}

/** Palette RGB color for a living actor dot on the minimap (PlayScn.pas:852-883). */
export function miniMapDotColor(
  a: Pick<MiniMapActorDot, 'race' | 'name'>,
  selfName: string,
  groupMembers: ReadonlySet<string>,
): number {
  if (a.race === RCC_MERCHANT || a.race === 45 || a.race === 12 || a.race === 9) return mirRgb(DOT_COLOR_NPC);
  if (groupMembers.has(a.name)) return mirRgb(DOT_COLOR_GROUP);
  const lp = a.name.indexOf('(');
  const rp = a.name.indexOf(')', lp + 1);
  if (lp >= 0 && rp > lp && selfName !== '') {
    const owner = a.name.slice(lp + 1, rp).trim();
    if (owner.toLowerCase() === selfName.toLowerCase()) return mirRgb(DOT_COLOR_PET);
  }
  if (a.race === 0) return mirRgb(DOT_COLOR_HUMAN);
  return mirRgb(DOT_COLOR_HOSTILE);
}

/** A gate cell of the current map (server GET /api/gates, from MapInfo.txt) and the map it leads to. */
export interface MiniMapGate {
  x: number;
  y: number;
  to: string;
  /** The MapInfo title of `to` (e.g. 疾风殿); the full map writes it next to the marker. */
  toTitle?: string;
  /** The gate leads nowhere (the map is not shipped); the full map adds 不可达 to the title. */
  closed?: boolean;
}

/** The title beside a full map gate marker: the destination, plus 不可达 for a gate that leads nowhere. */
export function gateTitle(g: MiniMapGate): string {
  const t = g.toTitle ?? g.to;
  return g.closed ? `${t}(不可达)` : t;
}

/** Not Delphi: the full map writes the destination title beside each gate marker, in the gate colour. */
/** The width of a gate title in 12 px SimSun: 12 px per CJK character, 6 px per other character (no text metrics). */
export function gateLabelWidth(title: string): number {
  let w = 0;
  for (const ch of title) w += ch.charCodeAt(0) > 0xff ? 12 : 6;
  return w;
}

const GATE_LABEL_STYLE = { fontFamily: 'SimSun, monospace', fontSize: 12, fill: 0xffff00, stroke: { color: 0x000000, width: 2 } };

/** Not Delphi: gate markers are yellow hollow squares (small map 5 px, full map 7 px). */
const GATE_COLOR = 0xffff00;

/** Not Delphi: boss spawn areas are red ellipses (the mongen range; mmap pixels are 1.5 per cell across) with a dot. */
const BOSS_COLOR = 0xff3030;
const BOSS_DEAD_COLOR = 0x909090;
const BOSS_LABEL_STYLE = { ...GATE_LABEL_STYLE, fill: BOSS_COLOR };

/**
 * Where a boss area is drawn on a map of mapW x mapH cells: the centre moved onto the map (a mongen centre can be off
 * it), and `whole` when the range covers the whole map (no ring then: the boss can spawn anywhere).
 */
export function bossPlace(b: BossArea, mapW: number, mapH: number): { x: number; y: number; whole: boolean } {
  const whole = b.x - b.range <= 0 && b.x + b.range >= mapW - 1 && b.y - b.range <= 0 && b.y + b.range >= mapH - 1;
  return { x: Math.max(0, Math.min(mapW - 1, b.x)), y: Math.max(0, Math.min(mapH - 1, b.y)), whole };
}

/** A countdown as m:ss, or h:mm:ss from one hour. */
export function bossCountdown(ms: number): string {
  const s = Math.max(0, Math.ceil(ms / 1000));
  const two = (n: number): string => String(n).padStart(2, '0');
  const h = Math.floor(s / 3600);
  return h > 0 ? `${h}:${two(Math.floor(s / 60) % 60)}:${two(s % 60)}` : `${Math.floor(s / 60)}:${two(s % 60)}`;
}

/**
 * The title beside a full map boss area: the name, the count when more than one spawns there, 全图 for a whole map.
 * When some are missing: how many are alive (of more than one) and the time until the others come back.
 */
export function bossTitle(b: BossArea, whole = false): string {
  const name = `${b.count > 1 ? `${b.name}x${b.count}` : b.name}${whole ? '(全图)' : ''}`;
  if (b.respawnMs === undefined) return name;
  const some = b.count > 1 && b.alive ? ` 存活${b.alive}` : '';
  return `${name}${some} ${b.respawnMs > 0 ? bossCountdown(b.respawnMs) : '即将刷新'}`;
}

/** Red while a boss of the area is alive (or the state is unknown), grey while all are dead. */
function bossColor(b: BossArea): number {
  return b.alive === 0 ? BOSS_DEAD_COLOR : BOSS_COLOR;
}

/** Ellipse radii of a boss area in mmap pixels (at least 3 x 2, so a range 0 spawn still shows a ring). */
export function bossRadii(range: number, scale = 1): { rx: number; ry: number } {
  return { rx: Math.max(3, range * 1.5 * scale), ry: Math.max(2, range * scale) };
}

/**
 * Gates worth a marker: into another region or a dungeon. Doors into town buildings (map ids of 4 or more digits,
 * e.g. 0101 inn, 0108 drug store, 1001 weapon shop) are left out, so a town does not fill with squares.
 */
export function isEntranceGate(to: string): boolean {
  return !/^\d{4,}$/.test(to);
}

/**
 * One marker per entrance: gate cells to the same map within 3 cells of each other (a region edge has 18 or more side
 * by side) become one gate at their rounded centre.
 */
export function groupGates(gates: readonly MiniMapGate[]): MiniMapGate[] {
  const groups: MiniMapGate[][] = [];
  for (const g of gates) {
    const near = groups.find((grp) => grp[0].to === g.to && grp.some((o) => Math.max(Math.abs(o.x - g.x), Math.abs(o.y - g.y)) <= 3));
    if (near) near.push(g);
    else groups.push([g]);
  }
  return groups.map((grp) => ({
    x: Math.round(grp.reduce((n, g) => n + g.x, 0) / grp.length),
    y: Math.round(grp.reduce((n, g) => n + g.y, 0) / grp.length),
    to: grp[0].to,
    ...(grp[0].toTitle !== undefined ? { toTitle: grp[0].toTitle } : {}),
    ...(grp[0].closed ? { closed: true } : {}),
  }));
}

export class MiniMapView {
  readonly view = new Container();
  mode: MiniMapMode = 0;
  /** Called when the mode changes (the play scene saves it). */
  onModeChange?: (mode: MiniMapMode) => void;
  /** 0-based atlas index inside `mmap`, or -1 when unavailable/hidden. */
  mapIndex = -1;
  private pendingLevel: MiniMapMode = 1;
  /** The open request came from a map change, not from the player (see `unavailable`). */
  private autoRequest = false;
  /** Full region map open (Tab). */
  fullOpen = false;
  /** Goes above the game windows (Hud topLayer). */
  readonly fullView = new Container();
  private readonly fullBg = new Graphics();
  private readonly fullSprite = new Sprite();
  private readonly fullDotsG = new Graphics();
  /** One Text per gate marker on the full map (reused between frames). */
  private readonly fullGateLabels = new Container();
  /** One Text per boss area on the full map. */
  private readonly fullBossLabels = new Container();
  private readonly fullTitleText = new Text({
    text: '',
    style: { fontFamily: 'SimSun, monospace', fontSize: 13, fill: 0xffffff, stroke: { color: 0x000000, width: 2 } },
  });
  private readonly fullHint = new Text({
    text: 'Tab',
    style: { fontFamily: 'SimSun, monospace', fontSize: 12, fill: 0xb0b0b0, stroke: { color: 0x000000, width: 2 } },
  });
  private fullTextureIndex = -1;
  private fullDotList: { x: number; y: number }[] = [];
  private gates: MiniMapGate[] = [];
  /** Not Delphi: the cells of every AI bot on the map (GET /api/bots/dots), drawn as white human dots. */
  private botDots: readonly (readonly [number, number])[] = [];
  /** Not Delphi: the cells of every wild monster on the map (same request), drawn as red dots. */
  private monsterDots: readonly (readonly [number, number])[] = [];
  private monsterVersion = 0;
  /** The monster layers are redrawn only when their key changes: a map holds up to about 3000 monsters. */
  private readonly monsterG = new Graphics();
  private readonly fullMonsterG = new Graphics();
  private monsterKey = '';
  private fullMonsterKey = '';
  private monsterList: { x: number; y: number }[] = [];
  private fullMonsterList: { x: number; y: number }[] = [];
  private bosses: BossArea[] = [];
  /** Boss areas of the small map, clipped to it by bossMask. */
  private readonly bossG = new Graphics();
  private readonly bossMask = new Graphics();
  /** Boss rings of the full map, clipped to the map picture by fullBossMask. */
  private readonly fullBossG = new Graphics();
  private readonly fullBossMask = new Graphics();
  private fullGateList: { x: number; y: number }[] = [];
  private frameTex: FrameTexture | null = null;
  private loadingIndex = -1;
  private cropKey = '';
  private readonly bg = new Graphics();
  private readonly mapSprite = new Sprite();
  private readonly dots = new Graphics();

  constructor(private readonly loader: LibraryLoader, private readonly onRequest: () => void) {
    this.view.position.set(MINIMAP_RECT.x, MINIMAP_RECT.y);
    this.view.visible = false;
    this.bossMask.rect(0, 0, MINIMAP_RECT.w, MINIMAP_RECT.h).fill(0xffffff);
    this.bossG.mask = this.bossMask;
    this.view.addChild(this.bg, this.mapSprite, this.bossMask, this.bossG, this.monsterG, this.dots);
    this.fullView.visible = false;
    this.fullBossG.mask = this.fullBossMask;
    this.fullView.addChild(
      this.fullBg, this.fullSprite, this.fullBossMask, this.fullBossG, this.fullMonsterG, this.fullDotsG, this.fullGateLabels, this.fullBossLabels, this.fullTitleText,
      this.fullHint,
    );
  }

  /** Tab: opens or closes the full region map; asks for the minimap index if it is not known (without the small map). */
  toggleFull(): void {
    this.fullOpen = !this.fullOpen;
    if (this.fullOpen && this.mapIndex < 0) {
      this.pendingLevel = this.mode;
      this.autoRequest = false;
      this.onRequest();
    }
  }

  /** The gates of the current map; only entrances (isEntranceGate) get a marker, one per group (groupGates). */
  setGates(gates: readonly MiniMapGate[]): void {
    this.gates = groupGates(gates.filter((g) => isEntranceGate(g.to)));
  }

  /** The AI bot cells of the current map (server GET /api/bots/dots). */
  setBotDots(dots: readonly (readonly [number, number])[]): void {
    this.botDots = dots;
  }

  /** The monster cells of the current map (server GET /api/bots/dots). */
  setMonsterDots(dots: readonly (readonly [number, number])[]): void {
    this.monsterDots = dots;
    this.monsterVersion++;
  }

  /** Positions of the monster dots drawn on the small map (tests). */
  miniMonsters(): { x: number; y: number }[] {
    return this.monsterList;
  }

  /** Screen positions of the monster dots drawn on the full map (tests). */
  fullMonsters(): { x: number; y: number }[] {
    return this.fullMonsterList;
  }

  /** The small map or the full map is open, so the dots are worth asking for. */
  get wantsBotDots(): boolean {
    return (this.mode > 0 || this.fullOpen) && this.mapIndex >= 0;
  }

  /** The boss spawn areas of the current map (GET /api/gates `bosses`; with their timers, GET /api/bots/dots). */
  setBosses(bosses: readonly BossArea[]): void {
    this.bosses = [...bosses];
  }

  /** Screen positions of the gate markers drawn on the full map (tests). */
  fullGates(): { x: number; y: number }[] {
    return this.fullGateList;
  }

  /** The destination titles written beside the full map gate markers, in marker order (tests). */
  fullGateTitles(): string[] {
    return this.fullGateLabels.children.filter((t) => t.visible).map((t) => (t as Text).text);
  }

  /** Screen positions of the dots drawn on the full map (tests). */
  fullDots(): { x: number; y: number }[] {
    return this.fullDotList;
  }

  fullTitle(): string {
    return this.fullTitleText.text;
  }

  /** Cycles hidden -> translucent (1) -> opaque (2) -> hidden (FState.pas:5614-5628). */
  cycleMode(): void {
    if (this.mode === 0 || this.mapIndex < 0) {
      this.pendingLevel = 1;
      this.autoRequest = false;
      this.onRequest();
      return;
    }
    this.setMode(this.mode === 1 ? 2 : 0);
  }

  /**
   * Re-requests the map index after a map change when the minimap or the full map is open. The mode and the full map
   * stay as the player left them (client choice: Delphi turns the minimap off when a map has none, so it was gone
   * after a visit to a house or a dungeon floor without one).
   */
  resetForMapChange(): void {
    this.bosses = [];
    this.botDots = [];
    this.setMonsterDots([]);
    this.mapIndex = -1;
    this.frameTex = null;
    this.loadingIndex = -1;
    this.cropKey = '';
    if (this.mode > 0 || this.fullOpen) {
      this.pendingLevel = this.mode;
      this.autoRequest = true;
      this.onRequest();
    }
  }

  /**
   * SM_READMINIMAP_FAIL. After a map change: hides the minimap until a map with one, closes the full map, and returns false (no message).
   * After the player's own request: turns it off (clear) and returns true (show "没有可用的小地图").
   */
  unavailable(): boolean {
    if (this.autoRequest) {
      this.autoRequest = false;
      this.fullOpen = false; // the full map is a modal view: it closes, the small minimap mode stays
      this.mapIndex = -1;
      this.frameTex = null;
      this.loadingIndex = -1;
      this.cropKey = '';
      return false;
    }
    this.clear();
    return true;
  }

  /**
   * Not Delphi: opens the minimap in a saved mode after login. Like a map change, a map without a minimap only hides it
   * (no message) and keeps the mode.
   */
  restore(mode: MiniMapMode): void {
    if (mode === 0) return;
    this.mode = mode;
    this.pendingLevel = mode;
    this.autoRequest = true;
    this.onRequest();
  }

  private setMode(mode: MiniMapMode): void {
    if (mode === this.mode) return;
    this.mode = mode;
    this.onModeChange?.(mode);
  }

  /** SM_READMINIMAP_OK: `oneBasedIdx >= 1` (`ClientGetReadMiniMap`, ClMain.pas:6658-6664). */
  setMapIndex(oneBasedIdx: number): void {
    if (oneBasedIdx < 1) {
      this.clear();
      return;
    }
    const zeroBased = oneBasedIdx - 1;
    this.autoRequest = false;
    this.mapIndex = zeroBased;
    this.setMode(this.pendingLevel);
    if (this.loadingIndex !== zeroBased) {
      this.loadingIndex = zeroBased;
      this.frameTex = null;
      this.cropKey = '';
      void this.loader.frame(MMAP_LIB, zeroBased).then((f) => {
        if (this.mapIndex === zeroBased && !this.view.destroyed) {
          this.frameTex = f;
          this.cropKey = '';
        }
      }, () => {});
    }
  }

  /** SM_READMINIMAP_FAIL. */
  clear(): void {
    this.fullOpen = false;
    this.setMode(0);
    this.mapIndex = -1;
    this.frameTex = null;
    this.loadingIndex = -1;
    this.cropKey = '';
  }

  debugState(): DebugMiniMapState {
    return {
      visible: this.mode > 0 && this.mapIndex >= 0,
      mode: this.mode,
      mapIndex: this.mapIndex >= 0 ? this.mapIndex + 1 : -1,
      full: this.fullView.visible,
      gates: this.gates.length,
      gateTitles: this.fullGateTitles(),
      bosses: this.bosses.length,
      bossTitles: this.fullBossLabels.children.filter((t) => t.visible).map((t) => (t as Text).text),
    };
  }

  update(
    self: { x: number; y: number; name: string } | null,
    actors: readonly MiniMapActorDot[],
    groupMembers: ReadonlySet<string>,
    now: number,
    title = '',
  ): void {
    this.updateFull(self, actors, groupMembers, now, title);
    const shown = this.mode > 0 && this.mapIndex >= 0 && self !== null;
    this.view.visible = shown;
    if (!shown || !self) return;

    const alpha = this.mode === 1 ? 0.65 : 1;
    this.bg.clear().rect(0, 0, MINIMAP_RECT.w, MINIMAP_RECT.h).fill({ color: 0x000000, alpha: 0.7 * alpha });
    this.mapSprite.alpha = alpha;

    let vp: MiniMapViewport = { srcX: 0, srcY: 0, w: MINIMAP_RECT.w, h: MINIMAP_RECT.h };
    if (this.frameTex) {
      vp = miniMapViewport(this.frameTex.width, this.frameTex.height, self.x, self.y);
      const key = `${this.mapIndex}|${vp.srcX}|${vp.srcY}|${vp.w}|${vp.h}`;
      if (key !== this.cropKey && vp.w > 0 && vp.h > 0) {
        this.cropKey = key;
        const fr = this.frameTex.texture.frame;
        this.mapSprite.texture = new Texture({
          source: this.frameTex.texture.source,
          frame: new Rectangle(fr.x + vp.srcX, fr.y + vp.srcY, vp.w, vp.h),
        });
      }
      this.mapSprite.visible = vp.w > 0 && vp.h > 0;
    } else {
      vp = miniMapViewport(Math.max(MINIMAP_RECT.w, Math.floor((self.x * 48) / 32) + 60), Math.max(MINIMAP_RECT.h, self.y + 60), self.x, self.y);
      this.mapSprite.visible = false;
    }

    this.bossG.clear();
    if (this.frameTex) {
      const mapW = Math.floor((this.frameTex.width * 32) / 48);
      for (const b of this.bosses) {
        const at = bossPlace(b, mapW, this.frameTex.height);
        const cx = Math.floor((at.x * 48) / 32) - vp.srcX;
        const cy = at.y - vp.srcY;
        const { rx, ry } = bossRadii(b.range);
        if (cx + rx < 0 || cy + ry < 0 || cx - rx > MINIMAP_RECT.w || cy - ry > MINIMAP_RECT.h) continue;
        if (at.whole) continue;
        this.bossG.ellipse(cx, cy, rx, ry).stroke({ color: bossColor(b), width: 1 });
        this.bossG.rect(cx - 1, cy - 1, 3, 3).fill(bossColor(b));
      }
    }

    const monsterKey = `${this.monsterVersion}|${vp.srcX}|${vp.srcY}|${self.x}|${self.y}`;
    if (monsterKey !== this.monsterKey) {
      this.monsterKey = monsterKey;
      this.monsterList = this.drawMonsters(this.monsterG, self, (x, y) => {
        const dx = Math.floor((x * 48) / 32) - vp.srcX;
        const dy = y - vp.srcY;
        return dx < 0 || dy < 0 || dx >= MINIMAP_RECT.w - 2 || dy >= MINIMAP_RECT.h - 2 ? null : { x: dx, y: dy };
      });
    }

    this.dots.clear();
    for (const g of this.gates) {
      const dx = Math.floor((g.x * 48) / 32) - vp.srcX;
      const dy = g.y - vp.srcY;
      if (dx < 2 || dy < 2 || dx >= MINIMAP_RECT.w - 3 || dy >= MINIMAP_RECT.h - 3) continue;
      this.dots.rect(dx - 2, dy - 2, 5, 5).stroke({ color: GATE_COLOR, width: 1, alignment: 1 });
    }
    for (const [bx, by] of this.botDots) {
      const dx = Math.floor((bx * 48) / 32) - vp.srcX;
      const dy = by - vp.srcY;
      if (dx < 0 || dy < 0 || dx >= MINIMAP_RECT.w - 2 || dy >= MINIMAP_RECT.h - 2) continue;
      this.dots.rect(dx, dy, 3, 3).fill(mirRgb(DOT_COLOR_HUMAN));
    }
    for (const a of actors) {
      if (a.dead || a.isSelf) continue;
      if (Math.abs(a.x - self.x) > RADAR_RADIUS || Math.abs(a.y - self.y) > RADAR_RADIUS) continue;
      const dx = Math.floor((a.x * 48) / 32) - vp.srcX;
      const dy = a.y - vp.srcY;
      if (dx < 0 || dy < 0 || dx >= MINIMAP_RECT.w - 2 || dy >= MINIMAP_RECT.h - 2) continue;
      this.dots.rect(dx, dy, 3, 3).fill(miniMapDotColor(a, self.name, groupMembers));
    }

    const blinkOn = Math.floor(now / BLINK_MS) % 2 === 0;
    if (blinkOn) {
      const sx = Math.floor((self.x * 48) / 32) - vp.srcX;
      const sy = self.y - vp.srcY;
      if (sx >= 0 && sy >= 0 && sx < MINIMAP_RECT.w - 2 && sy < MINIMAP_RECT.h - 2) {
        this.dots.rect(sx, sy, 3, 3).fill(mirRgb(DOT_COLOR_HUMAN));
      }
    }
  }

  private updateFull(
    self: { x: number; y: number; name: string } | null,
    actors: readonly MiniMapActorDot[],
    groupMembers: ReadonlySet<string>,
    now: number,
    title: string,
  ): void {
    const tex = this.frameTex;
    const shown = this.fullOpen && this.mapIndex >= 0 && self !== null && tex !== null;
    this.fullView.visible = shown;
    this.fullDotList = [];
    this.fullGateList = [];
    if (!shown || !self || !tex) return;
    const l = fullMapLayout(tex.width, tex.height);
    this.fullBg.clear().rect(0, 0, 800, 600).fill({ color: 0x000000, alpha: 0.75 });
    if (this.fullTextureIndex !== this.mapIndex) {
      this.fullTextureIndex = this.mapIndex;
      this.fullSprite.texture = tex.texture;
    }
    this.fullSprite.position.set(l.x, l.y);
    this.fullSprite.width = l.w;
    this.fullSprite.height = l.h;
    const at = (x: number, y: number) => ({ x: l.x + Math.floor(((x * 48) / 32) * l.scale), y: l.y + Math.floor(y * l.scale) });
    this.fullDotsG.clear();
    this.gates.forEach((g, i) => {
      const p = at(g.x, g.y);
      this.fullDotsG.rect(p.x - 3, p.y - 3, 7, 7).stroke({ color: GATE_COLOR, width: 1, alignment: 1 });
      this.fullGateList.push(p);
      this.placeLabel(this.fullGateLabels, GATE_LABEL_STYLE, i, gateTitle(g), p);
    });
    for (let i = this.gates.length; i < this.fullGateLabels.children.length; i++) this.fullGateLabels.children[i].visible = false;
    this.fullBossMask.clear().rect(l.x, l.y, l.w, l.h).fill(0xffffff);
    this.fullBossG.clear();
    const mapW = Math.floor((tex.width * 32) / 48);
    const placed: { x: number; y: number }[] = [];
    this.bosses.forEach((b, i) => {
      const where = bossPlace(b, mapW, tex.height);
      const p = at(where.x, where.y);
      if (!where.whole) {
        const { rx, ry } = bossRadii(b.range, l.scale);
        this.fullBossG.ellipse(p.x, p.y, rx, ry).stroke({ color: bossColor(b), width: 1 });
        this.fullDotsG.rect(p.x - 2, p.y - 2, 5, 5).fill(bossColor(b));
      }
      // A whole-map boss has no place: its label goes in the top-left corner of the picture. Labels on one spot go
      // one line below each other.
      const lp = where.whole ? { x: l.x - 4, y: l.y + 9 } : { x: p.x, y: p.y };
      while (placed.some((q) => Math.abs(q.x - lp.x) < 12 && Math.abs(q.y - lp.y) < 14)) lp.y += 14;
      placed.push(lp);
      this.placeLabel(this.fullBossLabels, BOSS_LABEL_STYLE, i, bossTitle(b, where.whole), lp);
    });
    for (let i = this.bosses.length; i < this.fullBossLabels.children.length; i++) this.fullBossLabels.children[i].visible = false;
    const monsterKey = `${this.monsterVersion}|${this.mapIndex}|${self.x}|${self.y}`;
    if (monsterKey !== this.fullMonsterKey) {
      this.fullMonsterKey = monsterKey;
      this.fullMonsterList = this.drawMonsters(this.fullMonsterG, self, (x, y) => {
        const p = at(x, y);
        return { x: p.x - 1, y: p.y - 1 };
      });
    }
    for (const [bx, by] of this.botDots) {
      const p = at(bx, by);
      this.fullDotsG.rect(p.x - 1, p.y - 1, 3, 3).fill(mirRgb(DOT_COLOR_HUMAN));
    }
    for (const a of actors) {
      if (a.dead || a.isSelf) continue;
      const p = at(a.x, a.y);
      this.fullDotsG.rect(p.x - 1, p.y - 1, 3, 3).fill(miniMapDotColor(a, self.name, groupMembers));
      this.fullDotList.push(p);
    }
    if (Math.floor(now / BLINK_MS) % 2 === 0) {
      const p = at(self.x, self.y);
      this.fullDotsG.rect(p.x - 2, p.y - 2, 5, 5).fill(mirRgb(DOT_COLOR_HUMAN));
      this.fullDotList.push(p);
    }
    const t = `${title} ${self.x}:${self.y}`;
    if (this.fullTitleText.text !== t) this.fullTitleText.text = t;
    this.fullTitleText.position.set(l.x, l.y - 20);
    this.fullHint.position.set(l.x + l.w - 30, l.y - 20);
  }

  /**
   * Not Delphi: a red dot for every monster outside the view range. Inside it the live actors draw them (the server
   * list is up to 2 s old, so a second dot would trail each monster). All squares go into one path and one fill.
   * `place` gives the corner of a square, or null when it is off the picture. Returns the corners drawn.
   */
  private drawMonsters(
    g: Graphics,
    self: { x: number; y: number },
    place: (x: number, y: number) => { x: number; y: number } | null,
  ): { x: number; y: number }[] {
    const drawn: { x: number; y: number }[] = [];
    g.clear();
    for (const [x, y] of this.monsterDots) {
      if (Math.abs(x - self.x) <= LIVE_RANGE && Math.abs(y - self.y) <= LIVE_RANGE) continue;
      const p = place(x, y);
      if (!p) continue;
      g.rect(p.x, p.y, 3, 3);
      drawn.push(p);
    }
    if (drawn.length > 0) g.fill(mirRgb(DOT_COLOR_HOSTILE));
    return drawn;
  }

  /** The title beside marker i: right of the square, or left of it when it would run off the 800 px screen. */
  private placeLabel(box: Container, style: typeof GATE_LABEL_STYLE, i: number, title: string, p: { x: number; y: number }): void {
    let t = box.children[i] as Text | undefined;
    if (!t) {
      t = new Text({ text: '', style });
      box.addChild(t);
    }
    if (t.text !== title) t.text = title;
    t.visible = true;
    const w = gateLabelWidth(title);
    const right = p.x + 6;
    t.position.set(right + w <= 800 ? right : p.x - 6 - w, p.y - 7);
  }
}
