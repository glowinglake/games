/**
 * Canvas 2D battle renderer. Pixel-art tiles / sprites are loaded from
 * public/assets; procedural fallbacks keep the game playable if an asset is
 * missing (e.g. before `npm run assets` has been run).
 */
import { cellKey, chebyshev } from '../core/grid';
import { previewAttack } from '../core/combat';
import type { Battle } from '../core/battle';
import type { Cell, TerrainDef, Unit } from '../core/types';
import { classOf, familyOf, unitEffects } from '../core/unit';

export const TILE = 64;
const SPRITE_W = 64;
const SPRITE_H = 80;

const GROUND_TERRAINS = new Set(['plain', 'grass', 'wasteland']);
const WATER_TERRAINS = new Set(['river', 'shallow']);

const GROUND_BASE: Record<string, { r: number; g: number; b: number; amp: number }> = {
  plain: { r: 111, g: 95, b: 58, amp: 16 },
  grass: { r: 79, g: 122, b: 58, amp: 16 },
  wasteland: { r: 138, g: 122, b: 90, amp: 20 },
};

const WATER_BASE: Record<string, { r: number; g: number; b: number }> = {
  river: { r: 47, g: 95, b: 154 },
  shallow: { r: 111, g: 176, b: 192 },
};

function lattice(x: number, y: number, seed: number): number {
  const value = Math.sin(x * 127.1 + y * 311.7 + seed) * 43758.5453;
  return value - Math.floor(value);
}

function smoothNoise(x: number, y: number, scale: number, seed: number): number {
  const xs = x / scale;
  const ys = y / scale;
  const x0 = Math.floor(xs);
  const y0 = Math.floor(ys);
  const fx = xs - x0;
  const fy = ys - y0;
  const u = fx * fx * (3 - 2 * fx);
  const v = fy * fy * (3 - 2 * fy);
  const n00 = lattice(x0, y0, seed);
  const n10 = lattice(x0 + 1, y0, seed);
  const n01 = lattice(x0, y0 + 1, seed);
  const n11 = lattice(x0 + 1, y0 + 1, seed);
  return (n00 * (1 - u) + n10 * u) * (1 - v) + (n01 * (1 - u) + n11 * u) * v;
}

/** Terrain ids that have hand-generated variants (-v1/-v2). */
const VARIANT_TERRAINS = new Set([
  'plain',
  'grass',
  'forest',
  'wasteland',
  'mountain',
]);
const STRUCTURE_TERRAINS = new Set(['wall', 'house', 'tower', 'mountain', 'forest', 'camp', 'treasure']);

/** Average colour per terrain, used for soft edge blending between terrain types. */
const TERRAIN_TINT: Record<string, string> = {
  plain: '#7a6a3e',
  grass: '#4f7a3a',
  forest: '#2f5327',
  mountain: '#6a655b',
  wasteland: '#8a7a5a',
  shallow: '#6fb0c0',
  river: '#2f5f9a',
  bridge: '#8a6a3f',
  city: '#7a756b',
  house: '#8a5a3a',
  camp: '#96783f',
  tower: '#6f6a5e',
  treasure: '#a08033',
  wall: '#5a5550',
};

export type ActionMode = 'idle' | 'move' | 'attack' | 'tactic' | 'item';

export interface BattleViewState {
  selectedUid?: string;
  mode: ActionMode;
  reachable?: Set<string>;
  attackCells?: Set<string>;
  tacticCells?: Set<string>;
  pathCells?: Cell[];
  hoverCell?: Cell;
}

interface Popup {
  text: string;
  color: string;
  x: number;
  y: number;
  born: number;
}

interface Shake {
  born: number;
}

const TERRAIN_FALLBACK: Record<string, { fill: string; detail: string }> = {
  plain: { fill: '#6f8f4a', detail: '#5d7a3d' },
  grass: { fill: '#5f8342', detail: '#4f7035' },
  forest: { fill: '#3f6b35', detail: '#2f5228' },
  mountain: { fill: '#7a7468', detail: '#5f5a50' },
  wasteland: { fill: '#9a8a6a', detail: '#7f7054' },
  shallow: { fill: '#7fb8c8', detail: '#659aa8' },
  river: { fill: '#3f6fa8', detail: '#2f568a' },
  bridge: { fill: '#a8834f', detail: '#8a683c' },
  city: { fill: '#8a8377', detail: '#6f695f' },
  house: { fill: '#b07a4f', detail: '#8a5d3a' },
  camp: { fill: '#b8975a', detail: '#96783f' },
  tower: { fill: '#8f8a7c', detail: '#6f6a5e' },
  treasure: { fill: '#c9a34a', detail: '#a07f33' },
  wall: { fill: '#5a5550', detail: '#423e3a' },
};

const FACTION_COLORS: Record<string, string> = {
  cao: '#4a6fa5',
  enemy: '#c8a13a',
  ally: '#4f7a4f',
};

function hash2(x: number, y: number): number {
  let h = x * 374761393 + y * 668265263;
  h = (h ^ (h >> 13)) * 1274126177;
  return ((h ^ (h >> 16)) >>> 0) / 4294967296;
}

export class BattleRenderer {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private battle: Battle;
  private view: BattleViewState = { mode: 'idle' };
  private images = new Map<string, HTMLImageElement>();
  private failed = new Set<string>();
  private popups: Popup[] = [];
  private slashes: Array<{ x: number; y: number; born: number }> = [];
  private shakes = new Map<string, Shake>();
  private lastHp = new Map<string, number>();
  private lastMp = new Map<string, number>();
  private lastPos = new Map<string, Cell>();
  private facing = new Map<string, 'down' | 'up' | 'left' | 'right'>();
  /** Smooth display position in tile coordinates (float). */
  private displayPos = new Map<string, { x: number; y: number }>();
  private tweens = new Map<
    string,
    {
      points: Array<{ x: number; y: number }>;
      start: number;
      duration: number;
      to: { x: number; y: number };
      facing: 'down' | 'up' | 'left' | 'right';
    }
  >();
  private batchDelay = 0;
  private hovered: Cell | null = null;
  private lastTurn = 0;
  private turnBannerAt = 0;
  private raf = 0;
  private lastFrame = 0;
  private time = 0;
  private disposed = false;

  onCellClick?: (cell: Cell, button: number) => void;
  onHover?: (cell: Cell | null) => void;

  constructor(canvas: HTMLCanvasElement, battle: Battle) {
    this.canvas = canvas;
    this.battle = battle;
    const ctx = canvas.getContext('2d');
    if (!ctx) throw new Error('Canvas 2D not supported');
    this.ctx = ctx;
    canvas.width = battle.grid.cols * TILE;
    canvas.height = battle.grid.rows * TILE;
    this.bindEvents();
    this.bootstrap();
    this.raf = requestAnimationFrame(this.tick);
  }

  private bootstrap(): void {
    for (const unit of this.battle.units) {
      this.lastHp.set(unit.uid, unit.hp);
      this.lastMp.set(unit.uid, unit.mp);
      this.lastPos.set(unit.uid, { ...unit.pos });
      this.facing.set(unit.uid, 'down');
      this.displayPos.set(unit.uid, { x: unit.pos.x, y: unit.pos.y });
      void this.ensureSprite(unit, 0);
    }
    this.lastTurn = this.battle.turn;
    this.turnBannerAt = performance.now();
  }

  setBattle(battle: Battle): void {
    this.battle = battle;
    this.popups = [];
    this.slashes = [];
    this.shakes.clear();
    this.images.clear();
    this.failed.clear();
    this.lastHp.clear();
    this.lastMp.clear();
    this.lastPos.clear();
    this.facing.clear();
    this.displayPos.clear();
    this.tweens.clear();
    this.bootstrap();
  }

  setView(view: BattleViewState): void {
    this.view = view;
  }

  /** True while any unit is still moving; used to sequence actions after movement. */
  hasActiveMotions(): boolean {
    return this.tweens.size > 0;
  }

  destroy(): void {
    this.disposed = true;
    cancelAnimationFrame(this.raf);
    this.unbindEvents();
  }

  screenToCell(clientX: number, clientY: number): Cell {
    const rect = this.canvas.getBoundingClientRect();
    const scaleX = this.canvas.width / rect.width;
    const scaleY = this.canvas.height / rect.height;
    const x = Math.floor(((clientX - rect.left) * scaleX) / TILE);
    const y = Math.floor(((clientY - rect.top) * scaleY) / TILE);
    return { x, y };
  }

  private handlers = {
    click: (event: MouseEvent) => {
      const cell = this.screenToCell(event.clientX, event.clientY);
      this.onCellClick?.(cell, event.button);
    },
    contextmenu: (event: MouseEvent) => {
      event.preventDefault();
      const cell = this.screenToCell(event.clientX, event.clientY);
      this.onCellClick?.(cell, 2);
    },
    mousemove: (event: MouseEvent) => {
      const cell = this.screenToCell(event.clientX, event.clientY);
      if (
        !this.hovered ||
        this.hovered.x !== cell.x ||
        this.hovered.y !== cell.y
      ) {
        this.hovered = cell;
        this.onHover?.(cell);
      }
    },
    mouseleave: () => {
      this.hovered = null;
      this.onHover?.(null);
    },
  };

  private bindEvents(): void {
    this.canvas.addEventListener('click', this.handlers.click);
    this.canvas.addEventListener('contextmenu', this.handlers.contextmenu);
    this.canvas.addEventListener('mousemove', this.handlers.mousemove);
    this.canvas.addEventListener('mouseleave', this.handlers.mouseleave);
  }

  private unbindEvents(): void {
    this.canvas.removeEventListener('click', this.handlers.click);
    this.canvas.removeEventListener('contextmenu', this.handlers.contextmenu);
    this.canvas.removeEventListener('mousemove', this.handlers.mousemove);
    this.canvas.removeEventListener('mouseleave', this.handlers.mouseleave);
  }

  private assetUrl(...parts: string[]): string {
    const base = (import.meta as unknown as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? './';
    return `${base}assets/${parts.join('/')}`;
  }

  private ensureImage(key: string, url: string): HTMLImageElement | null {
    if (this.failed.has(key)) return null;
    const existing = this.images.get(key);
    if (existing) return existing.complete && existing.naturalWidth > 0 ? existing : null;
    const image = new Image();
    image.onload = () => this.images.set(key, image);
    image.onerror = () => this.failed.add(key);
    image.src = url;
    this.images.set(key, image);
    return null;
  }

  private idleFrame(unit: Unit): 0 | 1 {
    let hash = 0;
    for (let index = 0; index < unit.uid.length; index += 1) {
      hash = (hash * 31 + unit.uid.charCodeAt(index)) >>> 0;
    }
    return Math.floor((this.time + (hash % 700)) / 460) % 2 === 0 ? 0 : 1;
  }

  private ensureSprite(unit: Unit, frame: 0 | 1): HTMLImageElement | null {
    const direction = this.facing.get(unit.uid) ?? 'down';
    const suffix = frame === 1 ? '-b' : '';
    const image = this.ensureImage(
      `unit:${unit.spriteKey}:${direction}:${frame}`,
      this.assetUrl('units', unit.spriteKey, `${direction}${suffix}.png`),
    );
    if (image) return image;
    if (frame === 1) {
      return this.ensureImage(
        `unit:${unit.spriteKey}:${direction}:0`,
        this.assetUrl('units', unit.spriteKey, `${direction}.png`),
      );
    }
    return null;
  }

  private ensureTileFor(terrain: TerrainDef, x: number, y: number): HTMLImageElement | null {
    if (terrain.water) {
      // One global frame for every water tile keeps wave edges seam-free.
      const frame = Math.floor(this.time / 160) % 4;
      const animated = this.ensureImage(
        `tile:${terrain.id}:f${frame}`,
        this.assetUrl('tiles', `${terrain.id}-f${frame}.png`),
      );
      if (animated) return animated;
    } else if (VARIANT_TERRAINS.has(terrain.id)) {
      // Low-frequency noise: variants form coherent patches instead of checkerboarding.
      const wave = Math.sin(x * 1.05 + y * 0.62) + Math.cos(y * 1.37 - x * 0.81);
      const variant = wave > 0.85 ? 1 : wave < -0.85 ? 2 : 0;
      if (variant > 0) {
        const variantImage = this.ensureImage(
          `tile:${terrain.id}:v${variant}`,
          this.assetUrl('tiles', `${terrain.id}-v${variant}.png`),
        );
        if (variantImage) return variantImage;
      }
    }
    return this.ensureImage(`tile:${terrain.id}`, this.assetUrl('tiles', `${terrain.id}.png`));
  }

  // -------------------------------------------------------------------------
  // Main loop
  // -------------------------------------------------------------------------

  private tick = (timestamp: number): void => {
    if (this.disposed) return;
    const dt = Math.min(50, timestamp - (this.lastFrame || timestamp));
    this.lastFrame = timestamp;
    this.time += dt;
    this.updateFx();
    this.draw();
    this.raf = requestAnimationFrame(this.tick);
  };

  private updateFx(): void {
    this.updateMotion(this.time);
    for (const unit of this.battle.units) {
      const previousHp = this.lastHp.get(unit.uid);
      if (previousHp !== undefined && unit.hp !== previousHp && unit.hp > 0 && previousHp > 0) {
        const diff = previousHp - unit.hp;
        this.spawnPopup(
          unit,
          diff > 0 ? `-${diff}` : `+${-diff}`,
          diff > 0 ? '#ff6b5a' : '#8ee07a',
        );
        this.shakes.set(unit.uid, { born: this.time });
        const pos = this.displayPos.get(unit.uid) ?? unit.pos;
        this.slashes.push({
          x: pos.x * TILE + TILE / 2,
          y: pos.y * TILE + TILE / 2,
          born: this.time,
        });
      }
      this.lastHp.set(unit.uid, unit.hp);
      const previousMp = this.lastMp.get(unit.uid);
      if (previousMp !== undefined && unit.mp !== previousMp && unit.mp < previousMp) {
        this.spawnPopup(unit, `-${previousMp - unit.mp} MP`, '#7ab8ff');
      }
      this.lastMp.set(unit.uid, unit.mp);

      const previousPos = this.lastPos.get(unit.uid);
      if (previousPos && (previousPos.x !== unit.pos.x || previousPos.y !== unit.pos.y)) {
        const dx = unit.pos.x - previousPos.x;
        const dy = unit.pos.y - previousPos.y;
        this.facing.set(
          unit.uid,
          Math.abs(dx) >= Math.abs(dy) ? (dx >= 0 ? 'right' : 'left') : dy >= 0 ? 'down' : 'up',
        );
      }
      this.lastPos.set(unit.uid, { ...unit.pos });
    }

    if (this.battle.turn !== this.lastTurn) {
      this.lastTurn = this.battle.turn;
      this.turnBannerAt = this.time;
    }
    this.popups = this.popups.filter((popup) => this.time - popup.born < 1000);
    this.slashes = this.slashes.filter((slash) => this.time - slash.born < 260);
  }

  private spawnPopup(unit: Unit, text: string, color: string): void {
    const pos = this.displayPos.get(unit.uid) ?? unit.pos;
    this.popups.push({
      text,
      color,
      x: pos.x * TILE + TILE / 2,
      y: pos.y * TILE - 6,
      born: this.time,
    });
  }

  // -------------------------------------------------------------------------
  // Movement animation
  // -------------------------------------------------------------------------

  private updateMotion(now: number): void {
    this.batchDelay = 0;
    for (const unit of this.battle.units) {
      if (unit.hp <= 0) {
        this.tweens.delete(unit.uid);
        this.displayPos.delete(unit.uid);
        continue;
      }
      if (!this.displayPos.has(unit.uid)) {
        this.displayPos.set(unit.uid, { x: unit.pos.x, y: unit.pos.y });
      }
      if (this.tweens.has(unit.uid)) continue;
      const current = this.displayPos.get(unit.uid)!;
      const dx = unit.pos.x - current.x;
      const dy = unit.pos.y - current.y;
      if (Math.abs(dx) < 0.001 && Math.abs(dy) < 0.001) continue;

      const path =
        unit.lastPath && unit.lastPath.length
          ? unit.lastPath.map((cell) => ({ x: cell.x, y: cell.y }))
          : [{ x: unit.pos.x, y: unit.pos.y }];
      unit.lastPath = undefined;
      const points = [{ ...current }, ...path];
      const last = points[points.length - 1];
      if (last.x !== unit.pos.x || last.y !== unit.pos.y) {
        points.push({ x: unit.pos.x, y: unit.pos.y });
      }

      const delay = Math.min(this.batchDelay, 420);
      this.batchDelay += 80;
      this.tweens.set(unit.uid, {
        points,
        start: now + delay,
        duration: Math.max(180, Math.min(680, path.length * 110)),
        to: { x: unit.pos.x, y: unit.pos.y },
        facing: this.facingFromPoints(points),
      });
    }

    for (const [uid, tween] of [...this.tweens]) {
      if (now < tween.start) continue;
      const progress = Math.min(1, (now - tween.start) / tween.duration);
      const eased =
        progress < 0.5
          ? 2 * progress * progress
          : 1 - Math.pow(-2 * progress + 2, 2) / 2;
      const point = this.interpolatePoints(tween.points, eased);
      this.displayPos.set(uid, point);
      this.facing.set(uid, tween.facing);
      if (progress >= 1) {
        this.displayPos.set(uid, { ...tween.to });
        this.tweens.delete(uid);
      }
    }
  }

  private facingFromPoints(
    points: Array<{ x: number; y: number }>,
  ): 'down' | 'up' | 'left' | 'right' {
    if (points.length < 2) return 'down';
    const a = points[points.length - 2];
    const b = points[points.length - 1];
    const dx = b.x - a.x;
    const dy = b.y - a.y;
    if (Math.abs(dx) >= Math.abs(dy)) return dx >= 0 ? 'right' : 'left';
    return dy >= 0 ? 'down' : 'up';
  }

  private interpolatePoints(
    points: Array<{ x: number; y: number }>,
    t: number,
  ): { x: number; y: number } {
    const segments = points.length - 1;
    if (segments <= 0) return { ...points[0] };
    const value = Math.max(0, Math.min(segments, t * segments));
    const index = Math.min(segments - 1, Math.floor(value));
    const local = value - index;
    const a = points[index];
    const b = points[index + 1];
    return { x: a.x + (b.x - a.x) * local, y: a.y + (b.y - a.y) * local };
  }

  // -------------------------------------------------------------------------
  // Draw
  // -------------------------------------------------------------------------

  private draw(): void {
    const ctx = this.ctx;
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.drawTerrain();
    this.drawTerrainBlending();
    this.drawGroundDecals();
    this.drawGroundProps();
    this.drawTerrainAmbience();
    this.drawAtmosphere();
    this.drawTerrainPatches();
    this.drawOverlays();
    this.drawUnits();
    this.drawCursor();
    this.drawPopups();
    this.drawVignette();
    this.drawWeather();
    this.drawHud();
    this.drawTurnBanner();
  }

  private tileSet(): Set<string> {
    return new Set(this.view.reachable ?? []);
  }

  private drawOverlays(): void {
    const ctx = this.ctx;
    const reachable = this.tileSet();
    const attack = this.view.attackCells ?? new Set<string>();
    const tactic = this.view.tacticCells ?? new Set<string>();

    const paint = (keys: Set<string>, fill: string, stroke: string) => {
      for (const key of keys) {
        const [x, y] = key.split(',').map(Number);
        ctx.fillStyle = fill;
        ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
        ctx.strokeStyle = stroke;
        ctx.lineWidth = 1.5;
        ctx.strokeRect(x * TILE + 1.5, y * TILE + 1.5, TILE - 3, TILE - 3);
      }
    };
    paint(reachable, 'rgba(80,130,230,0.24)', 'rgba(130,180,255,0.55)');
    paint(attack, 'rgba(220,70,60,0.22)', 'rgba(255,120,100,0.6)');
    paint(tactic, 'rgba(160,90,220,0.22)', 'rgba(200,140,255,0.6)');

    if (this.view.pathCells?.length) {
      ctx.fillStyle = 'rgba(255,220,120,0.85)';
      for (const cell of this.view.pathCells) {
        ctx.beginPath();
        ctx.arc(cell.x * TILE + TILE / 2, cell.y * TILE + TILE / 2, 4, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  private drawUnits(): void {
    const ctx = this.ctx;
    const units = [...this.battle.units]
      .filter((unit) => unit.hp > 0)
      .sort((a, b) => {
        const pa = this.displayPos.get(a.uid) ?? a.pos;
        const pb = this.displayPos.get(b.uid) ?? b.pos;
        return pa.y - pb.y || pa.x - pb.x;
      });

    for (const unit of units) {
      const pos = this.displayPos.get(unit.uid) ?? unit.pos;
      const px = pos.x * TILE;
      const py = pos.y * TILE;
      const shake = this.shakes.get(unit.uid);
      const shaking = shake && this.time - shake.born < 180;
      const offsetX = shaking ? Math.sin(this.time / 20) * 3 : 0;

      if (unit.acted && unit.faction === 'cao') {
        ctx.globalAlpha = 0.65;
      }

      this.drawUnitShadow(px, py);
      const sprite = this.ensureSprite(unit, this.idleFrame(unit));
      const drawX = px + offsetX;
      const drawY = py + TILE - SPRITE_H;
      if (sprite) {
        ctx.drawImage(sprite, drawX, drawY, SPRITE_W, SPRITE_H);
      } else {
        this.drawFallbackUnit(unit, drawX, drawY);
      }
      ctx.globalAlpha = 1;

      const ringColor =
        unit.faction === 'cao' ? '#7fc4ff' : unit.faction === 'ally' ? '#5fd39a' : '#e0b85a';
      ctx.strokeStyle = ringColor;
      ctx.lineWidth = unit.faction === 'cao' ? 2.5 : 2;
      ctx.setLineDash(unit.faction === 'ally' ? [5, 3] : []);
      ctx.beginPath();
      ctx.ellipse(px + TILE / 2, py + TILE - 7, 22, 8, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);

      this.drawFactionBadge(unit, px, py);
      this.drawBars(unit, px, py);
      this.drawStatuses(unit, px, py);

      if (this.view.selectedUid === unit.uid) {
        ctx.strokeStyle = '#ffd75a';
        ctx.lineWidth = 2.5;
        ctx.strokeRect(px + 2, py + 2, TILE - 4, TILE - 4);
        ctx.beginPath();
        ctx.moveTo(px + TILE / 2 - 8, py - 9);
        ctx.lineTo(px + TILE / 2 + 8, py - 9);
        ctx.lineTo(px + TILE / 2, py - 1);
        ctx.closePath();
        ctx.fillStyle = '#ffd75a';
        ctx.fill();
      }
    }
  }

  private drawUnitShadow(px: number, py: number): void {
    const ctx = this.ctx;
    ctx.fillStyle = 'rgba(0,0,0,0.22)';
    ctx.beginPath();
    ctx.ellipse(px + TILE / 2, py + TILE - 8, 26, 9, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = 'rgba(0,0,0,0.18)';
    ctx.beginPath();
    ctx.ellipse(px + TILE / 2, py + TILE - 7, 18, 6, 0, 0, Math.PI * 2);
    ctx.fill();
  }

  private drawFactionBadge(unit: Unit, px: number, py: number): void {
    const ctx = this.ctx;
    const config =
      unit.faction === 'cao'
        ? { bg: '#2d5f9e', text: '我', border: '#b6dcff' }
        : unit.faction === 'ally'
          ? { bg: '#2f6b45', text: '友', border: '#b0f2cb' }
          : { bg: '#7a4a22', text: '敌', border: '#f0c88a' };
    const bx = px + TILE - 21;
    const by = py - 31;
    ctx.fillStyle = 'rgba(0,0,0,0.6)';
    ctx.fillRect(bx - 1, by - 1, 20, 18);
    ctx.fillStyle = config.bg;
    ctx.fillRect(bx, by, 18, 16);
    ctx.strokeStyle = config.border;
    ctx.lineWidth = 1;
    ctx.strokeRect(bx + 0.5, by + 0.5, 17, 15);
    ctx.font = 'bold 11px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#ffffff';
    ctx.fillText(config.text, bx + 9, by + 9);
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
  }

  private drawFallbackUnit(unit: Unit, x: number, y: number): void {
    const ctx = this.ctx;
    const color = FACTION_COLORS[unit.faction] ?? '#999';
    ctx.fillStyle = '#1c1712';
    ctx.beginPath();
    ctx.ellipse(x + 32, y + 72, 15, 5, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = color;
    ctx.fillRect(x + 18, y + 36, 28, 26);
    ctx.fillStyle = 'rgba(255,255,255,0.18)';
    ctx.fillRect(x + 18, y + 36, 28, 5);
    ctx.fillStyle = '#e8d6b0';
    ctx.beginPath();
    ctx.arc(x + 32, y + 27, 11, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = color;
    ctx.fillRect(x + 20, y + 12, 24, 9);
    ctx.fillStyle = '#2b231c';
    ctx.fillRect(x + 12, y + 58, 6, 14);
    ctx.fillRect(x + 46, y + 58, 6, 14);
    if (familyOf(unit) === 'cavalry' || familyOf(unit) === 'horseArcher') {
      ctx.fillStyle = '#6b4f33';
      ctx.fillRect(x + 4, y + 50, 10, 22);
      ctx.fillRect(x + 50, y + 50, 10, 22);
      ctx.fillRect(x + 12, y + 48, 40, 10);
    }
  }

  private drawBars(unit: Unit, px: number, py: number): void {
    const ctx = this.ctx;
    const width = 46;
    const hpRatio = Math.max(0, unit.hp / unit.maxHp);
    const mpRatio = unit.maxMp > 0 ? Math.max(0, unit.mp / unit.maxMp) : 0;
    const barX = px + (TILE - width) / 2;
    const barY = py - 19;
    ctx.fillStyle = 'rgba(0,0,0,0.7)';
    ctx.fillRect(barX - 1, barY - 1, width + 2, 9);
    ctx.fillStyle =
      unit.faction === 'enemy' ? '#d05a4a' : unit.faction === 'ally' ? '#3fc0a0' : '#5fd06f';
    ctx.fillRect(barX, barY, Math.round(width * hpRatio), 5);
    if (unit.faction === 'cao' && unit.maxMp > 0) {
      ctx.fillStyle = '#4a7fd0';
      ctx.fillRect(barX, barY + 6, Math.round(width * mpRatio), 3);
    }
  }

  private drawStatuses(unit: Unit, px: number, py: number): void {
    const ctx = this.ctx;
    const colors: Record<string, string> = {
      poison: '#7bc043',
      confuse: '#d0a03a',
      paralyze: '#b07ad0',
      seal: '#6a9ad0',
    };
    let offset = 0;
    for (const status of unit.statuses) {
      ctx.fillStyle = 'rgba(0,0,0,0.6)';
      ctx.fillRect(px + 3 + offset, py + 3, 8, 8);
      ctx.fillStyle = colors[status] ?? '#999';
      ctx.fillRect(px + 4 + offset, py + 4, 6, 6);
      offset += 10;
    }
  }

  private drawCursor(): void {
    if (!this.hovered) return;
    const ctx = this.ctx;
    ctx.strokeStyle = 'rgba(255,240,180,0.8)';
    ctx.lineWidth = 1.5;
    ctx.strokeRect(
      this.hovered.x * TILE + 1,
      this.hovered.y * TILE + 1,
      TILE - 2,
      TILE - 2,
    );
  }

  private drawSlashes(): void {
    const ctx = this.ctx;
    for (const slash of this.slashes) {
      const progress = (this.time - slash.born) / 260;
      ctx.globalAlpha = Math.max(0, 1 - progress);
      ctx.strokeStyle = '#fff2c8';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(slash.x, slash.y - 8, 22, -0.9 + progress * 0.5, 0.9 + progress * 0.5);
      ctx.stroke();
      ctx.strokeStyle = '#ffcf6a';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(slash.x, slash.y - 8, 26, -0.7 + progress * 0.5, 0.7 + progress * 0.5);
      ctx.stroke();
    }
    ctx.globalAlpha = 1;
  }

  private drawPopups(): void {
    this.drawSlashes();
    const ctx = this.ctx;
    ctx.font = 'bold 16px monospace';
    ctx.textAlign = 'center';
    for (const popup of this.popups) {
      const progress = (this.time - popup.born) / 1000;
      ctx.globalAlpha = 1 - progress;
      ctx.fillStyle = popup.color;
      ctx.strokeStyle = 'rgba(0,0,0,0.8)';
      ctx.lineWidth = 4;
      const y = popup.y - progress * 22;
      ctx.strokeText(popup.text, popup.x, y);
      ctx.fillText(popup.text, popup.x, y);
    }
    ctx.globalAlpha = 1;
    ctx.textAlign = 'left';
  }

  private drawHud(): void {
    const ctx = this.ctx;
    if (!this.hovered) return;
    const hoveredUnit = this.battle.unitAt(this.hovered);
    const selected = this.view.selectedUid
      ? this.battle.units.find((unit) => unit.uid === this.view.selectedUid)
      : undefined;

    let text: string;
    if (this.view.mode === 'attack' && selected && hoveredUnit && hoveredUnit.faction !== 'cao') {
      const preview = previewAttack(selected, hoveredUnit, {
        rng: this.battle.rng,
        terrainAt: (cell) => this.battle.terrainAt(cell),
      });
      text =
        `${selected.name} → ${hoveredUnit.name}  ` +
        `命中 ${preview.hitChance}% · 伤害 ${preview.damageMin}-${preview.damageMax}` +
        (preview.critChance > 0 ? ` · 会心 ${preview.critChance}%` : '') +
        (preview.canCounter ? ` · 反击 ${preview.counterDamageMin}-${preview.counterDamageMax}` : '') +
        (preview.lethal ? ' · 可击破' : '');
    } else if (hoveredUnit) {
      const terrain = this.battle.terrainAt(this.hovered);
      text = `${hoveredUnit.name} Lv${hoveredUnit.level}  HP ${hoveredUnit.hp}/${hoveredUnit.maxHp} · ${terrain.name}`;
    } else {
      const terrain = this.battle.terrainAt(this.hovered);
      text = `${terrain.name}  攻×${terrain.atkMul.toFixed(2)} 防×${terrain.defMul.toFixed(2)}`;
    }
    ctx.font = '13px monospace';
    const width = ctx.measureText(text).width + 16;
    ctx.fillStyle = 'rgba(10,8,6,0.78)';
    ctx.fillRect(8, this.canvas.height - 30, width, 22);
    ctx.strokeStyle = 'rgba(150,120,70,0.8)';
    ctx.strokeRect(8.5, this.canvas.height - 29.5, width, 21);
    ctx.fillStyle = '#e8dcc0';
    ctx.fillText(text, 16, this.canvas.height - 14);
  }

  private drawTerrain(): void {
    const ctx = this.ctx;
    for (let y = 0; y < this.battle.grid.rows; y += 1) {
      for (let x = 0; x < this.battle.grid.cols; x += 1) {
        const terrain = this.battle.grid.cells[y][x];
        const px = x * TILE;
        const py = y * TILE;
        const image = this.ensureTileFor(terrain, x, y);
        if (image) {
          ctx.drawImage(image, px, py, TILE, TILE);
        } else {
          const fallback = TERRAIN_FALLBACK[terrain.id] ?? { fill: '#777', detail: '#555' };
          ctx.fillStyle = fallback.fill;
          ctx.fillRect(px, py, TILE, TILE);
          ctx.fillStyle = fallback.detail;
          const seed = hash2(x, y);
          for (let i = 0; i < 8; i += 1) {
            const dx = ((seed * (i + 3) * 97) % 1) * 48 + 6;
            const dy = ((seed * (i + 7) * 61) % 1) * 48 + 6;
            ctx.fillRect(px + dx, py + dy, 3, 3);
          }
          if (terrain.id === 'forest') {
            ctx.fillStyle = '#24401f';
            ctx.beginPath();
            ctx.moveTo(px + 16, py + 48);
            ctx.lineTo(px + 32, py + 12);
            ctx.lineTo(px + 48, py + 48);
            ctx.closePath();
            ctx.fill();
          }
          if (terrain.id === 'mountain') {
            ctx.fillStyle = '#8d877a';
            ctx.beginPath();
            ctx.moveTo(px + 8, py + 52);
            ctx.lineTo(px + 32, py + 12);
            ctx.lineTo(px + 56, py + 52);
            ctx.closePath();
            ctx.fill();
          }
        }
      }
    }
  }

  private drawTerrainBlending(): void {
    const ctx = this.ctx;
    const grid = this.battle.grid;
    const strip = 10;
    for (let y = 0; y < grid.rows; y += 1) {
      for (let x = 0; x < grid.cols; x += 1) {
        const terrain = grid.cells[y][x];
        const px = x * TILE;
        const py = y * TILE;
        const tint = TERRAIN_TINT[terrain.id] ?? '#000000';

        // Macro tonal variation breaks up same-terrain tiling.
        const macro = Math.sin(x * 0.31 + y * 0.17) + Math.cos(x * 0.13 - y * 0.29);
        if (Math.abs(macro) > 0.2) {
          ctx.fillStyle =
            macro > 0
              ? `rgba(255, 240, 200, ${Math.min(0.055, macro * 0.025)})`
              : `rgba(12, 20, 30, ${Math.min(0.06, -macro * 0.028)})`;
          ctx.fillRect(px, py, TILE, TILE);
        }

        const edges: Array<{
          dx: number;
          dy: number;
          rx: number;
          ry: number;
          rw: number;
          rh: number;
          horizontal: boolean;
          inverted: boolean;
        }> = [
          { dx: -1, dy: 0, rx: px, ry: py, rw: strip, rh: TILE, horizontal: false, inverted: false },
          { dx: 1, dy: 0, rx: px + TILE - strip, ry: py, rw: strip, rh: TILE, horizontal: false, inverted: true },
          { dx: 0, dy: -1, rx: px, ry: py, rw: TILE, rh: strip, horizontal: true, inverted: false },
          { dx: 0, dy: 1, rx: px, ry: py + TILE - strip, rw: TILE, rh: strip, horizontal: true, inverted: true },
        ];

        for (const edge of edges) {
          const neighbor = grid.cells[y + edge.dy]?.[x + edge.dx];
          if (!neighbor || neighbor.id === terrain.id) continue;
          const neighborTint = TERRAIN_TINT[neighbor.id];
          if (!neighborTint) continue;
          const gradient = edge.horizontal
            ? ctx.createLinearGradient(
                edge.rx,
                edge.inverted ? edge.ry + edge.rh : edge.ry,
                edge.rx,
                edge.inverted ? edge.ry : edge.ry + edge.rh,
              )
            : ctx.createLinearGradient(
                edge.inverted ? edge.rx + edge.rw : edge.rx,
                edge.ry,
                edge.inverted ? edge.rx : edge.rx + edge.rw,
                edge.ry,
              );
          const strength = edge.inverted ? 0.26 : 0.3;
          gradient.addColorStop(0, `${neighborTint}${Math.round(strength * 255).toString(16).padStart(2, '0')}`);
          gradient.addColorStop(1, `${neighborTint}00`);
          ctx.fillStyle = gradient;
          ctx.fillRect(edge.rx, edge.ry, edge.rw, edge.rh);
        }

        if (tint) {
          // no-op; keep tint referenced for potential per-terrain tinting
        }
      }
    }
  }

  private drawGroundDecals(): void {
    const ctx = this.ctx;
    const grid = this.battle.grid;
    for (let ty = 0; ty < grid.rows; ty += 1) {
      for (let tx = 0; tx < grid.cols; tx += 1) {
        const terrain = grid.cells[ty][tx];
        if (!GROUND_TERRAINS.has(terrain.id)) continue;
        const px = tx * TILE;
        const py = ty * TILE;
        const baseSeed = hash2(tx * 13 + 7, ty * 17 + 3);
        const count = 5 + Math.floor(baseSeed * 5);
        for (let index = 0; index < count; index += 1) {
          const sx = px + 6 + hash2(tx * 7 + index * 13, ty * 11 + index * 5) * (TILE - 12);
          const sy = py + 6 + hash2(tx * 3 + index * 29, ty * 23 + index * 7) * (TILE - 12);
          const kind = hash2(tx * 5 + index * 31, ty * 19 + index * 11);
          if (terrain.id === 'grass') {
            const blades = 5 + Math.floor(kind * 4);
            for (let blade = 0; blade < blades; blade += 1) {
              ctx.strokeStyle = blade % 3 === 0 ? 'rgba(86, 122, 56, 0.9)' : blade % 3 === 1 ? 'rgba(58, 102, 44, 0.95)' : 'rgba(128, 164, 84, 0.7)';
              ctx.lineWidth = 1;
              ctx.beginPath();
              ctx.moveTo(sx + blade * 2.1, sy + 8);
              ctx.lineTo(sx + blade * 2.1 + (blade % 2 === 0 ? 2 : -2), sy - 6 - (blade % 3));
              ctx.stroke();
            }
            if (kind > 0.9) {
              ctx.fillStyle = 'rgba(74, 96, 52, 0.75)';
              ctx.beginPath();
              ctx.ellipse(sx + 2, sy + 1, 5, 3, 0, 0, Math.PI * 2);
              ctx.fill();
            }
            if (kind > 0.82) {
              ctx.fillStyle = 'rgba(240, 232, 160, 0.95)';
              ctx.fillRect(sx + 2, sy - 1, 2, 2);
              ctx.fillStyle = 'rgba(250, 246, 210, 0.9)';
              ctx.fillRect(sx + 5, sy + 1, 1, 1);
            }
          } else if (terrain.id === 'plain') {
            if (kind > 0.72) {
              ctx.fillStyle = 'rgba(120, 106, 76, 0.85)';
              ctx.fillRect(sx, sy, 4, 3);
              ctx.fillStyle = 'rgba(80, 70, 50, 0.5)';
              ctx.fillRect(sx, sy + 3, 3, 1);
            } else if (kind > 0.45) {
              for (let blade = 0; blade < 4; blade += 1) {
                ctx.strokeStyle = 'rgba(104, 120, 66, 0.75)';
                ctx.beginPath();
                ctx.moveTo(sx + blade * 2, sy + 5);
                ctx.lineTo(sx + blade * 2 + 1, sy - 4);
                ctx.stroke();
              }
            } else {
              ctx.fillStyle = 'rgba(86, 72, 48, 0.28)';
              ctx.beginPath();
              ctx.ellipse(sx + 2, sy + 2, 7, 4, 0, 0, Math.PI * 2);
              ctx.fill();
            }
          } else {
            ctx.fillStyle = 'rgba(96, 84, 62, 0.7)';
            ctx.fillRect(sx, sy, 2, 2);
            if (kind > 0.7) {
              ctx.strokeStyle = 'rgba(72, 62, 46, 0.5)';
              ctx.beginPath();
              ctx.moveTo(sx + 3, sy);
              ctx.lineTo(sx + 7, sy + 2);
              ctx.stroke();
            }
          }
        }
      }
    }
  }

  private drawTerrainPatches(): void {
    const ctx = this.ctx;
    const { width, height } = this.canvas;
    const count = 14;
    for (let index = 0; index < count; index += 1) {
      const seed = hash2(index * 37 + 11, index * 53 + 7);
      const x = (seed * width + index * 137) % width;
      const y = ((seed * 733) % height + index * 71) % height;
      const radius = 70 + ((index * 53) % 130);
      const warm = hash2(index * 7, index * 13) > 0.5;
      const gradient = ctx.createRadialGradient(x, y, radius * 0.1, x, y, radius);
      gradient.addColorStop(0, warm ? 'rgba(196, 172, 96, 0.07)' : 'rgba(56, 84, 44, 0.07)');
      gradient.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = gradient;
      ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
    }
  }

  private drawGroundProps(): void {
    const ctx = this.ctx;
    const { width, height } = this.canvas;
    const grid = this.battle.grid;
    for (let index = 0; index < 46; index += 1) {
      const seed = hash2(index * 73 + 5, index * 41 + 19);
      const x = 20 + ((seed * width + index * 211) % (width - 40));
      const y = 20 + (((seed * 619) % height + index * 97) % (height - 40));
      const tx = Math.floor(x / TILE);
      const ty = Math.floor(y / TILE);
      const terrain = grid.cells[ty]?.[tx];
      if (!terrain || !GROUND_TERRAINS.has(terrain.id)) continue;

      const kind = hash2(index * 17 + 3, index * 29 + 11);
      if (kind > 0.72) {
        // small bush cluster with soft shadow
        ctx.fillStyle = 'rgba(0,0,0,0.18)';
        ctx.beginPath();
        ctx.ellipse(x, y + 5, 9, 3.5, 0, 0, Math.PI * 2);
        ctx.fill();
        const greens = ['#3f6b30', '#4f7d3a', '#5f8f46'];
        for (let leaf = 0; leaf < 5; leaf += 1) {
          const lx = x + Math.cos(leaf * 1.7) * 5;
          const ly = y + Math.sin(leaf * 1.3) * 3 - 3;
          ctx.fillStyle = greens[leaf % greens.length];
          ctx.beginPath();
          ctx.arc(lx, ly, 4.5, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.fillStyle = 'rgba(150, 190, 110, 0.35)';
        ctx.fillRect(x - 2, y - 7, 2, 2);
      } else if (kind > 0.46) {
        // grass tuft cluster
        for (let blade = 0; blade < 9; blade += 1) {
          ctx.strokeStyle = blade % 2 === 0 ? 'rgba(58, 98, 42, 0.85)' : 'rgba(104, 138, 66, 0.7)';
          ctx.lineWidth = 1.2;
          ctx.beginPath();
          ctx.moveTo(x + blade * 1.6, y + 5);
          ctx.lineTo(x + blade * 1.6 + (blade % 2 === 0 ? 2 : -2), y - 7 - (blade % 3) * 2);
          ctx.stroke();
        }
      } else if (kind > 0.24) {
        // rock
        ctx.fillStyle = 'rgba(0,0,0,0.16)';
        ctx.beginPath();
        ctx.ellipse(x, y + 4, 7, 2.5, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#8a8377';
        ctx.beginPath();
        ctx.ellipse(x, y, 6, 4, 0.2, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = 'rgba(210, 205, 190, 0.4)';
        ctx.fillRect(x - 3, y - 3, 2, 1);
      } else {
        // flower cluster
        for (let flower = 0; flower < 4; flower += 1) {
          const fx = x + (flower % 2 === 0 ? -3 : 3);
          const fy = y + (flower < 2 ? -3 : 3);
          ctx.fillStyle = flower % 2 === 0 ? 'rgba(240, 232, 160, 0.9)' : 'rgba(230, 190, 160, 0.85)';
          ctx.fillRect(fx, fy, 2, 2);
        }
      }
    }
  }

  private drawTerrainAmbience(): void {
    const ctx = this.ctx;
    // Soft contact shadows at the bottom of tall objects.
    for (let y = 0; y < this.battle.grid.rows; y++) {
      for (let x = 0; x < this.battle.grid.cols; x++) {
        const terrain = this.battle.grid.cells[y][x];
        if (!STRUCTURE_TERRAINS.has(terrain.id)) continue;
        const px = x * TILE;
        const py = y * TILE;
        const gradient = ctx.createLinearGradient(0, py + TILE - 16, 0, py + TILE);
        gradient.addColorStop(0, 'rgba(0,0,0,0)');
        gradient.addColorStop(1, 'rgba(0,0,0,0.22)');
        ctx.fillStyle = gradient;
        ctx.fillRect(px, py + TILE - 16, TILE, 16);
      }
    }

    // Waterline shading on land tiles that touch water.
    ctx.fillStyle = 'rgba(8,18,28,0.28)';
    for (let y = 0; y < this.battle.grid.rows; y++) {
      for (let x = 0; x < this.battle.grid.cols; x++) {
        const terrain = this.battle.grid.cells[y][x];
        if (terrain.water) continue;
        const px = x * TILE;
        const py = y * TILE;
        const neighbors: Array<[number, number, number, number, number, number]> = [
          [x - 1, y, px, py, 3, TILE],
          [x + 1, y, px + TILE - 3, py, 3, TILE],
          [x, y - 1, px, py, TILE, 3],
          [x, y + 1, px, py + TILE - 3, TILE, 3],
        ];
        for (const [nx, ny, rx, ry, rw, rh] of neighbors) {
          const neighbor = this.battle.grid.cells[ny]?.[nx];
          if (!neighbor?.water) continue;
          ctx.fillRect(rx, ry, rw, rh);
        }
      }
    }
  }

  private drawAtmosphere(): void {
    const ctx = this.ctx;
    const { width, height } = this.canvas;

    // Slow drifting cloud shadows break up tiling repetition and add depth.
    for (let index = 0; index < 5; index += 1) {
      const seed = (index * 7919 + 13) % 1000;
      const phase = this.time / 14000 + index * 1.7;
      const x = ((seed / 1000) * width + Math.sin(phase) * 180 + width) % width;
      const y = ((seed * 0.37) % height + Math.cos(phase * 0.8) * 90 + height) % height;
      const radius = 150 + (seed % 120);
      const gradient = ctx.createRadialGradient(x, y, radius * 0.15, x, y, radius);
      gradient.addColorStop(0, 'rgba(8, 12, 18, 0.085)');
      gradient.addColorStop(1, 'rgba(8, 12, 18, 0)');
      ctx.fillStyle = gradient;
      ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
    }

    // Warm key light from the north-west, cool fill from the south-east.
    const warm = ctx.createLinearGradient(0, 0, width, height);
    warm.addColorStop(0, 'rgba(255, 214, 150, 0.07)');
    warm.addColorStop(0.45, 'rgba(255, 230, 190, 0.02)');
    warm.addColorStop(1, 'rgba(22, 34, 56, 0.055)');
    ctx.fillStyle = warm;
    ctx.fillRect(0, 0, width, height);
  }

  private drawVignette(): void {
    const ctx = this.ctx;
    const { width, height } = this.canvas;
    const gradient = ctx.createRadialGradient(
      width / 2,
      height / 2,
      Math.min(width, height) * 0.36,
      width / 2,
      height / 2,
      Math.max(width, height) * 0.78,
    );
    gradient.addColorStop(0, 'rgba(0,0,0,0)');
    gradient.addColorStop(1, 'rgba(0,0,0,0.3)');
    ctx.fillStyle = gradient;
    ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = 'rgba(255,214,150,0.03)';
    ctx.fillRect(0, 0, width, height);
  }

  private drawWeather(): void {
    const ctx = this.ctx;
    const { width, height } = this.canvas;
    const weather = this.battle.weather;
    if (weather === 'sunny') return;

    if (weather === 'cloudy') {
      ctx.fillStyle = 'rgba(24, 34, 52, 0.12)';
      ctx.fillRect(0, 0, width, height);
      return;
    }

    if (weather === 'rain') {
      ctx.fillStyle = 'rgba(18, 28, 44, 0.12)';
      ctx.fillRect(0, 0, width, height);
      ctx.strokeStyle = 'rgba(190, 215, 240, 0.45)';
      ctx.lineWidth = 1;
      for (let i = 0; i < 110; i += 1) {
        const seed = (i * 2654435761) >>> 0;
        const speed = 0.55 + (seed % 100) / 180;
        const x = ((seed % width) + this.time * 0.22) % width;
        const y = ((seed % height) + this.time * speed * 0.8) % height;
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x - 5, y + 16);
        ctx.stroke();
      }
      return;
    }

    if (weather === 'snow') {
      ctx.fillStyle = 'rgba(210, 224, 240, 0.08)';
      ctx.fillRect(0, 0, width, height);
      ctx.fillStyle = 'rgba(240, 248, 255, 0.8)';
      for (let i = 0; i < 90; i += 1) {
        const seed = (i * 40503 + 17) >>> 0;
        const drift = Math.sin(this.time / 900 + i) * 14;
        const x = ((seed % width) + drift + width) % width;
        const y = ((seed % height) + this.time * (0.08 + (seed % 40) / 500)) % height;
        const size = 1.5 + (seed % 3);
        ctx.beginPath();
        ctx.arc(x, y, size, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  private drawTurnBanner(): void {
    const elapsed = this.time - this.turnBannerAt;
    if (elapsed > 1400) return;
    const ctx = this.ctx;
    const alpha = elapsed < 200 ? elapsed / 200 : elapsed > 1100 ? (1400 - elapsed) / 300 : 1;
    ctx.globalAlpha = Math.max(0, Math.min(1, alpha));
    const text =
      this.battle.phase === 'victory'
        ? '战斗胜利'
        : this.battle.phase === 'defeat'
          ? '战斗失败'
          : `第 ${this.battle.turn} 回合`;
    ctx.font = 'bold 34px serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(0,0,0,0.55)';
    ctx.fillRect(0, this.canvas.height / 2 - 42, this.canvas.width, 76);
    ctx.strokeStyle = 'rgba(212,169,76,0.9)';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(this.canvas.width * 0.2, this.canvas.height / 2 - 42);
    ctx.lineTo(this.canvas.width * 0.8, this.canvas.height / 2 - 42);
    ctx.stroke();
    ctx.fillStyle = '#ffe9b0';
    ctx.fillText(text, this.canvas.width / 2, this.canvas.height / 2 + 8);
    ctx.textAlign = 'left';
    ctx.globalAlpha = 1;
  }

  /** Utility used by the UI for tooltips: distance in tiles. */
  static distance(a: Cell, b: Cell): number {
    return chebyshev(a, b);
  }
}
