/**
 * Canvas 2D battle renderer. Pixel-art tiles / sprites are loaded from
 * public/assets; procedural fallbacks keep the game playable if an asset is
 * missing (e.g. before `npm run assets` has been run).
 */
import { cellKey, chebyshev } from '../core/grid';
import type { Battle } from '../core/battle';
import type { Cell, TerrainDef, Unit } from '../core/types';
import { classOf, familyOf, unitEffects } from '../core/unit';

export const TILE = 32;
const SPRITE_W = 32;
const SPRITE_H = 48;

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
      void this.ensureSprite(unit);
    }
    this.lastTurn = this.battle.turn;
    this.turnBannerAt = performance.now();
  }

  setBattle(battle: Battle): void {
    this.battle = battle;
    this.popups = [];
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

  private ensureSprite(unit: Unit): HTMLImageElement | null {
    const direction = this.facing.get(unit.uid) ?? 'down';
    return this.ensureImage(
      `unit:${unit.spriteKey}:${direction}`,
      this.assetUrl('units', unit.spriteKey, `${direction}.png`),
    );
  }

  private ensureTile(terrain: TerrainDef): HTMLImageElement | null {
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
    this.drawOverlays();
    this.drawUnits();
    this.drawCursor();
    this.drawPopups();
    this.drawHud();
    this.drawTurnBanner();
  }

  private drawTerrain(): void {
    const ctx = this.ctx;
    for (let y = 0; y < this.battle.grid.rows; y++) {
      for (let x = 0; x < this.battle.grid.cols; x++) {
        const terrain = this.battle.grid.cells[y][x];
        const px = x * TILE;
        const py = y * TILE;
        const image = this.ensureTile(terrain);
        if (image) {
          ctx.drawImage(image, px, py, TILE, TILE);
        } else {
          const fallback = TERRAIN_FALLBACK[terrain.id] ?? {
            fill: '#777',
            detail: '#555',
          };
          ctx.fillStyle = fallback.fill;
          ctx.fillRect(px, py, TILE, TILE);
          ctx.fillStyle = fallback.detail;
          const seed = hash2(x, y);
          for (let i = 0; i < 5; i++) {
            const dx = ((seed * (i + 3) * 97) % 1) * 24 + 3;
            const dy = ((seed * (i + 7) * 61) % 1) * 24 + 3;
            ctx.fillRect(px + dx, py + dy, 2, 2);
          }
          if (terrain.id === 'forest') {
            ctx.fillStyle = '#24401f';
            ctx.beginPath();
            ctx.moveTo(px + 8, py + 24);
            ctx.lineTo(px + 16, py + 6);
            ctx.lineTo(px + 24, py + 24);
            ctx.closePath();
            ctx.fill();
          }
          if (terrain.id === 'mountain') {
            ctx.fillStyle = '#8d877a';
            ctx.beginPath();
            ctx.moveTo(px + 4, py + 26);
            ctx.lineTo(px + 16, py + 6);
            ctx.lineTo(px + 28, py + 26);
            ctx.closePath();
            ctx.fill();
          }
          if (terrain.id === 'river' || terrain.id === 'shallow') {
            ctx.strokeStyle = 'rgba(255,255,255,0.25)';
            ctx.beginPath();
            ctx.moveTo(px + 3, py + 10 + (x % 3));
            ctx.lineTo(px + 29, py + 10 + (x % 3));
            ctx.stroke();
          }
        }
        // subtle grid
        ctx.strokeStyle = 'rgba(0,0,0,0.12)';
        ctx.strokeRect(px + 0.5, py + 0.5, TILE - 1, TILE - 1);
      }
    }
  }

  private tileSet(): Set<string> {
    const cells = new Set<string>();
    for (const key of this.view.reachable ?? []) cells.add(key);
    return cells;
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
        ctx.lineWidth = 1;
        ctx.strokeRect(x * TILE + 1.5, y * TILE + 1.5, TILE - 3, TILE - 3);
      }
    };
    paint(reachable, 'rgba(80,130,230,0.28)', 'rgba(130,180,255,0.6)');
    paint(attack, 'rgba(220,70,60,0.25)', 'rgba(255,120,100,0.65)');
    paint(tactic, 'rgba(160,90,220,0.25)', 'rgba(200,140,255,0.65)');

    if (this.view.pathCells?.length) {
      ctx.fillStyle = 'rgba(255,220,120,0.85)';
      for (const cell of this.view.pathCells) {
        ctx.beginPath();
        ctx.arc(cell.x * TILE + TILE / 2, cell.y * TILE + TILE / 2, 3, 0, Math.PI * 2);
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

      const sprite = this.ensureSprite(unit);
      const drawX = px + offsetX;
      const drawY = py + TILE - SPRITE_H;
      if (sprite) {
        ctx.drawImage(sprite, drawX, drawY, SPRITE_W, SPRITE_H);
      } else {
        this.drawFallbackUnit(unit, drawX, drawY);
      }
      ctx.globalAlpha = 1;

      // faction base ring: player solid blue, ally dashed green, enemy gold
      const ringColor =
        unit.faction === 'cao' ? '#7fc4ff' : unit.faction === 'ally' ? '#5fd39a' : '#e0b85a';
      ctx.strokeStyle = ringColor;
      ctx.lineWidth = unit.faction === 'cao' ? 2 : 1.5;
      ctx.setLineDash(unit.faction === 'ally' ? [3, 2] : []);
      ctx.beginPath();
      ctx.ellipse(px + TILE / 2, py + TILE - 3, 11, 4, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.setLineDash([]);

      this.drawFactionBadge(unit, px, py);
      this.drawBars(unit, px, py);
      this.drawStatuses(unit, px, py);

      if (this.view.selectedUid === unit.uid) {
        ctx.strokeStyle = '#ffd75a';
        ctx.lineWidth = 2;
        ctx.strokeRect(px + 1, py + 1, TILE - 2, TILE - 2);
        ctx.beginPath();
        ctx.moveTo(px + TILE / 2 - 5, py - 6);
        ctx.lineTo(px + TILE / 2 + 5, py - 6);
        ctx.lineTo(px + TILE / 2, py - 1);
        ctx.closePath();
        ctx.fillStyle = '#ffd75a';
        ctx.fill();
      }
    }
  }

  private drawFactionBadge(unit: Unit, px: number, py: number): void {
    const ctx = this.ctx;
    const config =
      unit.faction === 'cao'
        ? { bg: '#2d5f9e', text: '我', border: '#b6dcff' }
        : unit.faction === 'ally'
          ? { bg: '#2f6b45', text: '友', border: '#b0f2cb' }
          : { bg: '#7a4a22', text: '敌', border: '#f0c88a' };
    const bx = px + TILE - 13;
    const by = py - 19;
    ctx.fillStyle = 'rgba(0,0,0,0.55)';
    ctx.fillRect(bx - 1, by - 1, 14, 13);
    ctx.fillStyle = config.bg;
    ctx.fillRect(bx, by, 12, 11);
    ctx.strokeStyle = config.border;
    ctx.lineWidth = 1;
    ctx.strokeRect(bx + 0.5, by + 0.5, 11, 10);
    ctx.font = 'bold 8px sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#ffffff';
    ctx.fillText(config.text, bx + 6, by + 6);
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
  }

  private drawFallbackUnit(unit: Unit, x: number, y: number): void {
    const ctx = this.ctx;
    const color = FACTION_COLORS[unit.faction] ?? '#999';
    ctx.fillStyle = '#1c1712';
    ctx.beginPath();
    ctx.ellipse(x + 16, y + 44, 9, 3, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = color;
    ctx.fillRect(x + 8, y + 22, 16, 16);
    ctx.fillStyle = '#e8d6b0';
    ctx.beginPath();
    ctx.arc(x + 16, y + 16, 7, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = color;
    ctx.fillRect(x + 9, y + 6, 14, 6);
    ctx.fillStyle = '#2b231c';
    ctx.fillRect(x + 5, y + 34, 4, 10);
    ctx.fillRect(x + 23, y + 34, 4, 10);
    if (familyOf(unit) === 'cavalry' || familyOf(unit) === 'horseArcher') {
      ctx.fillStyle = '#6b4f33';
      ctx.fillRect(x + 2, y + 30, 6, 14);
      ctx.fillRect(x + 24, y + 30, 6, 14);
    }
  }

  private drawBars(unit: Unit, px: number, py: number): void {
    const ctx = this.ctx;
    const width = 24;
    const hpRatio = Math.max(0, unit.hp / unit.maxHp);
    const mpRatio = unit.maxMp > 0 ? Math.max(0, unit.mp / unit.maxMp) : 0;
    const barX = px + (TILE - width) / 2;
    ctx.fillStyle = 'rgba(0,0,0,0.65)';
    ctx.fillRect(barX - 1, py - 5, width + 2, 7);
    ctx.fillStyle =
      unit.faction === 'enemy' ? '#d05a4a' : unit.faction === 'ally' ? '#3fc0a0' : '#5fd06f';
    ctx.fillRect(barX, py - 4, Math.round(width * hpRatio), 3);
    if (unit.faction === 'cao' && unit.maxMp > 0) {
      ctx.fillStyle = '#4a7fd0';
      ctx.fillRect(barX, py - 1, Math.round(width * mpRatio), 2);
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
      ctx.fillStyle = colors[status] ?? '#999';
      ctx.fillRect(px + 2 + offset, py + 2, 4, 4);
      offset += 5;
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

  private drawPopups(): void {
    const ctx = this.ctx;
    ctx.font = 'bold 12px monospace';
    ctx.textAlign = 'center';
    for (const popup of this.popups) {
      const progress = (this.time - popup.born) / 1000;
      ctx.globalAlpha = 1 - progress;
      ctx.fillStyle = popup.color;
      ctx.strokeStyle = 'rgba(0,0,0,0.8)';
      ctx.lineWidth = 3;
      const y = popup.y - progress * 18;
      ctx.strokeText(popup.text, popup.x, y);
      ctx.fillText(popup.text, popup.x, y);
    }
    ctx.globalAlpha = 1;
    ctx.textAlign = 'left';
  }

  private drawHud(): void {
    const ctx = this.ctx;
    if (!this.hovered) return;
    const terrain = this.battle.terrainAt(this.hovered);
    const text = `${terrain.name}  攻×${terrain.atkMul.toFixed(2)} 防×${terrain.defMul.toFixed(2)}`;
    ctx.font = '11px monospace';
    const width = ctx.measureText(text).width + 12;
    ctx.fillStyle = 'rgba(10,8,6,0.78)';
    ctx.fillRect(6, this.canvas.height - 24, width, 18);
    ctx.strokeStyle = 'rgba(150,120,70,0.8)';
    ctx.strokeRect(6.5, this.canvas.height - 23.5, width, 17);
    ctx.fillStyle = '#e8dcc0';
    ctx.fillText(text, 12, this.canvas.height - 11);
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
    ctx.font = 'bold 26px serif';
    ctx.textAlign = 'center';
    ctx.fillStyle = 'rgba(0,0,0,0.55)';
    ctx.fillRect(0, this.canvas.height / 2 - 34, this.canvas.width, 58);
    ctx.strokeStyle = 'rgba(212,169,76,0.9)';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(this.canvas.width * 0.2, this.canvas.height / 2 - 34);
    ctx.lineTo(this.canvas.width * 0.8, this.canvas.height / 2 - 34);
    ctx.stroke();
    ctx.fillStyle = '#ffe9b0';
    ctx.fillText(text, this.canvas.width / 2, this.canvas.height / 2 + 6);
    ctx.textAlign = 'left';
    ctx.globalAlpha = 1;
  }

  /** Utility used by the UI for tooltips: distance in tiles. */
  static distance(a: Cell, b: Cell): number {
    return chebyshev(a, b);
  }
}
