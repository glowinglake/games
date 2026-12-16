/**
 * High-DPI Canvas 2D battle renderer for Legend of Cao Cao (三国志曹操传).
 * Supports whole-stage hand-painted overhead battlefield maps (HM-style) with
 * automatic seamless procedural fallback, animated water shimmer, treasure
 * sparkles, classic unit animation states (move / attack wind-up & arc /
 * strategy cast aura / parry / low-HP fatigue), projectiles, and elemental VFX.
 */
import { cellKey, chebyshev } from '../core/grid';
import { TACTICS_BY_ID } from '../data';
import type { Battle } from '../core/battle';
import type { Cell, CombatResult, TacticDef, Unit } from '../core/types';
import type { TacticOutcome } from '../core/tactics';
import { classOf, familyOf } from '../core/unit';
import { sfx } from './audio';

export const TILE = 64;
const UNIT_DRAW_W = 80;
const UNIT_DRAW_H = 92;

export type ActionMode = 'idle' | 'move' | 'attack' | 'tactic' | 'item';

export interface BattleViewState {
  selectedUid?: string;
  mode: ActionMode;
  reachable?: Set<string>;
  attackCells?: Set<string>;
  tacticCells?: Set<string>;
  tacticFootprintCells?: Set<string>;
  threatCells?: Set<string>;
  treasureCells?: Set<string>;
  showThreat?: boolean;
  showGrid?: boolean;
  pathCells?: Cell[];
  hoverCell?: Cell;
  speedMultiplier?: number;
}

interface Popup {
  text: string;
  color: string;
  x: number;
  y: number;
  born: number;
  big?: boolean;
}

interface SlashFx {
  x: number;
  y: number;
  born: number;
  crit: boolean;
  angle: number;
  parry?: boolean;
}

interface ProjectileFx {
  fromX: number;
  fromY: number;
  toX: number;
  toY: number;
  born: number;
  duration: number;
  kind: 'arrow' | 'boulder';
}

interface TacticBurstFx {
  cells: Cell[];
  born: number;
  duration: number;
  element: 'fire' | 'water' | 'wind' | 'earth' | 'heal' | 'debuff';
}

interface CastAuraFx {
  unitUid: string;
  born: number;
  duration: number;
  color: string;
}

interface LungeFx {
  dx: number;
  dy: number;
  born: number;
  duration: number;
}

interface DyingUnitFx {
  unit: Unit;
  x: number;
  y: number;
  facingLeft: boolean;
  born: number;
}

const GROUND_KEYS = ['plain', 'grass', 'wasteland', 'city', 'river', 'shallow'] as const;

const PROP_TERRAINS = new Set([
  'forest',
  'mountain',
  'wall',
  'house',
  'camp',
  'tower',
  'treasure',
]);

const MOUNTED_FAMILIES = new Set([
  'lord',
  'cavalry',
  'horseArcher',
  'horseStrategist',
  'xiliang',
]);

function hash2(x: number, y: number): number {
  let h = x * 374761393 + y * 668265263;
  h = (h ^ (h >> 13)) * 1274126177;
  return ((h ^ (h >> 16)) >>> 0) / 4294967296;
}

function miniatureKeyFor(unit: Unit): string {
  const family = familyOf(unit);
  const direct = `${unit.faction}-${family}`;
  const DIRECT_SET = new Set([
    'cao-lord',
    'cao-cavalry',
    'cao-horseArcher',
    'cao-infantry',
    'cao-martial',
    'cao-strategist',
    'enemy-lord',
    'enemy-xiliang',
    'enemy-cavalry',
    'enemy-bandit',
    'enemy-infantry',
    'enemy-strategist',
    'ally-cavalry',
    'ally-infantry',
  ]);
  if (DIRECT_SET.has(direct)) return direct;

  if (family === 'archer') return 'archer';
  if (family === 'siege' || family === 'supply') return 'siege';
  if (family === 'taoist' || family === 'fengshui' || family === 'wizard' || family === 'civilian') {
    return 'taoist';
  }
  if (family === 'dancer') return 'dancer';
  if (family === 'xiliang') return unit.faction === 'enemy' ? 'enemy-xiliang' : 'cao-cavalry';
  if (family === 'lord') return unit.faction === 'ally' ? 'ally-cavalry' : 'cao-lord';
  if (family === 'horseArcher') return 'cao-horseArcher';
  if (family === 'horseStrategist') return unit.faction === 'enemy' ? 'enemy-cavalry' : 'cao-lord';
  if (family === 'cavalry') return 'cao-cavalry';
  if (family === 'martial' || family === 'beast') return 'cao-martial';
  if (family === 'bandit') return 'enemy-bandit';
  if (family === 'strategist' || family === 'emperor') {
    return unit.faction === 'enemy' ? 'enemy-strategist' : 'cao-strategist';
  }
  return unit.faction === 'enemy'
    ? 'enemy-infantry'
    : unit.faction === 'ally'
      ? 'ally-infantry'
      : 'cao-infantry';
}

function tacticElementOf(tactic?: TacticDef): TacticBurstFx['element'] {
  if (!tactic) return 'fire';
  if (tactic.category === 'fire') return 'fire';
  if (tactic.category === 'water') return 'water';
  if (tactic.category === 'wind') return 'wind';
  if (tactic.category === 'earth') return 'earth';
  if (
    tactic.category === 'heal' ||
    tactic.category === 'buff' ||
    tactic.target === 'ally' ||
    tactic.target === 'self'
  ) {
    return 'heal';
  }
  return 'debuff';
}

const ELEMENT_AURA_COLOR: Record<TacticBurstFx['element'], string> = {
  fire: '#ff9642',
  water: '#68c8ff',
  wind: '#7ef0c2',
  earth: '#d8b478',
  heal: '#a8f594',
  debuff: '#c87cff',
};

export class BattleRenderer {
  private canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private dpr = 1;
  private worldW = 0;
  private worldH = 0;
  private battle: Battle;
  private view: BattleViewState = { mode: 'idle', showGrid: true, speedMultiplier: 1 };

  private images = new Map<string, HTMLImageElement>();
  private failed = new Set<string>();
  private terrainCache: HTMLCanvasElement | null = null;
  private terrainCacheDirty = true;

  private popups: Popup[] = [];
  private slashes: SlashFx[] = [];
  private projectiles: ProjectileFx[] = [];
  private tacticBursts: TacticBurstFx[] = [];
  private castAuras: CastAuraFx[] = [];
  private lunges = new Map<string, LungeFx>();
  private shakes = new Map<string, { born: number; intensity: number }>();
  private hitFlashes = new Map<string, number>();
  private dyingUnits: DyingUnitFx[] = [];
  private screenShakeUntil = 0;

  private lastHp = new Map<string, number>();
  private lastMp = new Map<string, number>();
  private lastPos = new Map<string, Cell>();
  private facingLeft = new Map<string, boolean>();
  private displayPos = new Map<string, { x: number; y: number }>();
  private tweens = new Map<
    string,
    {
      points: Array<{ x: number; y: number }>;
      start: number;
      duration: number;
      to: { x: number; y: number };
      facingLeft: boolean;
    }
  >();

  private processedEvents = 0;
  private batchDelay = 0;
  private hovered: Cell | null = null;
  private lastTurn = 0;
  private lastPhase = '';
  private turnBannerAt = 0;
  private turnBannerText = '';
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

    this.dpr = Math.min(typeof window !== 'undefined' ? window.devicePixelRatio || 1 : 1, 2);
    this.worldW = battle.grid.cols * TILE;
    this.worldH = battle.grid.rows * TILE;
    canvas.width = Math.round(this.worldW * this.dpr);
    canvas.height = Math.round(this.worldH * this.dpr);

    this.preloadAssets();
    this.bindEvents();
    this.bootstrap();
    this.raf = requestAnimationFrame(this.tick);
  }

  private stageMapKey(): string {
    return `stageMap:${this.battle.stage.id}`;
  }

  private loadedStageMap(): HTMLImageElement | null {
    const img = this.images.get(this.stageMapKey());
    return img && img.complete && img.naturalWidth > 0 ? img : null;
  }

  private preloadAssets(): void {
    // Primary whole-stage hand-painted HM battlefield map
    this.ensureImage(
      this.stageMapKey(),
      this.assetUrl('maps', `${this.battle.stage.id}.jpg`),
    );

    // Seamless fallback ground textures & 2.5D props for any custom stages
    for (const g of GROUND_KEYS) {
      this.ensureImage(`ground:${g}`, this.assetUrl('tiles', `ground-${g}.jpg`), () => {
        this.terrainCacheDirty = true;
      });
    }
    const props = [
      'forest', 'forest-v1', 'mountain', 'mountain-v1',
      'wall', 'house', 'camp', 'tower', 'treasure', 'bridge',
    ];
    for (const p of props) {
      this.ensureImage(`prop:${p}`, this.assetUrl('tiles', `prop-${p}.png`));
    }
  }

  private bootstrap(): void {
    for (const unit of this.battle.units) {
      this.lastHp.set(unit.uid, unit.hp);
      this.lastMp.set(unit.uid, unit.mp);
      this.lastPos.set(unit.uid, { ...unit.pos });
      this.facingLeft.set(unit.uid, unit.faction === 'enemy');
      this.displayPos.set(unit.uid, { x: unit.pos.x, y: unit.pos.y });
      this.ensureMiniature(unit);
    }
    this.processedEvents = this.battle.events.length;
    this.lastTurn = this.battle.turn;
    this.lastPhase = this.battle.phase;
    this.turnBannerText = `第 ${this.battle.turn} 回合 · 我军行动`;
    this.turnBannerAt = this.time;
    this.terrainCacheDirty = true;
  }

  setView(view: BattleViewState): void {
    this.view = {
      showGrid: true,
      speedMultiplier: 1,
      ...view,
    };
  }

  snapUnitPosition(unit: Unit): void {
    this.tweens.delete(unit.uid);
    this.displayPos.set(unit.uid, { x: unit.pos.x, y: unit.pos.y });
    this.lastPos.set(unit.uid, { ...unit.pos });
  }

  hasActiveMotions(): boolean {
    return this.tweens.size > 0 || this.projectiles.length > 0;
  }

  destroy(): void {
    this.disposed = true;
    cancelAnimationFrame(this.raf);
    this.unbindEvents();
  }

  screenToCell(clientX: number, clientY: number): Cell {
    const rect = this.canvas.getBoundingClientRect();
    const scaleX = this.worldW / rect.width;
    const scaleY = this.worldH / rect.height;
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
        cell.x < 0 ||
        cell.y < 0 ||
        cell.x >= this.battle.grid.cols ||
        cell.y >= this.battle.grid.rows
      ) {
        if (this.hovered !== null) {
          this.hovered = null;
          this.onHover?.(null);
        }
        return;
      }
      if (!this.hovered || this.hovered.x !== cell.x || this.hovered.y !== cell.y) {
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

  private ensureImage(
    key: string,
    url: string,
    onLoaded?: () => void,
  ): HTMLImageElement | null {
    if (this.failed.has(key)) return null;
    const existing = this.images.get(key);
    if (existing) return existing.complete && existing.naturalWidth > 0 ? existing : null;
    const image = new Image();
    image.onload = () => {
      this.images.set(key, image);
      onLoaded?.();
    };
    image.onerror = () => this.failed.add(key);
    image.src = url;
    this.images.set(key, image);
    return null;
  }

  private ensureMiniature(unit: Unit): HTMLImageElement | null {
    const key = miniatureKeyFor(unit);
    return this.ensureImage(`unit:${key}`, this.assetUrl('units', `${key}.png`));
  }

  // -------------------------------------------------------------------------
  // Main loop & Event-driven VFX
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

  private consumeBattleEvents(): void {
    const events = this.battle.events;
    while (this.processedEvents < events.length) {
      const ev = events[this.processedEvents++];
      if (ev.type === 'attack' && ev.unitUid && ev.targetUid) {
        const attacker = this.battle.units.find((u) => u.uid === ev.unitUid);
        const defender = this.battle.units.find((u) => u.uid === ev.targetUid);
        const res = ev.data as CombatResult | undefined;
        if (attacker && defender) {
          this.triggerAttackVfx(attacker, defender, res);
        }
      } else if (ev.type === 'tactic' && ev.unitUid) {
        const caster = this.battle.units.find((u) => u.uid === ev.unitUid);
        const outcome = ev.data as TacticOutcome | undefined;
        if (caster && outcome) {
          this.triggerTacticVfx(caster, outcome);
        }
      } else if (ev.type === 'died' && ev.unitUid) {
        const dead = this.battle.units.find((u) => u.uid === ev.unitUid);
        if (dead) {
          const pos = this.displayPos.get(dead.uid) ?? dead.pos;
          this.dyingUnits.push({
            unit: dead,
            x: pos.x,
            y: pos.y,
            facingLeft: this.facingLeft.get(dead.uid) ?? false,
            born: this.time,
          });
          this.spawnPopupAt(pos.x * TILE + TILE / 2, pos.y * TILE - 10, '撤退', '#f4c57a', true);
        }
      } else if (ev.type === 'log' && ev.message?.startsWith('【寻宝】')) {
        const unit = ev.unitUid ? this.battle.units.find((u) => u.uid === ev.unitUid) : undefined;
        if (unit) {
          const pos = this.displayPos.get(unit.uid) ?? unit.pos;
          this.spawnPopupAt(
            pos.x * TILE + TILE / 2,
            pos.y * TILE - 16,
            ev.message.replace('【寻宝】', ''),
            '#ffe585',
            true,
          );
          sfx.tactic('heal');
        }
      } else if (ev.type === 'victory') {
        sfx.victory();
        this.turnBannerText = '战斗胜利';
        this.turnBannerAt = this.time;
      } else if (ev.type === 'defeat') {
        sfx.defeat();
        this.turnBannerText = '战斗失败';
        this.turnBannerAt = this.time;
      }
    }
  }

  private triggerAttackVfx(attacker: Unit, defender: Unit, res?: CombatResult): void {
    const aPos = this.displayPos.get(attacker.uid) ?? attacker.pos;
    const dPos = this.displayPos.get(defender.uid) ?? defender.pos;
    const dx = dPos.x - aPos.x;
    const dy = dPos.y - aPos.y;
    if (Math.abs(dx) > 0.05) {
      this.facingLeft.set(attacker.uid, dx < 0);
      this.facingLeft.set(defender.uid, dx > 0);
    }

    const cls = classOf(attacker);
    const isRanged = cls.weapon === 'bow' || cls.weapon === 'cannon' || chebyshev(attacker.pos, defender.pos) > 1;
    const dist = Math.hypot(dx, dy) || 1;

    // Two-phase wind-up & forward lunge
    this.lunges.set(attacker.uid, {
      dx: (dx / dist) * (isRanged ? 10 : 26),
      dy: (dy / dist) * (isRanged ? 10 : 26),
      born: this.time,
      duration: 280,
    });

    if (isRanged) {
      this.projectiles.push({
        fromX: aPos.x * TILE + TILE / 2,
        fromY: aPos.y * TILE + TILE / 2 - 12,
        toX: dPos.x * TILE + TILE / 2,
        toY: dPos.y * TILE + TILE / 2 - 10,
        born: this.time,
        duration: 210,
        kind: cls.weapon === 'cannon' ? 'boulder' : 'arrow',
      });
    }

    if (res && !res.hit) {
      // Classic SRPG parry/dodge flash + defender step-back
      sfx.miss();
      this.slashes.push({
        x: dPos.x * TILE + TILE / 2,
        y: dPos.y * TILE + TILE / 2 - 8,
        born: this.time + (isRanged ? 140 : 60),
        crit: false,
        angle: Math.atan2(dy, dx),
        parry: true,
      });
      this.lunges.set(defender.uid, {
        dx: (dx / dist) * 10,
        dy: (dy / dist) * 10,
        born: this.time + 50,
        duration: 180,
      });
      this.spawnPopupAt(dPos.x * TILE + TILE / 2, dPos.y * TILE - 8, '格挡', '#d8e6f5', true);
      return;
    }

    sfx.attack(!!res?.crit, isRanged);
    this.slashes.push({
      x: dPos.x * TILE + TILE / 2,
      y: dPos.y * TILE + TILE / 2 - 6,
      born: this.time + (isRanged ? 140 : 60),
      crit: !!res?.crit,
      angle: Math.atan2(dy, dx),
    });
    this.shakes.set(defender.uid, {
      born: this.time + (isRanged ? 140 : 60),
      intensity: res?.crit ? 7.5 : 4.2,
    });
    this.hitFlashes.set(defender.uid, this.time + (isRanged ? 140 : 60));

    if (res?.crit) {
      this.screenShakeUntil = this.time + 280;
      this.spawnPopupAt(
        dPos.x * TILE + TILE / 2,
        dPos.y * TILE - 22,
        `会心 -${res.damage}`,
        '#ffe27a',
        true,
      );
    } else if (res?.combo) {
      this.spawnPopupAt(
        dPos.x * TILE + TILE / 2,
        dPos.y * TILE - 20,
        `连击 -${res.damage}`,
        '#ff9b6a',
        true,
      );
    }

    if (res?.counter && res.counterDamage > 0) {
      this.lunges.set(defender.uid, {
        dx: (-dx / dist) * 18,
        dy: (-dy / dist) * 18,
        born: this.time + 230,
        duration: 220,
      });
      this.slashes.push({
        x: aPos.x * TILE + TILE / 2,
        y: aPos.y * TILE + TILE / 2 - 6,
        born: this.time + 275,
        crit: false,
        angle: Math.atan2(-dy, -dx),
      });
      this.shakes.set(attacker.uid, { born: this.time + 275, intensity: 4 });
      this.hitFlashes.set(attacker.uid, this.time + 275);
    }
  }

  private triggerTacticVfx(caster: Unit, outcome: TacticOutcome): void {
    const tactic = TACTICS_BY_ID[outcome.tacticId];
    const element = tacticElementOf(tactic);
    const audioKind = element === 'earth' ? 'wind' : element;
    sfx.tactic(audioKind);

    // Strategy channeling aura (`spc` animation state!) around caster
    this.castAuras.push({
      unitUid: caster.uid,
      born: this.time,
      duration: 500,
      color: ELEMENT_AURA_COLOR[element],
    });

    const cells = this.battle.tacticFootprint(
      caster,
      tactic ?? ({ area: 'single', target: 'enemy' } as TacticDef),
      outcome.target,
    );
    this.tacticBursts.push({
      cells: cells.length ? cells : [outcome.target],
      born: this.time + 80,
      duration: 640,
      element,
    });

    if (outcome.target.x !== caster.pos.x) {
      this.facingLeft.set(caster.uid, outcome.target.x < caster.pos.x);
    }
    for (const r of outcome.results) {
      const target = this.battle.units.find((u) => u.uid === r.unitUid);
      if (!target) continue;
      if (!r.hit) {
        this.spawnPopup(target, '抵抗', '#c8c4d8');
      } else if (r.damage && r.damage > 0) {
        this.shakes.set(target.uid, { born: this.time + 130, intensity: 5 });
        this.hitFlashes.set(target.uid, this.time + 130);
      }
    }
  }

  private updateFx(): void {
    this.consumeBattleEvents();
    this.updateMotion(this.time);

    for (const unit of this.battle.units) {
      const previousHp = this.lastHp.get(unit.uid);
      if (previousHp !== undefined && unit.hp !== previousHp && previousHp > 0) {
        const diff = previousHp - unit.hp;
        const hasRecentBig = this.popups.some(
          (p) =>
            p.big &&
            this.time - p.born < 80 &&
            Math.abs(p.x - ((this.displayPos.get(unit.uid)?.x ?? unit.pos.x) * TILE + TILE / 2)) < 20,
        );
        if (!hasRecentBig) {
          this.spawnPopup(
            unit,
            diff > 0 ? `-${diff}` : `+${-diff}`,
            diff > 0 ? '#ff6f5e' : '#7ae884',
          );
        }
      }
      this.lastHp.set(unit.uid, unit.hp);

      const previousMp = this.lastMp.get(unit.uid);
      if (previousMp !== undefined && unit.mp !== previousMp && unit.mp < previousMp) {
        this.spawnPopup(unit, `-${previousMp - unit.mp} MP`, '#85c1ff');
      }
      this.lastMp.set(unit.uid, unit.mp);

      const previousPos = this.lastPos.get(unit.uid);
      if (previousPos && (previousPos.x !== unit.pos.x || previousPos.y !== unit.pos.y)) {
        const dx = unit.pos.x - previousPos.x;
        if (dx !== 0) this.facingLeft.set(unit.uid, dx < 0);
      }
      this.lastPos.set(unit.uid, { ...unit.pos });
    }

    if (this.battle.turn !== this.lastTurn || this.battle.phase !== this.lastPhase) {
      if (this.battle.turn !== this.lastTurn) {
        this.lastTurn = this.battle.turn;
        this.turnBannerText = `第 ${this.battle.turn} 回合 · 我军行动`;
        this.turnBannerAt = this.time;
        sfx.turnStart();
      } else if (this.battle.phase === 'ally') {
        this.turnBannerText = '友军行动';
        this.turnBannerAt = this.time;
      } else if (this.battle.phase === 'enemy') {
        this.turnBannerText = '敌军行动';
        this.turnBannerAt = this.time;
      }
      this.lastPhase = this.battle.phase;
    }

    this.popups = this.popups.filter((popup) => this.time - popup.born < 1200);
    this.slashes = this.slashes.filter((slash) => this.time - slash.born < 360);
    this.projectiles = this.projectiles.filter((proj) => this.time - proj.born < proj.duration);
    this.tacticBursts = this.tacticBursts.filter((b) => this.time - b.born < b.duration);
    this.castAuras = this.castAuras.filter((a) => this.time - a.born < a.duration);
    this.dyingUnits = this.dyingUnits.filter((d) => this.time - d.born < 650);
    for (const [uid, lunge] of [...this.lunges]) {
      if (this.time - lunge.born > lunge.duration) this.lunges.delete(uid);
    }
    for (const [uid, born] of [...this.hitFlashes]) {
      if (this.time - born > 150) this.hitFlashes.delete(uid);
    }
  }

  private spawnPopup(unit: Unit, text: string, color: string, big = false): void {
    const pos = this.displayPos.get(unit.uid) ?? unit.pos;
    this.spawnPopupAt(pos.x * TILE + TILE / 2, pos.y * TILE - 10, text, color, big);
  }

  private spawnPopupAt(x: number, y: number, text: string, color: string, big = false): void {
    this.popups.push({ text, color, x, y, born: this.time, big });
  }

  // -------------------------------------------------------------------------
  // Movement animation
  // -------------------------------------------------------------------------

  private updateMotion(now: number): void {
    const speed = Math.max(0.5, this.view.speedMultiplier ?? 1);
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

      const delay = Math.min(this.batchDelay, 260 / speed);
      this.batchDelay += 55 / speed;
      const baseDur = Math.max(170, Math.min(620, path.length * 105));
      sfx.move(MOUNTED_FAMILIES.has(familyOf(unit)));

      this.tweens.set(unit.uid, {
        points,
        start: now + delay,
        duration: Math.max(85, baseDur / speed),
        to: { x: unit.pos.x, y: unit.pos.y },
        facingLeft: dx !== 0 ? dx < 0 : (this.facingLeft.get(unit.uid) ?? false),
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
      const prev = this.displayPos.get(uid);
      if (prev && Math.abs(point.x - prev.x) > 0.01) {
        this.facingLeft.set(uid, point.x < prev.x);
      }
      this.displayPos.set(uid, point);
      if (progress >= 1) {
        this.displayPos.set(uid, { ...tween.to });
        this.facingLeft.set(uid, tween.facingLeft);
        this.tweens.delete(uid);
      }
    }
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
  // Fallback Organic Terrain Baking (used only when no HM painted map exists)
  // -------------------------------------------------------------------------

  private rebuildTerrainCache(): void {
    const off = document.createElement('canvas');
    off.width = this.worldW;
    off.height = this.worldH;
    const octx = off.getContext('2d');
    if (!octx) return;

    octx.imageSmoothingEnabled = true;
    octx.imageSmoothingQuality = 'high';

    const grid = this.battle.grid;
    const fillPattern = (target: CanvasRenderingContext2D, imgKey: string, fallback: string) => {
      const img = this.images.get(imgKey);
      if (img && img.complete && img.naturalWidth > 0) {
        const pat = target.createPattern(img, 'repeat');
        if (pat) {
          target.fillStyle = pat;
          target.fillRect(0, 0, this.worldW, this.worldH);
          return;
        }
      }
      target.fillStyle = fallback;
      target.fillRect(0, 0, this.worldW, this.worldH);
    };

    fillPattern(octx, 'ground:plain', '#8f7d57');

    const paintBiomeLayer = (
      predicate: (id: string) => boolean,
      imgKey: string,
      fallback: string,
      featherPx: number,
      organicRadius: number,
    ) => {
      let any = false;
      for (let y = 0; y < grid.rows && !any; y++) {
        for (let x = 0; x < grid.cols; x++) {
          if (predicate(grid.cells[y][x].id)) {
            any = true;
            break;
          }
        }
      }
      if (!any) return;
      const maskCanvas = document.createElement('canvas');
      maskCanvas.width = this.worldW;
      maskCanvas.height = this.worldH;
      const mctx = maskCanvas.getContext('2d');
      if (!mctx) return;
      if (featherPx > 0) mctx.filter = `blur(${featherPx}px)`;
      mctx.fillStyle = '#ffffff';
      for (let y = 0; y < grid.rows; y++) {
        for (let x = 0; x < grid.cols; x++) {
          if (!predicate(grid.cells[y][x].id)) continue;
          mctx.beginPath();
          mctx.roundRect(x * TILE - 4, y * TILE - 4, TILE + 8, TILE + 8, organicRadius);
          mctx.fill();
        }
      }
      mctx.filter = 'none';
      mctx.globalCompositeOperation = 'source-in';
      fillPattern(mctx, imgKey, fallback);
      octx.drawImage(maskCanvas, 0, 0);
    };

    paintBiomeLayer((id) => id === 'grass' || id === 'forest', 'ground:grass', '#587742', 8, 20);
    paintBiomeLayer((id) => id === 'wasteland' || id === 'mountain', 'ground:wasteland', '#8d7657', 7, 18);
    paintBiomeLayer((id) => id === 'city' || id === 'wall' || id === 'tower' || id === 'house' || id === 'treasure', 'ground:city', '#857f74', 2, 5);
    paintBiomeLayer((id) => id === 'shallow' || id === 'bridge' || id === 'river', 'ground:shallow', '#689b9d', 5, 16);
    paintBiomeLayer((id) => id === 'river' || id === 'bridge', 'ground:river', '#284e73', 7, 18);

    this.terrainCache = off;
    this.terrainCacheDirty = false;
  }

  // -------------------------------------------------------------------------
  // Draw Pipeline
  // -------------------------------------------------------------------------

  private draw(): void {
    const ctx = this.ctx;
    ctx.save();
    ctx.scale(this.dpr, this.dpr);
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';
    ctx.clearRect(0, 0, this.worldW, this.worldH);

    if (this.time < this.screenShakeUntil) {
      const amt = ((this.screenShakeUntil - this.time) / 280) * 4.8;
      ctx.translate(
        Math.sin(this.time * 0.09) * amt,
        Math.cos(this.time * 0.11) * amt,
      );
    }

    const stageMap = this.loadedStageMap();
    if (stageMap) {
      // Whole-stage hand-painted overhead battlefield landscape (HM-style!)
      ctx.drawImage(stageMap, 0, 0, this.worldW, this.worldH);
      this.drawWaterShimmer();
      if (this.view.showGrid !== false) {
        this.drawTacticalGrid();
      }
    } else {
      // Automatic fallback procedural terrain + 2.5D props
      if (this.terrainCacheDirty || !this.terrainCache) {
        this.rebuildTerrainCache();
      }
      if (this.terrainCache) {
        ctx.drawImage(this.terrainCache, 0, 0);
      }
      this.drawWaterShimmer();
      if (this.view.showGrid !== false) {
        this.drawTacticalGrid();
      }
      this.drawBridges();
      this.drawTerrainProps();
    }

    this.drawTreasureSparkles();
    this.drawOverlays();
    this.drawCastAuras();
    this.drawUnits();
    this.drawDyingUnits();
    this.drawCursor();
    this.drawProjectiles();
    this.drawTacticBursts();
    this.drawPopups();
    this.drawAtmosphere();
    this.drawWeather();
    this.drawVignette();
    this.drawTurnBanner();

    ctx.restore();
  }

  private drawWaterShimmer(): void {
    const ctx = this.ctx;
    const grid = this.battle.grid;
    for (let y = 0; y < grid.rows; y++) {
      for (let x = 0; x < grid.cols; x++) {
        const id = grid.cells[y][x].id;
        if (id !== 'river' && id !== 'shallow') continue;
        const px = x * TILE;
        const py = y * TILE;
        const phase = this.time / 950 + x * 0.7 + y * 1.1;
        const glint = 0.07 + 0.08 * Math.sin(phase);
        ctx.strokeStyle =
          id === 'river'
            ? `rgba(218, 238, 255, ${glint.toFixed(3)})`
            : `rgba(255, 248, 220, ${glint.toFixed(3)})`;
        ctx.lineWidth = 1.3;
        const offset = Math.sin(phase * 0.8) * 5;
        ctx.beginPath();
        ctx.moveTo(px + 14 + offset, py + 24);
        ctx.quadraticCurveTo(px + 32 + offset, py + 19, px + 48 + offset, py + 24);
        ctx.stroke();
      }
    }
  }

  private drawTacticalGrid(): void {
    const ctx = this.ctx;
    ctx.strokeStyle = 'rgba(255, 244, 214, 0.08)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    for (let x = 1; x < this.battle.grid.cols; x++) {
      const px = x * TILE + 0.5;
      ctx.moveTo(px, 0);
      ctx.lineTo(px, this.worldH);
    }
    for (let y = 1; y < this.battle.grid.rows; y++) {
      const py = y * TILE + 0.5;
      ctx.moveTo(0, py);
      ctx.lineTo(this.worldW, py);
    }
    ctx.stroke();
  }

  private drawTreasureSparkles(): void {
    const cells = this.view.treasureCells;
    if (!cells?.size) return;
    const ctx = this.ctx;
    for (const key of cells) {
      const [x, y] = key.split(',').map(Number);
      const cx = x * TILE + TILE / 2;
      const cy = y * TILE + TILE / 2;
      const phase = this.time / 480 + x * 1.3 + y * 0.9;
      const pulse = 0.45 + 0.55 * Math.sin(phase);

      ctx.save();
      ctx.globalAlpha = 0.35 + pulse * 0.45;
      const g = ctx.createRadialGradient(cx, cy, 2, cx, cy, 18);
      g.addColorStop(0, 'rgba(255, 238, 150, 0.95)');
      g.addColorStop(1, 'rgba(255, 200, 70, 0)');
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(cx, cy, 18, 0, Math.PI * 2);
      ctx.fill();

      // 4-point golden star glint
      const r = 6 + pulse * 4;
      ctx.fillStyle = '#fff5c2';
      ctx.beginPath();
      ctx.moveTo(cx, cy - r);
      ctx.lineTo(cx + 2, cy - 2);
      ctx.lineTo(cx + r, cy);
      ctx.lineTo(cx + 2, cy + 2);
      ctx.lineTo(cx, cy + r);
      ctx.lineTo(cx - 2, cy + 2);
      ctx.lineTo(cx - r, cy);
      ctx.lineTo(cx - 2, cy - 2);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }
  }

  private drawBridges(): void {
    const ctx = this.ctx;
    const grid = this.battle.grid;
    const bridgeImg = this.images.get('prop:bridge');
    for (let y = 0; y < grid.rows; y++) {
      for (let x = 0; x < grid.cols; x++) {
        if (grid.cells[y][x].id !== 'bridge') continue;
        const px = x * TILE;
        const py = y * TILE;
        const waterNS = Boolean(grid.cells[y - 1]?.[x]?.water) || Boolean(grid.cells[y + 1]?.[x]?.water);
        const waterEW = Boolean(grid.cells[y]?.[x - 1]?.water) || Boolean(grid.cells[y]?.[x + 1]?.water);
        ctx.save();
        ctx.translate(px + TILE / 2, py + TILE / 2);
        if (waterEW && !waterNS) ctx.rotate(Math.PI / 2);
        if (bridgeImg && bridgeImg.complete && bridgeImg.naturalWidth > 0) {
          ctx.drawImage(bridgeImg, -TILE * 0.68, -TILE * 0.62, TILE * 1.36, TILE * 1.24);
        }
        ctx.restore();
      }
    }
  }

  private drawTerrainProps(): void {
    const ctx = this.ctx;
    const grid = this.battle.grid;
    for (let y = 0; y < grid.rows; y++) {
      for (let x = 0; x < grid.cols; x++) {
        const terrain = grid.cells[y][x];
        if (!PROP_TERRAINS.has(terrain.id)) continue;
        const px = x * TILE;
        const py = y * TILE;
        const seed = hash2(x * 19 + 3, y * 29 + 7);
        const propKey =
          (terrain.id === 'forest' || terrain.id === 'mountain') && seed > 0.58
            ? `prop:${terrain.id}-v1`
            : `prop:${terrain.id}`;
        const img = this.images.get(propKey) ?? this.images.get(`prop:${terrain.id}`);
        if (!img || !img.complete || img.naturalWidth === 0) continue;
        const size = terrain.id === 'tower' || terrain.id === 'mountain' ? 84 : 78;
        ctx.drawImage(img, px + (TILE - size) / 2, py + TILE - size + 4, size, size);
      }
    }
  }

  private drawOverlays(): void {
    const ctx = this.ctx;
    const pulse = 0.5 + 0.5 * Math.sin(this.time / 240);

    if (this.view.showThreat && this.view.threatCells?.size) {
      for (const key of this.view.threatCells) {
        const [x, y] = key.split(',').map(Number);
        const px = x * TILE;
        const py = y * TILE;
        ctx.fillStyle = 'rgba(185, 42, 34, 0.17)';
        ctx.fillRect(px + 1, py + 1, TILE - 2, TILE - 2);
        ctx.save();
        ctx.beginPath();
        ctx.rect(px + 2, py + 2, TILE - 4, TILE - 4);
        ctx.clip();
        ctx.strokeStyle = 'rgba(235, 86, 72, 0.32)';
        ctx.lineWidth = 1.2;
        for (let d = -TILE; d < TILE * 2; d += 12) {
          ctx.beginPath();
          ctx.moveTo(px + d, py);
          ctx.lineTo(px + d + TILE, py + TILE);
          ctx.stroke();
        }
        ctx.restore();
      }
    }

    const reachable = this.view.reachable ?? new Set<string>();
    for (const key of reachable) {
      const [x, y] = key.split(',').map(Number);
      const px = x * TILE;
      const py = y * TILE;
      ctx.fillStyle = `rgba(54, 118, 224, ${(0.24 + pulse * 0.07).toFixed(3)})`;
      ctx.fillRect(px + 2, py + 2, TILE - 4, TILE - 4);
      ctx.strokeStyle = `rgba(156, 208, 255, ${(0.58 + pulse * 0.22).toFixed(3)})`;
      ctx.lineWidth = 1.5;
      ctx.strokeRect(px + 2.5, py + 2.5, TILE - 5, TILE - 5);
    }

    const attack = this.view.attackCells ?? new Set<string>();
    for (const key of attack) {
      const [x, y] = key.split(',').map(Number);
      const px = x * TILE;
      const py = y * TILE;
      ctx.fillStyle = `rgba(218, 56, 46, ${(0.25 + pulse * 0.12).toFixed(3)})`;
      ctx.fillRect(px + 2, py + 2, TILE - 4, TILE - 4);
      this.drawCornerBrackets(px + 4, py + 4, TILE - 8, TILE - 8, '#ff8d78', 2.2);
    }

    const tactic = this.view.tacticCells ?? new Set<string>();
    for (const key of tactic) {
      const [x, y] = key.split(',').map(Number);
      const px = x * TILE;
      const py = y * TILE;
      ctx.fillStyle = `rgba(154, 84, 220, ${(0.23 + pulse * 0.08).toFixed(3)})`;
      ctx.fillRect(px + 2, py + 2, TILE - 4, TILE - 4);
      ctx.strokeStyle = 'rgba(214, 166, 255, 0.75)';
      ctx.lineWidth = 1.5;
      ctx.strokeRect(px + 2.5, py + 2.5, TILE - 5, TILE - 5);
    }

    const footprint = this.view.tacticFootprintCells ?? new Set<string>();
    for (const key of footprint) {
      const [x, y] = key.split(',').map(Number);
      const px = x * TILE;
      const py = y * TILE;
      ctx.fillStyle = `rgba(255, 194, 78, ${(0.3 + pulse * 0.14).toFixed(3)})`;
      ctx.fillRect(px + 2, py + 2, TILE - 4, TILE - 4);
      this.drawCornerBrackets(px + 3, py + 3, TILE - 6, TILE - 6, '#ffe28a', 2.4);
    }

    if (this.view.pathCells && this.view.pathCells.length > 1) {
      const pts = this.view.pathCells.map((c) => ({
        x: c.x * TILE + TILE / 2,
        y: c.y * TILE + TILE / 2,
      }));
      ctx.save();
      ctx.strokeStyle = 'rgba(20, 14, 6, 0.68)';
      ctx.lineWidth = 8;
      ctx.lineCap = 'round';
      ctx.lineJoin = 'round';
      ctx.beginPath();
      pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
      ctx.stroke();

      ctx.strokeStyle = '#ffd978';
      ctx.lineWidth = 4;
      ctx.beginPath();
      pts.forEach((p, idx) => (idx === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)));
      ctx.stroke();

      const prev = pts[pts.length - 2];
      const tip = pts[pts.length - 1];
      const ang = Math.atan2(tip.y - prev.y, tip.x - prev.x);
      ctx.fillStyle = '#ffe9a6';
      ctx.beginPath();
      ctx.moveTo(tip.x + Math.cos(ang) * 7, tip.y + Math.sin(ang) * 7);
      ctx.lineTo(tip.x + Math.cos(ang + 2.4) * 11, tip.y + Math.sin(ang + 2.4) * 11);
      ctx.lineTo(tip.x + Math.cos(ang - 2.4) * 11, tip.y + Math.sin(ang - 2.4) * 11);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }
  }

  private drawCastAuras(): void {
    const ctx = this.ctx;
    for (const aura of this.castAuras) {
      const unit = this.battle.units.find((u) => u.uid === aura.unitUid && u.hp > 0);
      if (!unit) continue;
      const pos = this.displayPos.get(unit.uid) ?? unit.pos;
      const cx = pos.x * TILE + TILE / 2;
      const cy = pos.y * TILE + TILE - 8;
      const p = Math.min(1, (this.time - aura.born) / aura.duration);
      ctx.save();
      ctx.globalAlpha = Math.sin(p * Math.PI) * 0.85;
      ctx.strokeStyle = aura.color;
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.ellipse(cx, cy, 24 + p * 12, 9 + p * 5, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.ellipse(cx, cy - p * 26, 20, 7, 0, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }
  }

  private drawCornerBrackets(
    x: number,
    y: number,
    w: number,
    h: number,
    color: string,
    lineWidth: number,
  ): void {
    const ctx = this.ctx;
    const len = 11;
    ctx.strokeStyle = color;
    ctx.lineWidth = lineWidth;
    ctx.beginPath();
    ctx.moveTo(x, y + len);
    ctx.lineTo(x, y);
    ctx.lineTo(x + len, y);
    ctx.moveTo(x + w - len, y);
    ctx.lineTo(x + w, y);
    ctx.lineTo(x + w, y + len);
    ctx.moveTo(x + w, y + h - len);
    ctx.lineTo(x + w, y + h);
    ctx.lineTo(x + w - len, y + h);
    ctx.moveTo(x + len, y + h);
    ctx.lineTo(x, y + h);
    ctx.lineTo(x, y + h - len);
    ctx.stroke();
  }

  // -------------------------------------------------------------------------
  // Units & Multi-State Animation (`mov / atk / spc / low-HP`)
  // -------------------------------------------------------------------------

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
      const isSelected = this.view.selectedUid === unit.uid;
      const isHovered =
        this.hovered !== null && this.hovered.x === unit.pos.x && this.hovered.y === unit.pos.y;
      const isMoving = this.tweens.has(unit.uid);
      const isLowHp = unit.hp / unit.maxHp < 0.3;
      const isCasting = this.castAuras.some((a) => a.unitUid === unit.uid);

      const shake = this.shakes.get(unit.uid);
      const shaking = shake && this.time >= shake.born && this.time - shake.born < 200;
      const shakeX = shaking ? Math.sin((this.time - shake.born) * 0.14) * shake.intensity : 0;

      // Two-phase attack lunge: brief wind-up pullback (-0.25), then sharp forward strike
      const lunge = this.lunges.get(unit.uid);
      let lungeX = 0;
      let lungeY = 0;
      let attackTilt = 0;
      if (lunge && this.time >= lunge.born) {
        const p = Math.min(1, (this.time - lunge.born) / lunge.duration);
        const curve = p < 0.22 ? -(p / 0.22) * 0.28 : Math.sin(((p - 0.22) / 0.78) * Math.PI);
        lungeX = lunge.dx * curve;
        lungeY = lunge.dy * curve;
        attackTilt = curve * 0.12;
      }

      const uidHash = unit.uid.charCodeAt(unit.uid.length - 1) * 137;
      const breathSpeed = isLowHp ? 240 : 420;
      const breath = Math.sin((this.time + uidHash) / breathSpeed);
      const strideBob = isMoving ? Math.abs(Math.sin(this.time / 72)) * 5.5 : 0;
      const castFloat = isCasting ? 5 + Math.sin(this.time / 80) * 2 : 0;

      // Classic 曹操传 low-HP fatigue: slightly slumped panting posture
      const scaleY = (isLowHp ? 0.93 : 1) + breath * (isLowHp ? 0.032 : 0.014);
      const scaleX = (isLowHp ? 1.03 : 1) - breath * 0.009;

      const cx = px + TILE / 2 + shakeX + lungeX;
      const baseY = py + TILE - 6 + lungeY;

      this.drawUnitGroundRing(unit, cx, baseY, isSelected, isLowHp);

      ctx.save();
      if (unit.acted && unit.faction === 'cao') {
        ctx.filter = 'saturate(0.35) brightness(0.75)';
      } else if (this.hitFlashes.has(unit.uid) && this.time >= (this.hitFlashes.get(unit.uid) ?? 0)) {
        ctx.filter = 'brightness(2.2) contrast(1.1)';
      } else if (isCasting) {
        ctx.filter = 'brightness(1.22) drop-shadow(0 0 6px rgba(255, 220, 120, 0.7))';
      }

      const flipLeft = this.facingLeft.get(unit.uid) ?? false;
      ctx.translate(cx, baseY - strideBob - castFloat);
      ctx.rotate(flipLeft ? -attackTilt : attackTilt);
      ctx.scale((flipLeft ? -1 : 1) * scaleX, scaleY);

      const sprite = this.ensureMiniature(unit);
      if (sprite) {
        ctx.drawImage(sprite, -UNIT_DRAW_W / 2, -UNIT_DRAW_H + 8, UNIT_DRAW_W, UNIT_DRAW_H);
      } else {
        ctx.fillStyle = unit.faction === 'cao' ? '#3a68a8' : unit.faction === 'ally' ? '#3b7c54' : '#a84432';
        ctx.beginPath();
        ctx.arc(0, -28, 18, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();

      // Classic low-HP panting/danger indicator
      if (isLowHp) {
        const dropY = py + 2 + ((this.time / 35) % 8);
        ctx.fillStyle = 'rgba(255, 110, 90, 0.85)';
        ctx.beginPath();
        ctx.arc(px + 10, dropY, 2.4, 0, Math.PI * 2);
        ctx.fill();
      }

      this.drawBars(unit, px + shakeX, py);
      this.drawFactionSeal(unit, px + shakeX, py);
      this.drawStatuses(unit, px, py);

      if (isSelected) {
        this.drawCornerBrackets(px + 2, py + 2, TILE - 4, TILE - 4, '#ffe17a', 2.4);
        const bob = Math.sin(this.time / 180) * 3;
        ctx.fillStyle = '#ffe17a';
        ctx.strokeStyle = 'rgba(20, 12, 4, 0.85)';
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(px + TILE / 2 - 7, py - 24 + bob);
        ctx.lineTo(px + TILE / 2 + 7, py - 24 + bob);
        ctx.lineTo(px + TILE / 2, py - 15 + bob);
        ctx.closePath();
        ctx.fill();
        ctx.stroke();
      }

      if (isSelected || isHovered || unit.commander || unit.ai === 'boss') {
        this.drawUnitNameplate(unit, px + TILE / 2, py + TILE + 1);
      }
    }
  }

  private drawDyingUnits(): void {
    const ctx = this.ctx;
    for (const d of this.dyingUnits) {
      const p = Math.min(1, (this.time - d.born) / 650);
      const cx = d.x * TILE + TILE / 2;
      const baseY = d.y * TILE + TILE - 6;
      const sprite = this.ensureMiniature(d.unit);
      ctx.save();
      ctx.globalAlpha = Math.max(0, 1 - p);
      ctx.translate(cx, baseY + p * 8);
      ctx.scale((d.facingLeft ? -1 : 1) * (1 - p * 0.15), 1 - p * 0.2);
      if (sprite) {
        ctx.filter = 'grayscale(0.8) brightness(0.7)';
        ctx.drawImage(sprite, -UNIT_DRAW_W / 2, -UNIT_DRAW_H + 8, UNIT_DRAW_W, UNIT_DRAW_H);
      }
      ctx.restore();

      ctx.save();
      ctx.fillStyle = `rgba(30, 26, 22, ${((1 - p) * 0.45).toFixed(3)})`;
      for (let i = 0; i < 4; i++) {
        const ang = i * 1.57 + p * 1.5;
        ctx.beginPath();
        ctx.arc(cx + Math.cos(ang) * (10 + p * 16), baseY - 20 - p * 22, 9 + p * 8, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
  }

  private drawUnitGroundRing(
    unit: Unit,
    cx: number,
    baseY: number,
    selected: boolean,
    isLowHp: boolean,
  ): void {
    const ctx = this.ctx;
    ctx.fillStyle = 'rgba(8, 6, 4, 0.36)';
    ctx.beginPath();
    ctx.ellipse(cx + 2, baseY, 26, 9, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = 'rgba(8, 6, 4, 0.26)';
    ctx.beginPath();
    ctx.ellipse(cx, baseY, 17, 6, 0, 0, Math.PI * 2);
    ctx.fill();

    const lowPulse = isLowHp && Math.sin(this.time / 160) > 0;
    const ringColor = selected
      ? '#ffe17a'
      : lowPulse
        ? '#ff5a4a'
        : unit.faction === 'cao'
          ? '#6bb8ff'
          : unit.faction === 'ally'
            ? '#65d69a'
            : '#e59a4a';
    ctx.strokeStyle = ringColor;
    ctx.lineWidth = selected ? 2.6 : 1.8;
    ctx.setLineDash(unit.faction === 'ally' ? [5, 3] : []);
    ctx.beginPath();
    ctx.ellipse(cx, baseY, 23, 7.5, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
  }

  private drawFactionSeal(unit: Unit, px: number, py: number): void {
    const ctx = this.ctx;
    const cfg =
      unit.faction === 'cao'
        ? { bg: '#1e4a82', text: '我', border: '#a8d4ff' }
        : unit.faction === 'ally'
          ? { bg: '#215c3d', text: '友', border: '#9ee8be' }
          : { bg: '#7d2a20', text: '敌', border: '#f2b885' };
    const bx = px + TILE - 18;
    const by = py - 15;
    ctx.fillStyle = 'rgba(0,0,0,0.65)';
    ctx.fillRect(bx - 1, by - 1, 17, 15);
    ctx.fillStyle = cfg.bg;
    ctx.fillRect(bx, by, 15, 13);
    ctx.strokeStyle = cfg.border;
    ctx.lineWidth = 1;
    ctx.strokeRect(bx + 0.5, by + 0.5, 14, 12);
    ctx.font = 'bold 10px "Songti SC", serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = '#fff9eb';
    ctx.fillText(cfg.text, bx + 7.5, by + 7);
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';

    if (unit.commander || unit.ai === 'boss') {
      ctx.fillStyle = '#f5ce69';
      ctx.strokeStyle = '#241808';
      ctx.lineWidth = 1;
      const gx = px + 6;
      const gy = py - 9;
      ctx.beginPath();
      ctx.moveTo(gx, gy + 4);
      ctx.lineTo(gx + 1, gy - 2);
      ctx.lineTo(gx + 4, gy + 1);
      ctx.lineTo(gx + 6, gy - 4);
      ctx.lineTo(gx + 8, gy + 1);
      ctx.lineTo(gx + 11, gy - 2);
      ctx.lineTo(gx + 12, gy + 4);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    }
  }

  private drawBars(unit: Unit, px: number, py: number): void {
    const ctx = this.ctx;
    const width = 44;
    const hpRatio = Math.max(0, Math.min(1, unit.hp / unit.maxHp));
    const mpRatio = unit.maxMp > 0 ? Math.max(0, Math.min(1, unit.mp / unit.maxMp)) : 0;
    const barX = px + 4;
    const barY = py - 13;
    const totalH = unit.faction === 'cao' && unit.maxMp > 0 ? 9 : 6;

    ctx.fillStyle = 'rgba(12, 9, 6, 0.85)';
    ctx.fillRect(barX - 1, barY - 1, width + 2, totalH + 2);
    ctx.strokeStyle = 'rgba(180, 146, 86, 0.65)';
    ctx.lineWidth = 0.8;
    ctx.strokeRect(barX - 1, barY - 1, width + 2, totalH + 2);

    ctx.fillStyle =
      unit.faction === 'enemy'
        ? '#d95343'
        : unit.faction === 'ally'
          ? '#43c497'
          : hpRatio < 0.3
            ? '#e89d42'
            : '#5fd46e';
    ctx.fillRect(barX, barY, Math.round(width * hpRatio), 5);

    if (unit.faction === 'cao' && unit.maxMp > 0) {
      ctx.fillStyle = '#4c8be0';
      ctx.fillRect(barX, barY + 6, Math.round(width * mpRatio), 3);
    }
  }

  private drawUnitNameplate(unit: Unit, cx: number, y: number): void {
    const ctx = this.ctx;
    ctx.font = '600 11px "Songti SC", "Noto Serif CJK SC", serif';
    const text = unit.name;
    const w = ctx.measureText(text).width + 12;
    const x = Math.max(2, Math.min(this.worldW - w - 2, cx - w / 2));
    const clampedY = Math.min(this.worldH - 16, y - 4);
    ctx.fillStyle = 'rgba(14, 10, 7, 0.84)';
    ctx.fillRect(x, clampedY, w, 15);
    ctx.strokeStyle =
      unit.faction === 'cao'
        ? 'rgba(120, 176, 240, 0.72)'
        : unit.faction === 'ally'
          ? 'rgba(110, 210, 150, 0.72)'
          : 'rgba(224, 146, 86, 0.75)';
    ctx.lineWidth = 0.9;
    ctx.strokeRect(x + 0.5, clampedY + 0.5, w - 1, 14);
    ctx.fillStyle = '#f5e9ce';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(text, x + w / 2, clampedY + 8);
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
  }

  private drawStatuses(unit: Unit, px: number, py: number): void {
    if (!unit.statuses.length) return;
    const ctx = this.ctx;
    const cfg: Record<string, { color: string; label: string }> = {
      poison: { color: '#78c94b', label: '毒' },
      confuse: { color: '#e3b242', label: '乱' },
      paralyze: { color: '#b57ee0', label: '痹' },
      seal: { color: '#6ca4e0', label: '封' },
    };
    let offset = 0;
    for (const st of unit.statuses) {
      const info = cfg[st] ?? { color: '#bbb', label: '!' };
      ctx.fillStyle = 'rgba(12, 9, 6, 0.82)';
      ctx.fillRect(px + 2 + offset, py + 2, 13, 13);
      ctx.strokeStyle = info.color;
      ctx.lineWidth = 1;
      ctx.strokeRect(px + 2.5 + offset, py + 2.5, 12, 12);
      ctx.font = 'bold 9px sans-serif';
      ctx.fillStyle = info.color;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(info.label, px + 8.5 + offset, py + 9);
      offset += 15;
    }
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
  }

  private drawCursor(): void {
    if (!this.hovered) return;
    const px = this.hovered.x * TILE;
    const py = this.hovered.y * TILE;
    this.drawCornerBrackets(px + 2, py + 2, TILE - 4, TILE - 4, 'rgba(255, 240, 185, 0.9)', 1.8);
  }

  private drawProjectiles(): void {
    const ctx = this.ctx;
    for (const p of this.projectiles) {
      const t = Math.max(0, Math.min(1, (this.time - p.born) / p.duration));
      const x = p.fromX + (p.toX - p.fromX) * t;
      const arcH = p.kind === 'boulder' ? 56 : 26;
      const y = p.fromY + (p.toY - p.fromY) * t - Math.sin(t * Math.PI) * arcH;
      const ang = Math.atan2(
        p.toY - p.fromY - Math.cos(t * Math.PI) * arcH * Math.PI,
        p.toX - p.fromX,
      );

      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(ang);
      if (p.kind === 'arrow') {
        ctx.strokeStyle = '#ffe9b2';
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.moveTo(-14, 0);
        ctx.lineTo(10, 0);
        ctx.stroke();
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.moveTo(13, 0);
        ctx.lineTo(7, -3.5);
        ctx.lineTo(7, 3.5);
        ctx.closePath();
        ctx.fill();
      } else {
        ctx.fillStyle = 'rgba(255, 120, 40, 0.55)';
        ctx.beginPath();
        ctx.arc(-4, 0, 11, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = '#5a5048';
        ctx.beginPath();
        ctx.arc(0, 0, 7, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.restore();
    }
  }

  private drawTacticBursts(): void {
    const ctx = this.ctx;
    for (const burst of this.tacticBursts) {
      if (this.time < burst.born) continue;
      const p = Math.max(0, Math.min(1, (this.time - burst.born) / burst.duration));
      const alpha = p < 0.2 ? p / 0.2 : Math.max(0, 1 - (p - 0.2) / 0.8);

      for (const cell of burst.cells) {
        const cx = cell.x * TILE + TILE / 2;
        const cy = cell.y * TILE + TILE / 2;
        ctx.save();
        ctx.globalAlpha = alpha;

        if (burst.element === 'fire') {
          const grad = ctx.createRadialGradient(cx, cy, 4, cx, cy, 36);
          grad.addColorStop(0, 'rgba(255, 244, 175, 0.95)');
          grad.addColorStop(0.45, 'rgba(245, 110, 32, 0.82)');
          grad.addColorStop(1, 'rgba(160, 20, 10, 0)');
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.arc(cx, cy - p * 16, 24 + p * 14, 0, Math.PI * 2);
          ctx.fill();
          for (let i = 0; i < 6; i++) {
            const ang = i * 1.05 + p * 4;
            ctx.fillStyle = '#ffd56a';
            ctx.beginPath();
            ctx.arc(cx + Math.cos(ang) * (10 + p * 18), cy - p * 28 - i * 3, 2.5, 0, Math.PI * 2);
            ctx.fill();
          }
        } else if (burst.element === 'water') {
          ctx.strokeStyle = '#9ee2ff';
          ctx.lineWidth = 3;
          ctx.beginPath();
          ctx.ellipse(cx, cy, 10 + p * 28, 6 + p * 14, 0, 0, Math.PI * 2);
          ctx.stroke();
          ctx.fillStyle = 'rgba(84, 182, 240, 0.42)';
          ctx.beginPath();
          ctx.arc(cx, cy - Math.sin(p * Math.PI) * 18, 16, 0, Math.PI * 2);
          ctx.fill();
        } else if (burst.element === 'wind' || burst.element === 'earth') {
          ctx.strokeStyle = burst.element === 'wind' ? '#a6f0d0' : '#d8b786';
          ctx.lineWidth = 2.6;
          for (let i = 0; i < 3; i++) {
            ctx.beginPath();
            ctx.arc(cx, cy - i * 8, 12 + p * 22, p * 6 + i * 2, p * 6 + i * 2 + 2.4);
            ctx.stroke();
          }
        } else if (burst.element === 'heal') {
          const grad = ctx.createRadialGradient(cx, cy, 4, cx, cy, 34);
          grad.addColorStop(0, 'rgba(245, 255, 210, 0.9)');
          grad.addColorStop(0.55, 'rgba(110, 224, 140, 0.5)');
          grad.addColorStop(1, 'rgba(110, 224, 140, 0)');
          ctx.fillStyle = grad;
          ctx.beginPath();
          ctx.arc(cx, cy, 28, 0, Math.PI * 2);
          ctx.fill();
          ctx.strokeStyle = '#e8ffbe';
          ctx.lineWidth = 2;
          ctx.beginPath();
          ctx.ellipse(cx, cy + 12 - p * 34, 20, 7, 0, 0, Math.PI * 2);
          ctx.stroke();
        } else {
          ctx.strokeStyle = '#c880ff';
          ctx.lineWidth = 2.5;
          ctx.beginPath();
          ctx.arc(cx, cy, 10 + p * 22, 0, Math.PI * 2);
          ctx.stroke();
          ctx.fillStyle = 'rgba(140, 56, 200, 0.35)';
          ctx.beginPath();
          ctx.arc(cx, cy, 18, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.restore();
      }
    }
  }

  private drawSlashes(): void {
    const ctx = this.ctx;
    for (const slash of this.slashes) {
      if (this.time < slash.born) continue;
      const p = (this.time - slash.born) / 310;
      if (p < 0 || p > 1) continue;
      ctx.save();
      ctx.translate(slash.x, slash.y);
      ctx.rotate(slash.angle);
      ctx.globalAlpha = Math.max(0, 1 - p);

      if (slash.parry) {
        // Silver metallic shield-deflection spark
        ctx.strokeStyle = '#e6f4ff';
        ctx.lineWidth = 2.6;
        for (let i = 0; i < 6; i++) {
          const a = (i * Math.PI) / 3 + p * 0.4;
          ctx.beginPath();
          ctx.moveTo(Math.cos(a) * 5, Math.sin(a) * 5);
          ctx.lineTo(Math.cos(a) * (14 + p * 14), Math.sin(a) * (14 + p * 14));
          ctx.stroke();
        }
      } else {
        // Sweeping classical S-sprite crescent weapon arc
        ctx.strokeStyle = slash.crit ? '#ffe680' : '#fff7e0';
        ctx.lineWidth = slash.crit ? 6 : 3.8;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.arc(0, 0, slash.crit ? 32 : 24, -1.2 + p * 0.7, 1.0 + p * 0.7);
        ctx.stroke();

        ctx.strokeStyle = slash.crit ? '#ff6a3c' : '#ffcf70';
        ctx.lineWidth = slash.crit ? 2.8 : 1.8;
        ctx.beginPath();
        ctx.arc(0, 0, slash.crit ? 38 : 29, -0.9 + p * 0.7, 0.8 + p * 0.7);
        ctx.stroke();

        if (slash.crit) {
          ctx.strokeStyle = '#fff3b8';
          ctx.lineWidth = 2;
          for (let i = 0; i < 8; i++) {
            const a = (i * Math.PI) / 4 + p * 0.5;
            ctx.beginPath();
            ctx.moveTo(Math.cos(a) * (8 + p * 12), Math.sin(a) * (8 + p * 12));
            ctx.lineTo(Math.cos(a) * (20 + p * 24), Math.sin(a) * (20 + p * 24));
            ctx.stroke();
          }
        }
      }
      ctx.restore();
    }
  }

  private drawPopups(): void {
    this.drawSlashes();
    const ctx = this.ctx;
    ctx.textAlign = 'center';
    for (const popup of this.popups) {
      const p = (this.time - popup.born) / 1200;
      const alpha = p < 0.15 ? p / 0.15 : Math.max(0, 1 - (p - 0.15) / 0.85);
      const scale = popup.big && p < 0.2 ? 1.25 - p * 1.25 : 1;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.translate(popup.x, popup.y - p * 30);
      ctx.scale(scale, scale);
      ctx.font = popup.big
        ? 'bold 20px "Songti SC", "Noto Serif CJK SC", serif'
        : 'bold 16px "Songti SC", "Noto Serif CJK SC", serif';
      ctx.strokeStyle = 'rgba(12, 8, 4, 0.92)';
      ctx.lineWidth = 4.5;
      ctx.strokeText(popup.text, 0, 0);
      ctx.fillStyle = popup.color;
      ctx.fillText(popup.text, 0, 0);
      ctx.restore();
    }
    ctx.textAlign = 'left';
  }

  private drawAtmosphere(): void {
    const ctx = this.ctx;
    for (let i = 0; i < 3; i++) {
      const seed = (i * 7919 + 13) % 1000;
      const phase = this.time / 18000 + i * 1.9;
      const x = ((seed / 1000) * this.worldW + Math.sin(phase) * 160 + this.worldW) % this.worldW;
      const y = ((seed * 0.37) % this.worldH + Math.cos(phase * 0.7) * 80 + this.worldH) % this.worldH;
      const r = 160 + (seed % 110);
      const g = ctx.createRadialGradient(x, y, r * 0.15, x, y, r);
      g.addColorStop(0, 'rgba(12, 16, 22, 0.05)');
      g.addColorStop(1, 'rgba(12, 16, 22, 0)');
      ctx.fillStyle = g;
      ctx.fillRect(x - r, y - r, r * 2, r * 2);
    }
  }

  private drawWeather(): void {
    const ctx = this.ctx;
    const weather = this.battle.weather;
    if (weather === 'sunny') return;

    if (weather === 'cloudy') {
      ctx.fillStyle = 'rgba(20, 30, 46, 0.12)';
      ctx.fillRect(0, 0, this.worldW, this.worldH);
      return;
    }

    if (weather === 'rain') {
      ctx.fillStyle = 'rgba(14, 24, 40, 0.14)';
      ctx.fillRect(0, 0, this.worldW, this.worldH);
      ctx.strokeStyle = 'rgba(195, 220, 245, 0.45)';
      ctx.lineWidth = 1.1;
      for (let i = 0; i < 120; i++) {
        const seed = (i * 2654435761) >>> 0;
        const speed = 0.55 + (seed % 100) / 180;
        const x = ((seed % this.worldW) + this.time * 0.24) % this.worldW;
        const y = ((seed % this.worldH) + this.time * speed * 0.85) % this.worldH;
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(x - 5, y + 17);
        ctx.stroke();
      }
      return;
    }

    if (weather === 'snow') {
      ctx.fillStyle = 'rgba(210, 226, 244, 0.08)';
      ctx.fillRect(0, 0, this.worldW, this.worldH);
      ctx.fillStyle = 'rgba(244, 250, 255, 0.85)';
      for (let i = 0; i < 95; i++) {
        const seed = (i * 40503 + 17) >>> 0;
        const drift = Math.sin(this.time / 900 + i) * 16;
        const x = ((seed % this.worldW) + drift + this.worldW) % this.worldW;
        const y = ((seed % this.worldH) + this.time * (0.08 + (seed % 40) / 500)) % this.worldH;
        ctx.beginPath();
        ctx.arc(x, y, 1.5 + (seed % 3), 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  private drawVignette(): void {
    const ctx = this.ctx;
    const g = ctx.createRadialGradient(
      this.worldW / 2,
      this.worldH / 2,
      Math.min(this.worldW, this.worldH) * 0.42,
      this.worldW / 2,
      this.worldH / 2,
      Math.max(this.worldW, this.worldH) * 0.78,
    );
    g.addColorStop(0, 'rgba(0,0,0,0)');
    g.addColorStop(1, 'rgba(6, 4, 2, 0.3)');
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, this.worldW, this.worldH);
  }

  private drawTurnBanner(): void {
    const elapsed = this.time - this.turnBannerAt;
    if (!this.turnBannerText || elapsed > 1450) return;
    const ctx = this.ctx;
    const alpha =
      elapsed < 220 ? elapsed / 220 : elapsed > 1100 ? (1450 - elapsed) / 350 : 1;
    ctx.save();
    ctx.globalAlpha = Math.max(0, Math.min(1, alpha));
    const cy = this.worldH / 2;

    const bg = ctx.createLinearGradient(0, cy - 42, this.worldW, cy - 42);
    bg.addColorStop(0, 'rgba(14, 10, 7, 0)');
    bg.addColorStop(0.2, 'rgba(20, 14, 9, 0.84)');
    bg.addColorStop(0.8, 'rgba(20, 14, 9, 0.84)');
    bg.addColorStop(1, 'rgba(14, 10, 7, 0)');
    ctx.fillStyle = bg;
    ctx.fillRect(0, cy - 38, this.worldW, 76);

    const rule = ctx.createLinearGradient(this.worldW * 0.15, 0, this.worldW * 0.85, 0);
    rule.addColorStop(0, 'rgba(212, 169, 76, 0)');
    rule.addColorStop(0.5, 'rgba(235, 195, 108, 0.95)');
    rule.addColorStop(1, 'rgba(212, 169, 76, 0)');
    ctx.strokeStyle = rule;
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(this.worldW * 0.15, cy - 38);
    ctx.lineTo(this.worldW * 0.85, cy - 38);
    ctx.moveTo(this.worldW * 0.15, cy + 38);
    ctx.lineTo(this.worldW * 0.85, cy + 38);
    ctx.stroke();

    ctx.font = 'bold 34px "Songti SC", "Noto Serif CJK SC", serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.shadowColor = 'rgba(0, 0, 0, 0.8)';
    ctx.shadowBlur = 12;
    ctx.fillStyle = '#f6dc99';
    ctx.fillText(this.turnBannerText, this.worldW / 2, cy + 2);
    ctx.restore();
  }

  static distance(a: Cell, b: Cell): number {
    return chebyshev(a, b);
  }
}
