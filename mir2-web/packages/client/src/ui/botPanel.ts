// Not Delphi: the AI bot window. The 机器人 button (left of the 画质 button) opens a large window (like the full map
// view; light, dragged by its head bar) with tabs:
//   概览 the online count (and the wanted count, POST /api/bots/target), modes, jobs, levels, personalities, kill EXP
//        per hour;
//   地图 every map and dungeon floor with bots or monsters (count, mean level, kill EXP per hour, reachable cells, bot
//        and monster density, monster level); a click shows that map's minimap picture with the
//        bots' live cells (GET /api/bots/map, every second; hover shows name, level, job);
//   统计 mean and percentiles over the online bots: level, gold, gold per hour, levels per hour, per job;
//   稀有 the rare items in the world (top weapons, other good weapons, level 40+ gear, classic jewelry) by name;
//   市场 the market 寄售: listings per group, sales; 刷怪 the 【刷新本层怪物】 button (POST /api/dungeon/refresh {by}: fills
//        every monster line of the dungeon floor the hero stands on; off outside a dungeon floor, GET /api/bots?by=
//        gives the hero's floor);
//   行会 guilds and 沙巴克;  排行 the highest bots.
// GET /api/bots refreshes every 2 s while the window is open. Any player may change the wanted count (user decision).
// 概览 also has the 【触发怪物攻城】 button (POST /api/siege/monster/start, any player) and the siege status.
import type { LibraryLoader } from '../assets/libLoader';
import type { AutoPotionSetting } from '../game/settings';
import { MMAP_LIB } from './uiLayout';

export interface Summary {
  n: number;
  mean: number;
  p10: number;
  p50: number;
  p90: number;
  max: number;
}

export interface BotMapRow {
  map: string;
  title: string;
  count: number;
  avgLevel?: number;
  mini?: number;
  farm?: number;
  walk?: number;
  back?: number;
  idle?: number;
  /** Kill EXP per hour on the map, last 10 min (all players; bots only). */
  expHr?: number;
  botExpHr?: number;
  /** Monsters killed on the map in the last 5 min. */
  kills5m?: number;
  /** Reachable cells; bots and live monsters per 1 000 of them; mean and highest monster level. */
  cells?: number;
  botDensity?: number;
  mons?: number;
  monDensity?: number;
  monLevel?: number;
  monLevelMax?: number;
}

export interface RareRow {
  name: string;
  kind: 'top' | 'weapon' | 'gear40' | 'jewelry';
  total: number;
  worn: number;
  bag: number;
  storage: number;
  ground: number;
}

/** The 稀有 tab sections, in order. */
export const RARE_KINDS: readonly [RareRow['kind'], string][] = [
  ['top', '顶级武器 (40 级以上)'],
  ['weapon', '其他好武器 (价格 2 万以上)'],
  ['gear40', '40 级以上衣服和首饰'],
  ['jewelry', '经典首饰和头盔 (价格 2 万以上)'],
];

export interface BotStatsView {
  enabled: boolean;
  tickMs?: number;
  tickPeakMs?: number;
  /** The largest bot think delay in the last second (ms; the server's think time limit pushes thinks later). */
  thinkLagMs?: number;
  humans?: number;
  target?: number;
  total?: number;
  online?: number;
  dead?: number;
  modes?: Record<string, number>;
  levels?: { range: string; count: number }[];
  maps?: BotMapRow[];
  /** World kill EXP per hour, last 10 min (all players; bots only). */
  expHr?: number;
  botExpHr?: number;
  /** World monster kills in the last 5 min. */
  kills5m?: number;
  /** Rare items in the world by name (online players' worn slots, bags, storage, and the ground). */
  rare?: RareRow[];
  /** Levels bots bought with gold since the server start, and the gold paid. */
  goldLevels?: { count: number; gold: number };
  /** The floor the hero stands on (GET /api/bots?by=): map, title, dungeon floor or not, monsters alive / wanted. */
  hero?: HeroFloor | null;
  /** Market 寄售: listings per group (0 = all, then 武器 ... 手镯), bot listings, sales in the last hour, last 20 sales. */
  market?: {
    listings: number[];
    botListings: number;
    sales1h: number;
    gold1h: number;
    recent: { at: number; name: string; price: number; seller: string; buyer: string; sellerBot: boolean; buyerBot: boolean }[];
  };
  /** Bots per job: warrior, wizard, taoist. */
  jobs?: number[];
  personalities?: { label: string; count: number }[];
  top?: { name: string; level: number; title: string; mode: string; gold: number; job?: number; personality?: string; guild?: string }[];
  guilds?: { name: string; chief: string; members: number; bots: number; wars: string[] }[];
  castle?: { owner: string; underWar: boolean; fighting: string[]; signups: { guild: string; date: string }[] };
  agg?: { level: Summary; gold: Summary; goldPerHour: Summary; levelsPerHour: Summary };
  byJob?: { job: number; count: number; level: number; gold: number; goldPerHour: number }[];
  monsterSiege?: MonsterSiegeView;
}

/** The 怪物攻城 status (server game/monsterSiege.ts MonsterSiegeStatus). */
export interface MonsterSiegeView {
  state: 'idle' | 'countdown' | 'active' | 'cleanup';
  msLeft: number;
  wave: number;
  waves: number;
  alive: number;
  spawned: number;
  killed: number;
  startedBy: string | null;
  /** The towns under attack (比奇城、盟重土城、苍月岛和白日门); absent from an older server. */
  towns?: string;
}

/** The status line under the 怪物攻城 button. */
export function siegeStatusText(v: MonsterSiegeView | undefined): string {
  if (!v || v.state === 'idle') return '怪物攻城：未开始';
  const sec = Math.ceil(v.msLeft / 1000);
  const clock = `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`;
  if (v.state === 'countdown') return `怪物攻城：倒计时 ${clock}（${v.startedBy ?? ''} 发动）`;
  if (v.state === 'active') return `怪物攻城：进行中 第 ${v.wave}/${v.waves} 波 · 存活 ${v.alive} · 击杀 ${v.killed} · 剩余 ${clock}`;
  return `怪物攻城：收尾中 · 存活 ${v.alive} · ${clock} 后退去`;
}

/** GET /api/bots/map: map size and bots [x, y, level, job, botState, name, mode, spot map]. */
export interface BotMapView {
  map: string;
  width: number;
  height: number;
  bots: [number, number, number, number, number, string, string?, string?][];
}

export interface HeroFloor {
  name: string;
  map: string;
  title: string;
  dungeon: boolean;
  alive: number;
  wanted: number;
}

/** The 刷怪 tab's status line: where the hero is, and the monsters of the floor when it is a dungeon floor. */
export function heroFloorText(h: HeroFloor | null | undefined): string {
  if (!h) return '没有找到你的角色（要在游戏里打开这个窗口）';
  const where = `${h.name} 在 ${h.title} (${h.map})`;
  return h.dungeon ? `${where}　地下城层　本层怪物 ${fmt(h.alive)} / ${fmt(h.wanted)}` : `${where}　不是地下城层`;
}

const AUTO_POTION_STEPS = [0, 20, 30, 40, 50, 60, 70, 80, 90];
const AUTO_HUNT_ESCAPE_STEPS = [0, 20, 30, 40];

export interface AutoHuntControlState {
  enabled: boolean;
  escapeHp: number;
}

export type BotTab = 'overview' | 'maps' | 'stats' | 'rare' | 'market' | 'dungeon' | 'guilds' | 'top';
const TABS: [BotTab, string][] = [
  ['overview', '概览'], ['maps', '地图'], ['stats', '统计'], ['rare', '稀有'], ['market', '市场'], ['dungeon', '刷怪'], ['guilds', '行会'],
  ['top', '排行'],
];
const MARKET_GROUPS = ['全部', '武器', '衣服', '头盔', '项链', '戒指', '手镯'];

export type MapGroupId =
  | 'all'
  | 'world'
  | 'huanjing'
  | 'woma'
  | 'zuma'
  | 'shimu'
  | 'wugong'
  | 'kulou'
  | 'kuangqu'
  | 'fengmo'
  | 'shimo'
  | 'gumo'
  | 'niumo'
  | 'chiyue'
  | 'molong'
  | 'other';

export const MAP_GROUPS: readonly [MapGroupId, string][] = [
  ['all', '全部'],
  ['world', '城镇/野外'],
  ['huanjing', '幻境'],
  ['woma', '沃玛'],
  ['zuma', '祖玛'],
  ['shimu', '石墓'],
  ['wugong', '蜈蚣洞'],
  ['kulou', '骷髅/洞穴'],
  ['kuangqu', '矿区'],
  ['fengmo', '封魔'],
  ['shimo', '尸魔'],
  ['gumo', '骨魔'],
  ['niumo', '牛魔'],
  ['chiyue', '赤月'],
  ['molong', '魔龙'],
  ['other', '其他'],
];

/** Classifies a Mir 2 map ID into its dungeon/region subtab. */
export function mapGroupOf(map: string): Exclude<MapGroupId, 'all'> {
  if (/^H0\d\d$/i.test(map)) return 'huanjing';
  if (/^0157$|^D5\d+$/i.test(map)) return 'zuma';
  if (/^D0[2345]\d$|^E0\d\d$/i.test(map)) return 'woma';
  if (/^D7\d+$|^E7\d+$/i.test(map)) return 'shimu';
  if (/^D6\d+$|^E6\d+$/i.test(map)) return 'wugong';
  if (/^D0[01]\d$|^DM0\d\d$/i.test(map)) return 'kulou';
  if (/^D4\d+$|^E4\d+$|^Q004$/i.test(map)) return 'kuangqu';
  if (/^D20(?:0\d|1\d)$/i.test(map)) return 'fengmo';
  if (/^D205\d$/i.test(map)) return 'shimo';
  if (/^D206\d$/i.test(map)) return 'gumo';
  if (/^D207\d$/i.test(map)) return 'niumo';
  if (/^D100\d+$/i.test(map)) return 'chiyue';
  if (/^6[1-6]\d?$|^D208\d$/i.test(map)) return 'molong';
  if (/^(?:0|1|2|3|4|5|6|11|12|01\d+|10\d+|B34\d|B35\d|GA\d+)$/i.test(map)) return 'world';
  return 'other';
}

/** Natural alphanumeric compare for dungeon floor order (H001..H010, D501..D5074, D710..D717). */
export function compareFloorId(a: string, b: string): number {
  return a.localeCompare(b, 'en', { numeric: true, sensitivity: 'base' });
}

/** An EXP amount in short Chinese units: 9 800, 12.3万, 4.56亿. */
export function fmtExp(n: number): string {
  if (n >= 1e8) return `${(n / 1e8).toFixed(2)}亿`;
  if (n >= 1e4) return `${(n / 1e4).toFixed(1)}万`;
  return String(Math.round(n));
}

const MODE_NAMES: Record<string, string> = { hunt: '练级', travel: '赶路', town: '回城', shop: '购物', guild: '行会', siege: '攻城', idle: '发呆', dead: '死亡', defendMonsterSiege: '守城' };
const JOB_NAMES = ['战士', '法师', '道士'];
/** Dot colours per job on the live map: warrior red, wizard blue, taoist green. */
const JOB_COLORS = ['#ff5a4f', '#5aa8ff', '#5adf6a'];
const REFRESH_MS = 2000;
const MAP_REFRESH_MS = 1000;
/** Minimap pictures have 1.5 px per cell across, 1 px per cell down (miniMapView). */
const MMAP_PX_X = 1.5;

const STYLE = `
.mir-bot { position: absolute; top: 6px; right: 86px; z-index: 20; font: 12px/1.4 -apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif; color: #eee; user-select: none; }
.mir-bot-btn { background: rgba(14, 16, 22, 0.78); color: #9fd8ff; border: 1px solid rgba(159, 216, 255, 0.45); border-radius: 4px; padding: 3px 8px; cursor: pointer; font-size: 11px; }
.mir-bot-btn:hover, .mir-bot-btn.active { background: rgba(34, 38, 52, 0.94); border-color: #9fd8ff; }
.mir-bot-win { position: absolute; z-index: 30; left: 50%; top: 50%; transform: translate(-50%, -50%); width: min(1400px, 96%); height: min(700px, 90%); display: flex; flex-direction: column; background: #f7f8fb; border: 1px solid #c4ccd8; border-radius: 8px; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35); font: 12px/1.4 -apple-system, BlinkMacSystemFont, 'PingFang SC', sans-serif; color: #1f2733; user-select: text; }
.mir-bot-win[hidden] { display: none; }
.mir-bot-head { display: flex; align-items: center; gap: 4px; padding: 6px 8px; border-bottom: 1px solid #dde2ea; background: #eef1f6; border-radius: 8px 8px 0 0; cursor: move; user-select: none; }
.mir-bot-win.dragging { user-select: none; }
.mir-bot-head .title { color: #1d5f8a; font-weight: 600; margin-right: 10px; }
.mir-bot-tab { background: #fff; color: #3a4656; border: 1px solid #c9d1dc; border-radius: 4px; padding: 3px 12px; cursor: pointer; font-size: 12px; }
.mir-bot-tab:hover { background: #e6eef7; }
.mir-bot-tab.active { background: #2b6a96; color: #fff; border-color: #2b6a96; }
.mir-bot-close { margin-left: auto; background: none; color: #5a6575; border: none; font-size: 16px; cursor: pointer; }
.mir-bot-close:hover { color: #000; }
.mir-bot-content { flex: 1; overflow: auto; padding: 8px 12px; }
.mir-bot-label { font-size: 12px; color: #4a5566; margin: 10px 0 4px; font-weight: 600; }
.mir-bot-sum { font-size: 13px; color: #8a5a00; font-weight: 600; }
.mir-bot-set { display: flex; gap: 4px; margin: 6px 0; align-items: center; }
.mir-bot-set input { width: 70px; background: #fff; color: #1f2733; border: 1px solid #c4ccd8; border-radius: 4px; padding: 2px 4px; font-size: 11px; }
.mir-bot-set button { background: #fff; color: #2b3a4c; border: 1px solid #c4ccd8; border-radius: 4px; padding: 2px 6px; cursor: pointer; font-size: 11px; }
.mir-bot-set button:hover:not(:disabled) { background: #e6eef7; }
.mir-bot-set button:disabled { opacity: 0.5; cursor: default; }
.mir-bot-set button.on, .mir-bot-set button.on:hover:not(:disabled) { background: #2b6cb0; border-color: #2b6cb0; color: #fff; }
.mir-bot-cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 0 16px; }
.mir-bot-win table { width: 100%; border-collapse: collapse; font-size: 12px; }
.mir-bot-win th { text-align: left; color: #5a6575; font-weight: 600; padding: 2px 4px; border-bottom: 1px solid #c9d1dc; position: sticky; top: 0; background: #f7f8fb; }
.mir-bot-win td { padding: 2px 4px; border-top: 1px solid #e6e9ef; }
.mir-bot-win td.n, .mir-bot-win th.n { text-align: right; font-variant-numeric: tabular-nums; }
.mir-bot-win td.n { color: #233; }
.mir-bot-win tr.pick { cursor: pointer; }
.mir-bot-win tr.pick:hover { background: #e8f0f8; }
.mir-bot-win tr.sel { background: #d4e5f4; }
.mir-bot-bar { display: inline-block; height: 8px; background: #4f8fc0; vertical-align: middle; }
.mir-bot-maps-shell { display: flex; flex-direction: column; gap: 6px; height: 100%; }
.mir-bot-subtabs { display: flex; flex-wrap: wrap; gap: 4px; flex: none; padding-bottom: 4px; border-bottom: 1px solid #dde2ea; }
.mir-bot-subtab { background: #fff; color: #3a4656; border: 1px solid #c9d1dc; border-radius: 12px; padding: 2px 8px; cursor: pointer; font-size: 11px; line-height: 1.4; }
.mir-bot-subtab:hover { background: #e6eef7; }
.mir-bot-subtab.active { background: #2b6a96; color: #fff; border-color: #2b6a96; }
.mir-bot-subtab.empty { opacity: 0.5; }
.mir-bot-subtab .cnt { color: #1d6fa5; margin-left: 3px; font-variant-numeric: tabular-nums; }
.mir-bot-subtab.active .cnt { color: #d6ecff; }
.mir-bot-maps { display: flex; gap: 10px; flex: 1; min-height: 0; }
.mir-bot-maplist { width: 700px; overflow: auto; flex: none; }
.mir-bot-mapsum { font-size: 11px; color: #4a5566; margin: 2px 0 6px; display: flex; flex-wrap: wrap; gap: 8px; }
.mir-bot-mapview { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.mir-bot-mapview canvas { flex: 1; min-height: 0; width: 100%; background: #000; border: 1px solid #c4ccd8; }
.mir-bot-maphead { color: #8a5a00; margin-bottom: 4px; font-size: 12px; font-weight: 600; }
.mir-bot-win td.c-farm, .mir-bot-mapsum .c-farm { color: #1e8a33; }
.mir-bot-win td.c-walk, .mir-bot-mapsum .c-walk { color: #1d6fa5; }
.mir-bot-win td.c-back, .mir-bot-mapsum .c-back { color: #b06d00; }
.mir-bot-win td.c-idle, .mir-bot-mapsum .c-idle { color: #7a8494; }
.mir-bot-code { color: #8a94a4; font-size: 10px; margin-left: 4px; }
.mir-bot-msg { color: #c0392b; font-size: 11px; }
`;

const fmt = (v: number): string => (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString('en-US') : String(v));

export class BotPanel {
  private readonly root: HTMLDivElement;
  private readonly toggleBtn: HTMLButtonElement;
  private readonly win: HTMLDivElement;
  private readonly content: HTMLDivElement;
  private readonly tabBtns = new Map<BotTab, HTMLButtonElement>();
  private readonly input: HTMLInputElement;
  private readonly msg: HTMLDivElement;
  private open = false;
  private tab: BotTab = 'overview';
  private stats: BotStatsView | null = null;
  /** The map shown on the 地图 tab ('' = none yet). */
  private selectedMap = '';
  /** Active dungeon/region subtab inside the 地图 tab. */
  private mapGroup: MapGroupId = 'all';
  private mapData: BotMapView | null = null;
  private mapCanvas: HTMLCanvasElement | null = null;
  private mapImage: { image: CanvasImageSource; sx: number; sy: number; w: number; h: number; mini: number } | null = null;
  private hoverText = '';
  private timer: ReturnType<typeof setInterval> | null = null;
  private mapTimer: ReturnType<typeof setInterval> | null = null;

  constructor(
    stage: HTMLElement,
    private readonly fetchFn: typeof fetch = (...a) => fetch(...a),
    private readonly loader: LibraryLoader | null = null,
    /** The player's name (the siege notice says who started it). */
    private readonly playerName: () => string = () => '',
    /** The 自动喝药 setting of the 刷怪 tab; null = no rows (the panel without a game). */
    private readonly autoPotion: { get: () => AutoPotionSetting; set: (v: AutoPotionSetting) => void } | null = null,
    /** The 自动挂机 setting of the 刷怪 tab; null = no rows (the panel without a game). */
    private readonly autoHunt: { get: () => AutoHuntControlState; set: (v: AutoHuntControlState) => void } | null = null,
  ) {
    if (!document.getElementById('mir-bot-style')) {
      const style = document.createElement('style');
      style.id = 'mir-bot-style';
      style.textContent = STYLE;
      document.head.appendChild(style);
    }
    this.root = document.createElement('div');
    this.root.className = 'mir-bot';
    this.toggleBtn = document.createElement('button');
    this.toggleBtn.type = 'button';
    this.toggleBtn.className = 'mir-bot-btn';
    this.toggleBtn.title = 'AI 机器人英雄';
    this.toggleBtn.textContent = '机器人';
    this.toggleBtn.addEventListener('click', () => this.toggle());
    this.root.appendChild(this.toggleBtn);

    this.win = document.createElement('div');
    this.win.className = 'mir-bot-win';
    this.win.hidden = true;
    const head = document.createElement('div');
    head.className = 'mir-bot-head';
    const title = document.createElement('span');
    title.className = 'title';
    title.textContent = 'AI 机器人';
    head.appendChild(title);
    for (const [id, name] of TABS) {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'mir-bot-tab';
      b.dataset.tab = id;
      b.textContent = name;
      b.addEventListener('click', () => this.showTab(id));
      this.tabBtns.set(id, b);
      head.appendChild(b);
    }
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'mir-bot-close';
    close.title = '关闭';
    close.textContent = '×';
    close.addEventListener('click', () => this.close());
    head.appendChild(close);

    this.input = document.createElement('input');
    this.input.type = 'number';
    this.input.min = '0';
    this.input.max = '20000';
    this.input.step = '100';
    this.input.addEventListener('keydown', (e) => {
      e.stopPropagation();
      if (e.key === 'Enter') void this.setTarget(Number(this.input.value));
    });
    this.input.addEventListener('keyup', (e) => e.stopPropagation());
    this.msg = document.createElement('div');
    this.msg.className = 'mir-bot-msg';
    this.content = document.createElement('div');
    this.content.className = 'mir-bot-content';
    this.win.append(head, this.content);

    // Keep pointer events away from the game canvas behind the panel. Key events go on to the game: a clicked panel
    // button keeps the focus, so stopping them here would turn off every hotkey (M, F1-F8, skill letters). A button
    // gives the focus back after its click; only the number box keeps its keys (the game skips keys from inputs).
    for (const el of [this.root, this.win]) {
      for (const ev of ['pointerdown', 'pointerup', 'pointermove', 'mousedown', 'mouseup', 'mousemove', 'click', 'dblclick', 'contextmenu', 'wheel']) {
        el.addEventListener(ev, (e) => e.stopPropagation());
      }
      el.addEventListener('click', (e) => {
        if (e.target instanceof HTMLButtonElement) e.target.blur();
      });
    }
    this.makeDraggable(head);
    stage.append(this.root, this.win);
    this.markTab();
  }

  /**
   * Drags the window by its head (not by its buttons). The first drag swaps the centring transform for left/top in
   * pixels; the window stays inside its parent and keeps its place when it is closed and opened again.
   */
  private makeDraggable(head: HTMLElement): void {
    const win = this.win;
    let drag: { id: number; dx: number; dy: number } | null = null;
    head.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || (e.target as HTMLElement).closest('button')) return;
      const parent = win.offsetParent?.getBoundingClientRect() ?? { left: 0, top: 0 };
      const r = win.getBoundingClientRect();
      win.style.transform = 'none';
      win.style.left = `${r.left - parent.left}px`;
      win.style.top = `${r.top - parent.top}px`;
      drag = { id: e.pointerId, dx: e.clientX - r.left, dy: e.clientY - r.top };
      head.setPointerCapture(e.pointerId);
      win.classList.add('dragging');
      e.preventDefault();
    });
    head.addEventListener('pointermove', (e) => {
      if (!drag || e.pointerId !== drag.id) return;
      const p = win.offsetParent as HTMLElement | null;
      const pr = p?.getBoundingClientRect() ?? { left: 0, top: 0, width: window.innerWidth, height: window.innerHeight };
      // Keep at least the head on screen: 40 px of it across, all of it down.
      const x = Math.min(Math.max(e.clientX - drag.dx - pr.left, 40 - win.offsetWidth), pr.width - 40);
      const y = Math.min(Math.max(e.clientY - drag.dy - pr.top, 0), pr.height - head.offsetHeight);
      win.style.left = `${Math.round(x)}px`;
      win.style.top = `${Math.round(y)}px`;
    });
    const end = (e: PointerEvent): void => {
      if (!drag || e.pointerId !== drag.id) return;
      drag = null;
      win.classList.remove('dragging');
      if (head.hasPointerCapture(e.pointerId)) head.releasePointerCapture(e.pointerId);
    };
    head.addEventListener('pointerup', end);
    head.addEventListener('pointercancel', end);
  }

  get isOpen(): boolean {
    return this.open;
  }

  get currentTab(): BotTab {
    return this.tab;
  }

  toggle(): void {
    this.open = !this.open;
    this.win.hidden = !this.open;
    this.toggleBtn.classList.toggle('active', this.open);
    if (this.open) {
      void this.refresh(true);
      this.timer = setInterval(() => void this.refresh(false), REFRESH_MS);
      if (this.tab === 'maps') this.startMapTimer();
    } else {
      if (this.timer) clearInterval(this.timer);
      this.timer = null;
      this.stopMapTimer();
    }
  }

  close(): void {
    if (this.open) this.toggle();
  }

  dispose(): void {
    if (this.timer) clearInterval(this.timer);
    this.timer = null;
    this.stopMapTimer();
    this.root.remove();
    this.win.remove();
  }

  showTab(tab: BotTab): void {
    this.tab = tab;
    this.markTab();
    if (tab === 'maps') this.startMapTimer();
    else this.stopMapTimer();
    if (this.stats) this.render(this.stats);
  }

  /** Shows a map on the 地图 tab (also used by tests and e2e). */
  selectMap(map: string): void {
    this.selectedMap = map;
    this.mapData = null;
    if (this.stats) this.render(this.stats);
    void this.refreshMap();
  }

  /** Switches the dungeon/region subtab inside the 地图 tab. */
  selectMapGroup(group: MapGroupId): void {
    this.mapGroup = group;
    const maps = this.stats?.maps ?? [];
    const filtered = this.filteredMaps(maps, group);
    if (filtered.length > 0 && !filtered.some((m) => m.map === this.selectedMap)) {
      this.selectedMap = filtered[0].map;
      this.mapData = null;
      void this.refreshMap();
    }
    if (this.stats) this.render(this.stats);
  }

  private filteredMaps(maps: readonly BotMapRow[], group: MapGroupId): BotMapRow[] {
    if (group === 'all') return [...maps];
    const list = maps.filter((m) => mapGroupOf(m.map) === group);
    if (group === 'world' || group === 'other') return list.sort((a, b) => b.count - a.count);
    return list.sort((a, b) => compareFloorId(a.map, b.map));
  }

  private markTab(): void {
    for (const [id, b] of this.tabBtns) b.classList.toggle('active', id === this.tab);
  }

  private startMapTimer(): void {
    if (this.mapTimer || !this.open) return;
    this.mapTimer = setInterval(() => void this.refreshMap(), MAP_REFRESH_MS);
    void this.refreshMap();
  }

  private stopMapTimer(): void {
    if (this.mapTimer) clearInterval(this.mapTimer);
    this.mapTimer = null;
  }

  private async refresh(fillInput: boolean): Promise<void> {
    try {
      const hero = this.playerName();
      const r = await this.fetchFn(hero ? `/api/bots?by=${encodeURIComponent(hero)}` : '/api/bots');
      const s = (await r.json()) as BotStatsView;
      if (fillInput && s.target !== undefined) this.input.value = String(s.target);
      this.render(s);
    } catch {
      this.msg.textContent = '无法读取机器人数据';
    }
  }

  private async refreshMap(): Promise<void> {
    if (this.tab !== 'maps' || this.selectedMap === '') return;
    const map = this.selectedMap;
    try {
      const r = await this.fetchFn(`/api/bots/map?map=${encodeURIComponent(map)}`);
      const d = (await r.json()) as BotMapView;
      if (map !== this.selectedMap) return;
      this.mapData = d;
      this.drawMap();
    } catch {
      // The next tick tries again.
    }
  }

  private async setTarget(n: number): Promise<void> {
    if (!Number.isFinite(n) || n < 0) {
      this.msg.textContent = '请输入 0 以上的数字';
      return;
    }
    try {
      const r = await this.fetchFn('/api/bots/target', {
        method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ target: Math.floor(n) }),
      });
      const j = (await r.json()) as { target?: number; error?: string };
      this.msg.textContent = j.error ?? '';
      if (j.target !== undefined) this.input.value = String(j.target);
      await this.refresh(false);
    } catch {
      this.msg.textContent = '设定失败';
    }
  }

  /** 【触发怪物攻城】: the server starts the siege or says why not (a siege is counting down, running or ending). */
  private async startSiege(): Promise<void> {
    try {
      const r = await this.fetchFn('/api/siege/monster/start', {
        method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ by: this.playerName() }),
      });
      const j = (await r.json()) as { message?: string; error?: string };
      this.msg.textContent = j.error ?? j.message ?? '';
      await this.refresh(false);
    } catch {
      this.msg.textContent = '触发失败';
    }
  }

  /** Builds the view of the current tab (also used by tests). */
  render(s: BotStatsView): void {
    this.stats = s;
    // Keep the scroll position of the tab across the 2 s refresh.
    const scroll = this.content.scrollTop;
    const listScroll = this.content.querySelector('.mir-bot-maplist')?.scrollTop ?? 0;
    this.content.replaceChildren();
    if (!s.enabled) {
      this.content.textContent = '服务器没有开启机器人 (MIR2_BOTS=0)';
      return;
    }
    switch (this.tab) {
      case 'overview':
        this.renderOverview(s);
        break;
      case 'maps':
        this.renderMaps(s);
        break;
      case 'stats':
        this.renderStats(s);
        break;
      case 'guilds':
        this.renderGuilds(s);
        break;
      case 'market':
        this.renderMarket(s);
        break;
      case 'dungeon':
        this.renderDungeon(s);
        break;
      case 'rare':
        this.renderRare(s);
        break;
      case 'top':
        this.renderTop(s);
        break;
    }
    this.content.scrollTop = scroll;
    const list = this.content.querySelector('.mir-bot-maplist');
    if (list) list.scrollTop = listScroll;
  }

  private renderOverview(s: BotStatsView): void {
    const sum = div('mir-bot-sum', `在线 ${s.online ?? 0} / 目标 ${s.target ?? 0}　存档 ${s.total ?? 0}　死亡 ${s.dead ?? 0}　玩家 ${s.humans ?? 0}`);
    const set = div('mir-bot-set');
    const apply = document.createElement('button');
    apply.type = 'button';
    apply.textContent = '设定';
    apply.addEventListener('click', () => void this.setTarget(Number(this.input.value)));
    set.append(span('在线数量'), this.input, apply);
    const siege = div('mir-bot-set');
    const start = document.createElement('button');
    start.type = 'button';
    start.textContent = '触发怪物攻城';
    start.title = `3 分钟后怪物进攻${s.monsterSiege?.towns ?? '各大主城'}（任何玩家都可以触发）`;
    start.disabled = (s.monsterSiege?.state ?? 'idle') !== 'idle';
    start.addEventListener('click', () => void this.startSiege());
    siege.append(start, span(siegeStatusText(s.monsterSiege)));
    const tick = div('mir-bot-label', `服务器每帧 ${s.tickMs ?? 0} ms (最高 ${s.tickPeakMs ?? 0} ms) · 思考延迟 ${s.thinkLagMs ?? 0} ms`);
    const exp = div('mir-bot-label', `打怪经验 ${fmtExp(s.expHr ?? 0)}/时 (机器人 ${fmtExp(s.botExpHr ?? 0)}/时，近 10 分钟) · 近 5 分钟杀怪 ${fmt(s.kills5m ?? 0)} · 金币升级 ${fmt(s.goldLevels?.count ?? 0)} 次 (花 ${fmtExp(s.goldLevels?.gold ?? 0)} 金币)`);
    const cols = div('mir-bot-cols');
    const online = s.online ?? 0;
    const bar = (n: number): string => `${n}`;
    cols.append(
      section('状态', table(['状态', '数量', ''], Object.entries(s.modes ?? {}).map(([k, v]) => [MODE_NAMES[k] ?? k, bar(v), barCell(v, online)]))),
      section('职业', table(['职业', '数量', ''], (s.jobs ?? []).map((n, j) => [JOB_NAMES[j] ?? String(j), String(n), barCell(n, online)]))),
      section('等级', table(['等级', '数量', ''], (s.levels ?? []).map((l) => [`${l.range} 级`, String(l.count), barCell(l.count, online)]))),
      section('性格', table(['性格', '数量'], (s.personalities ?? []).map((x) => [x.label, String(x.count)]))),
    );
    this.content.append(sum, set, siege, this.msg, tick, exp, cols);
  }

  private renderMaps(s: BotStatsView): void {
    const allMaps = s.maps ?? [];
    const groupTotals = new Map<MapGroupId, number>([['all', 0]]);
    for (const m of allMaps) {
      groupTotals.set('all', (groupTotals.get('all') ?? 0) + m.count);
      const gid = mapGroupOf(m.map);
      groupTotals.set(gid, (groupTotals.get(gid) ?? 0) + m.count);
    }
    const maps = this.filteredMaps(allMaps, this.mapGroup);
    if (maps.length > 0 && (this.selectedMap === '' || !allMaps.some((m) => m.map === this.selectedMap))) {
      this.selectedMap = maps[0].map;
      void this.refreshMap();
    }

    const shell = div('mir-bot-maps-shell');
    const subtabs = div('mir-bot-subtabs');
    for (const [gid, label] of MAP_GROUPS) {
      const cnt = groupTotals.get(gid) ?? 0;
      if (gid === 'other' && cnt === 0 && this.mapGroup !== 'other') continue;
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.group = gid;
      btn.className = 'mir-bot-subtab' + (gid === this.mapGroup ? ' active' : '') + (cnt === 0 ? ' empty' : '');
      const nameSpan = span(label);
      const cntSpan = document.createElement('span');
      cntSpan.className = 'cnt';
      cntSpan.textContent = String(cnt);
      btn.append(nameSpan, cntSpan);
      btn.addEventListener('click', () => this.selectMapGroup(gid));
      subtabs.appendChild(btn);
    }

    const wrap = div('mir-bot-maps');
    const list = div('mir-bot-maplist');
    let sumCount = 0;
    let sumFarm = 0;
    let sumWalk = 0;
    let sumBack = 0;
    let sumIdle = 0;
    let sumExp = 0;
    let sumKills = 0;
    for (const m of maps) {
      sumExp += m.expHr ?? 0;
      sumKills += m.kills5m ?? 0;
      sumCount += m.count;
      sumFarm += m.farm ?? 0;
      sumWalk += m.walk ?? 0;
      sumBack += m.back ?? 0;
      sumIdle += m.idle ?? 0;
    }
    const groupLabel = MAP_GROUPS.find(([id]) => id === this.mapGroup)?.[1] ?? '全部';
    const sumBar = div('mir-bot-mapsum');
    const addMetric = (text: string, cls = ''): void => {
      const sp = document.createElement('span');
      if (cls) sp.className = cls;
      sp.textContent = text;
      sumBar.appendChild(sp);
    };
    addMetric(`${groupLabel}: ${maps.length} 层 · 共 ${sumCount} 人`);
    addMetric(`刷怪 ${sumFarm}`, 'c-farm');
    addMetric(`赶路 ${sumWalk}`, 'c-walk');
    addMetric(`回城 ${sumBack}`, 'c-back');
    addMetric(`其他 ${sumIdle}`, 'c-idle');
    addMetric(`经验 ${fmtExp(sumExp)}/时`);
    addMetric(`5分钟杀怪 ${fmt(sumKills)}`);

    const t = table(['楼层', '总', '刷', '行', '回', '呆', '均级', '经验/时', '5分杀', '格', '人密', '怪', '怪密', '怪级'], []);
    t.title = '经验/时: 近 10 分钟打怪经验 · 5分杀: 近 5 分钟杀怪数 · 格: 可到达格子 · 人密/怪密: 每千格人数/怪数 · 怪级: 活怪平均等级 (最高)';
    for (const m of maps) {
      const tr = document.createElement('tr');
      tr.className = m.map === this.selectedMap ? 'pick sel' : 'pick';
      tr.dataset.map = m.map;
      tr.addEventListener('click', () => this.selectMap(m.map));
      const tdName = document.createElement('td');
      tdName.textContent = m.title;
      const code = document.createElement('span');
      code.className = 'mir-bot-code';
      code.textContent = m.map;
      tdName.appendChild(code);
      tr.appendChild(tdName);
      const cols: [number | string, string][] = [
        [m.count, 'n'],
        [m.farm ?? 0, 'n c-farm'],
        [m.walk ?? 0, 'n c-walk'],
        [m.back ?? 0, 'n c-back'],
        [m.idle ?? 0, 'n c-idle'],
        [m.count ? m.avgLevel ?? '' : '', 'n'],
        [fmtExp(m.expHr ?? 0), 'n'],
        [m.kills5m ?? 0, 'n'],
        [m.cells ?? 0, 'n'],
        [m.botDensity ?? 0, 'n'],
        [m.mons ?? 0, 'n'],
        [m.monDensity ?? 0, 'n'],
        [m.mons ? `${m.monLevel ?? 0} (${m.monLevelMax ?? 0})` : '', 'n'],
      ];
      for (const [val, cls] of cols) {
        const td = document.createElement('td');
        td.className = cls;
        td.textContent = String(val);
        tr.appendChild(td);
      }
      t.appendChild(tr);
    }
    if (maps.length === 0) {
      list.append(sumBar, div('mir-bot-label', '该区域当前没有机器人'));
    } else {
      list.append(sumBar, t);
    }

    const view = div('mir-bot-mapview');
    const sel = allMaps.find((m) => m.map === this.selectedMap);
    const liveTotal = this.mapData?.bots.length ?? sel?.count ?? 0;
    const headText = sel
      ? `${sel.title} (${sel.map})　共 ${liveTotal} 人　刷怪 ${sel.farm ?? 0} · 赶路 ${sel.walk ?? 0} · 回城 ${sel.back ?? 0} · 其他 ${sel.idle ?? 0}`
      : '选择一张地图';
    const head = div('mir-bot-maphead', headText);
    const hover = div('mir-bot-label', this.hoverText || '红 战士　蓝 法师　绿 道士　(鼠标指向看名字)');
    hover.dataset.role = 'hover';
    const canvas = document.createElement('canvas');
    canvas.addEventListener('mousemove', (e) => this.hoverAt(canvas, e));
    this.mapCanvas = canvas;
    view.append(head, canvas, hover);
    wrap.append(list, view);
    shell.append(subtabs, wrap);
    this.content.style.overflow = 'hidden';
    this.content.append(shell);
    if (sel) void this.loadMapImage(sel.mini ?? 0);
    this.drawMap();
  }

  /** The minimap picture of the selected map (the mmap library; null when the map has none). */
  private async loadMapImage(mini: number): Promise<void> {
    if (this.mapImage?.mini === mini || !this.loader) return;
    if (mini <= 0) {
      this.mapImage = null;
      return;
    }
    const f = await this.loader.frame(MMAP_LIB, mini - 1);
    const image = f?.texture.source.resource as CanvasImageSource | undefined;
    if (!f || !image) return;
    const fr = f.texture.frame;
    this.mapImage = { image, sx: fr.x, sy: fr.y, w: fr.width, h: fr.height, mini };
    this.drawMap();
  }

  /** Where map cell (x, y) is on the canvas, and the scale (fit the map into the canvas). */
  private mapLayout(c: HTMLCanvasElement): { scale: number; ox: number; oy: number; pw: number; ph: number } | null {
    const d = this.mapData;
    const pw = this.mapImage?.w ?? (d ? d.width * MMAP_PX_X : 0);
    const ph = this.mapImage?.h ?? (d ? d.height : 0);
    if (pw <= 0 || ph <= 0) return null;
    const scale = Math.min(c.width / pw, c.height / ph);
    return { scale, ox: (c.width - pw * scale) / 2, oy: (c.height - ph * scale) / 2, pw, ph };
  }

  private drawMap(): void {
    const c = this.mapCanvas;
    if (!c || !c.isConnected) return;
    const w = Math.max(1, Math.floor(c.clientWidth));
    const h = Math.max(1, Math.floor(c.clientHeight));
    if (c.width !== w || c.height !== h) {
      c.width = w;
      c.height = h;
    }
    const g = c.getContext('2d');
    if (!g) return;
    g.fillStyle = '#000';
    g.fillRect(0, 0, c.width, c.height);
    const L = this.mapLayout(c);
    if (!L) return;
    const img = this.mapImage;
    if (img) {
      g.imageSmoothingEnabled = true;
      g.drawImage(img.image, img.sx, img.sy, img.w, img.h, L.ox, L.oy, L.pw * L.scale, L.ph * L.scale);
    } else {
      g.strokeStyle = 'rgba(255,255,255,0.3)';
      g.strokeRect(L.ox, L.oy, L.pw * L.scale, L.ph * L.scale);
    }
    const r = Math.max(2, Math.min(4, L.scale * 2));
    for (const [x, y, , job] of this.mapData?.bots ?? []) {
      g.fillStyle = JOB_COLORS[job] ?? '#fff';
      g.beginPath();
      g.arc(L.ox + x * MMAP_PX_X * L.scale, L.oy + y * L.scale, r, 0, Math.PI * 2);
      g.fill();
    }
  }

  private hoverAt(c: HTMLCanvasElement, e: MouseEvent): void {
    const L = this.mapLayout(c);
    if (!L) return;
    const rect = c.getBoundingClientRect();
    const mx = ((e.clientX - rect.left) * c.width) / rect.width;
    const my = ((e.clientY - rect.top) * c.height) / rect.height;
    const bots = this.mapData?.bots ?? [];
    let best: BotMapView['bots'][number] | null = null;
    let bestD = 8 * 8;
    for (const b of bots) {
      const dx = L.ox + b[0] * MMAP_PX_X * L.scale - mx;
      const dy = L.oy + b[1] * L.scale - my;
      if (dx * dx + dy * dy < bestD) {
        bestD = dx * dx + dy * dy;
        best = b;
      }
    }
    if (best) {
      const sameCell = bots.filter((b) => b[0] === best![0] && b[1] === best![1]).length;
      const modeName = best[6] ? (MODE_NAMES[best[6]] ?? best[6]) : '';
      const extra = sameCell > 1 ? `　(+${sameCell - 1} 人同格)` : '';
      this.hoverText = `${best[5]}　Lv${best[2]} ${JOB_NAMES[best[3]] ?? ''} ${modeName}　(${best[0]}, ${best[1]})${extra}`;
    } else {
      this.hoverText = '';
    }
    const el = this.content.querySelector<HTMLElement>('[data-role="hover"]');
    if (el) el.textContent = this.hoverText || '红 战士　蓝 法师　绿 道士　(鼠标指向看名字)';
  }

  private renderStats(s: BotStatsView): void {
    this.content.style.overflow = 'auto';
    const a = s.agg;
    if (a) {
      const rows: [string, Summary][] = [['等级', a.level], ['金币', a.gold], ['每小时金币 (净)', a.goldPerHour], ['每小时升级', a.levelsPerHour]];
      this.content.append(
        section('全部在线机器人', table(['', '平均', 'P10', 'P50', 'P90', '最高', '样本'], rows.map(([k, v]) => [k, fmt(v.mean), fmt(v.p10), fmt(v.p50), fmt(v.p90), fmt(v.max), String(v.n)]))),
        div('mir-bot-label', '每小时的数字只算在线 5 分钟以上的机器人 (从上线算起，金币是净收入：打怪卖货减去买药买装备)'),
      );
    }
    if (s.byJob) {
      this.content.append(section('按职业', table(['职业', '数量', '平均等级', '平均金币', '每小时金币'],
        s.byJob.map((j) => [JOB_NAMES[j.job] ?? String(j.job), String(j.count), String(j.level), fmt(j.gold), fmt(j.goldPerHour)]))));
    }
    const online = s.online ?? 0;
    this.content.append(section('等级分布', table(['等级', '数量', ''], (s.levels ?? []).map((l) => [`${l.range} 级`, String(l.count), barCell(l.count, online)]))));
  }

  private renderGuilds(s: BotStatsView): void {
    this.content.style.overflow = 'auto';
    const c = s.castle;
    if (c) {
      const war = c.underWar ? `　攻城中: ${c.fighting.join('、') || '-'}` : '';
      const next = c.signups.length > 0 ? `　申请: ${c.signups.map((x) => `${x.guild} (${x.date})`).join('、')}` : '';
      this.content.append(div('mir-bot-sum', `沙巴克城主: ${c.owner || '无'}${war}${next}`));
    }
    const guilds = s.guilds ?? [];
    this.content.append(section(`行会 (${guilds.length})`, table(['行会', '掌门', '成员', '在线机器人', '战争'],
      guilds.map((g) => [g.name, g.chief, String(g.members), String(g.bots), g.wars.join('、')]))));
  }

  private renderRare(s: BotStatsView): void {
    this.content.style.overflow = 'auto';
    const rows = s.rare ?? [];
    const all = rows.reduce((n, r) => n + r.total, 0);
    this.content.append(div('mir-bot-sum', `全服稀有物品 ${fmt(all)} 件 (${rows.length} 种)　在线角色的身上、包裹、仓库和地上，每 30 秒统计一次`));
    for (const [kind, label] of RARE_KINDS) {
      const list = rows.filter((r) => r.kind === kind);
      const n = list.reduce((x, r) => x + r.total, 0);
      this.content.append(section(`${label}　${list.length} 种 · ${fmt(n)} 件`, list.length === 0
        ? div('mir-bot-code', '没有')
        : table(['名字', '总数', '身上', '包裹', '仓库', '地上'],
          list.map((r) => [r.name, fmt(r.total), fmt(r.worn), fmt(r.bag), fmt(r.storage), fmt(r.ground)]))));
    }
  }

  /** Re-renders the 刷怪 tab when the server updates auto-hunt state (e.g. death or escape). */
  syncAutoHunt(): void {
    if (this.open && this.tab === 'dungeon' && this.stats) this.render(this.stats);
  }

  /** 刷怪: the 【刷新本层怪物】 button, 自动喝药, and 自动挂机 controls. */
  private renderDungeon(s: BotStatsView): void {
    const h = s.hero ?? null;
    const sum = div('mir-bot-sum', heroFloorText(h));
    const row = div('mir-bot-set');
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = '刷新本层怪物';
    btn.title = '把你所在地下城层的所有怪物刷新到满（活着的怪物不变）';
    btn.disabled = !h?.dungeon;
    btn.addEventListener('click', () => void this.refreshFloor());
    row.append(btn, span(h?.dungeon ? '每个刷怪点立刻补满，不用等刷新时间' : '只有站在地下城层里才能使用'));
    this.content.append(sum, row, this.msg);
    if (this.autoPotion) {
      this.content.append(
        this.potionRow('自动喝红　HP 低于', 'hp'),
        this.potionRow('自动喝蓝　MP 低于', 'mp'),
        div('mir-bot-label', '从背包里喝药，没有散药时解开药包。HP 低于设定值一半时优先喝太阳水。禁药地图不喝。'),
      );
    }
    if (this.autoHunt) {
      const cur = this.autoHunt.get();
      const huntRow = div('mir-bot-set');
      huntRow.append(span('自动挂机'));
      for (const on of [false, true]) {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = on ? '开' : '关';
        if (cur.enabled === on) b.className = 'on';
        b.addEventListener('click', () => {
          this.autoHunt!.set({ ...this.autoHunt!.get(), enabled: on });
          if (this.stats) this.render(this.stats);
        });
        huntRow.append(b);
      }
      const escRow = div('mir-bot-set');
      escRow.append(span('低血逃脱　HP 低于'));
      for (const v of AUTO_HUNT_ESCAPE_STEPS) {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = v === 0 ? '关' : `${v}%`;
        if (cur.escapeHp === v) b.className = 'on';
        b.addEventListener('click', () => {
          this.autoHunt!.set({ ...this.autoHunt!.get(), escapeHp: v });
          if (this.stats) this.render(this.stats);
        });
        escRow.append(b);
      }
      this.content.append(
        huntRow,
        escRow,
        div('mir-bot-label', '在当前地图全图自动打怪（不进传送门），只拾取金币和市场价≥100万的极品装备，不自动卖物品。手动操作会短暂接管后自动恢复；死亡或触发低血逃脱（随机传送石/地牢逃脱卷）时停止挂机。'),
      );
    }
  }

  /** One 自动喝药 line: 关 or a share; the chosen one is lit. */
  private potionRow(label: string, key: keyof AutoPotionSetting): HTMLElement {
    const row = div('mir-bot-set');
    row.append(span(label));
    const chosen = this.autoPotion!.get()[key];
    for (const v of AUTO_POTION_STEPS) {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = v === 0 ? '关' : `${v}%`;
      if (v === chosen) b.className = 'on';
      b.addEventListener('click', () => {
        this.autoPotion!.set({ ...this.autoPotion!.get(), [key]: v });
        if (this.stats) this.render(this.stats);
      });
      row.append(b);
    }
    return row;
  }

  /** 【刷新本层怪物】: the server fills the monster lines of the map the hero stands on, or says why not. */
  private async refreshFloor(): Promise<void> {
    try {
      const r = await this.fetchFn('/api/dungeon/refresh', {
        method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ by: this.playerName() }),
      });
      const j = (await r.json()) as { message?: string; error?: string };
      this.msg.textContent = j.error ?? j.message ?? '';
      await this.refresh(false);
    } catch {
      this.msg.textContent = '刷新失败';
    }
  }

  private renderMarket(s: BotStatsView): void {
    this.content.style.overflow = 'auto';
    const m = s.market;
    if (!m) {
      this.content.append(div('mir-bot-code', '没有市场数据'));
      return;
    }
    this.content.append(div('mir-bot-sum',
      `寄售中 ${fmt(m.listings[0] ?? 0)} 件 (机器人 ${fmt(m.botListings)} 件)　近 1 小时成交 ${fmt(m.sales1h)} 笔，共 ${fmtExp(m.gold1h)} 金币`));
    this.content.append(section('各类寄售数量', table(MARKET_GROUPS.slice(1), [m.listings.slice(1).map((n) => fmt(n))])));
    const who = (name: string, bot: boolean): string => (bot ? name : `${name} (玩家)`);
    this.content.append(section('最近成交', m.recent.length === 0
      ? div('mir-bot-code', '还没有成交')
      : table(['时间', '物品', '价格', '卖家', '买家'], m.recent.map((x) => [
        new Date(x.at).toLocaleTimeString(), x.name, fmt(x.price), who(x.seller, x.sellerBot), who(x.buyer, x.buyerBot),
      ]))));
  }

  private renderTop(s: BotStatsView): void {
    this.content.style.overflow = 'auto';
    this.content.append(section('等级最高', table(['名字', '等级', '职业', '性格', '行会', '地图', '状态', '金币'],
      (s.top ?? []).map((t) => [t.name, String(t.level), JOB_NAMES[t.job ?? -1] ?? '', t.personality ?? '', t.guild ?? '', t.title, MODE_NAMES[t.mode] ?? t.mode, fmt(t.gold)]))));
  }
}

function div(className: string, text = ''): HTMLDivElement {
  const d = document.createElement('div');
  d.className = className;
  if (text) d.textContent = text;
  return d;
}

function span(text: string): HTMLSpanElement {
  const s = document.createElement('span');
  s.textContent = text;
  return s;
}

function section(title: string, body: HTMLElement): HTMLDivElement {
  const d = document.createElement('div');
  d.append(div('mir-bot-label', title), body);
  return d;
}

/** A bar cell marker: the text '#bar:n:total' becomes a bar (table() draws it). */
function barCell(n: number, total: number): string {
  return `#bar:${n}:${total}`;
}

function row(cells: string[]): HTMLTableRowElement {
  const tr = document.createElement('tr');
  cells.forEach((cell, i) => {
    const td = document.createElement('td');
    const bar = /^#bar:(\d+):(\d+)$/.exec(cell);
    if (bar) {
      const b = document.createElement('span');
      b.className = 'mir-bot-bar';
      b.style.width = `${Math.round((Number(bar[1]) / Math.max(1, Number(bar[2]))) * 160)}px`;
      td.appendChild(b);
    } else {
      td.textContent = cell;
      if (i > 0 && /^-?[\d,.]+$/.test(cell)) td.className = 'n';
    }
    tr.appendChild(td);
  });
  return tr;
}

function table(head: string[], rows: string[][]): HTMLTableElement {
  const t = document.createElement('table');
  const tr = document.createElement('tr');
  head.forEach((h, i) => {
    const th = document.createElement('th');
    th.textContent = h;
    if (i > 0 && h !== '') th.className = 'n';
    tr.appendChild(th);
  });
  t.appendChild(tr);
  for (const r of rows) t.appendChild(row(r));
  return t;
}
