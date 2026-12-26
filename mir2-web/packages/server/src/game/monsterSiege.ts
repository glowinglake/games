// Not Delphi: the 怪物攻城 (monster siege) event (user request 2026-11-28). Any player starts it from the bot panel.
// State machine: idle -> countdown -> active (a wave every waveIntervalMs) -> cleanup (grace time) -> idle. A start
// in any other state than idle is refused with a message. The world gives a host that spawns, removes and announces;
// the tests give a fake one. Tuning: monsterSiegeConfig.ts.
import { SIEGE_TIERS, type MonsterSiegeConfig, type SiegeTier, type SiegeTownConfig } from './monsterSiegeConfig';

export type MonsterSiegeState = 'idle' | 'countdown' | 'active' | 'cleanup';

/** What the event needs of a monster (World gives Monster; tests give plain objects). */
export interface SiegeMob {
  readonly death: boolean;
  readonly ghost: boolean;
  isSiegeMonster: boolean;
  siegeTown: string | null;
}

export interface SiegeSpawnOrder {
  name: string;
  tier: SiegeTier;
  town: SiegeTownConfig;
  x: number;
  y: number;
  r: number;
  /** HP multiplier of this wave. */
  hpScale: number;
  dropLoot: boolean;
}

export interface MonsterSiegeHost<M extends SiegeMob> {
  broadcast(text: string): void;
  /** A monster near (x, y) (within r) with the siege mark set, HP scaled and woken; null when no cell is free. */
  spawn(order: SiegeSpawnOrder, now: number): M | null;
  /** Takes a monster (alive or a corpse) off the map. */
  remove(m: M, now: number): void;
  random(n: number): number;
}

export interface MonsterSiegeStatus {
  state: MonsterSiegeState;
  /** Time left in this state (0 when idle). */
  msLeft: number;
  /** Waves spawned so far, and all the waves. */
  wave: number;
  waves: number;
  alive: number;
  spawned: number;
  killed: number;
  startedBy: string | null;
  /** The towns under attack, e.g. 比奇城、盟重土城、苍月岛和白日门 (the panel button tooltip). */
  towns: string;
}

const PREFIX = '[怪物攻城]';
const PRUNE_MS = 1000;

export class MonsterSiege<M extends SiegeMob = SiegeMob> {
  private stateNow: MonsterSiegeState = 'idle';
  private startedBy: string | null = null;
  /** End of the current state (game time). */
  private stateEnd = 0;
  private nextWaveAt = 0;
  private waveNo = 0;
  private spawned = 0;
  private killed = 0;
  private warnsLeft: number[] = [];
  private pruneAt = 0;
  private readonly alive = new Map<string, Set<M>>();
  /** BotManager listens: called when a start is accepted. */
  readonly onStart: Array<(now: number) => void> = [];
  readonly waves: number;
  private readonly towns: string;

  constructor(
    readonly cfg: MonsterSiegeConfig,
    private readonly tiers: Readonly<Record<SiegeTier, readonly string[]>>,
    private readonly host: MonsterSiegeHost<M>,
  ) {
    this.waves = Math.max(1, Math.floor(cfg.activeMs / cfg.waveIntervalMs));
    for (const t of cfg.towns) this.alive.set(t.key, new Set());
    // 比奇城、盟重土城、苍月岛和白日门 (the last one after 和).
    const titles = cfg.towns.map((t) => t.title);
    this.towns = titles.length > 1 ? `${titles.slice(0, -1).join('、')}和${titles[titles.length - 1]}` : (titles[0] ?? '');
  }

  get state(): MonsterSiegeState {
    return this.stateNow;
  }

  /** True from the start until the cleanup is done. */
  running(): boolean {
    return this.stateNow !== 'idle';
  }

  /** True while monsters attack (active or cleanup). */
  fighting(): boolean {
    return this.stateNow === 'active' || this.stateNow === 'cleanup';
  }

  /** The live siege monsters of a town (dead ones leave within a second). */
  aliveIn(town: string): ReadonlySet<M> {
    return this.alive.get(town) ?? new Set();
  }

  aliveCount(): number {
    let n = 0;
    for (const s of this.alive.values()) n += s.size;
    return n;
  }

  /** A monster the event did not spawn itself (a 祖玛教主 child) joins its town's set. */
  adopt(m: M, town: string): void {
    const set = this.alive.get(town);
    if (!set || !this.running()) return;
    m.isSiegeMonster = true;
    m.siegeTown = town;
    set.add(m);
  }

  start(by: string, now: number): { ok: boolean; message: string } {
    const sec = Math.ceil(Math.max(0, this.stateEnd - now) / 1000);
    if (this.stateNow === 'countdown') return { ok: false, message: `怪物攻城已经触发，${sec} 秒后开始。` };
    if (this.stateNow === 'active') return { ok: false, message: `怪物攻城正在进行中，还剩 ${sec} 秒。` };
    if (this.stateNow === 'cleanup') return { ok: false, message: `怪物攻城正在收尾，${sec} 秒后可以再次触发。` };
    this.stateNow = 'countdown';
    this.startedBy = by;
    this.stateEnd = now + this.cfg.countdownMs;
    this.waveNo = 0;
    this.spawned = 0;
    this.killed = 0;
    this.warnsLeft = this.cfg.warnBeforeStartMs.filter((ms) => ms < this.cfg.countdownMs).sort((a, b) => b - a);
    const min = Math.round(this.cfg.countdownMs / 60_000);
    const when = min >= 1 ? `${min} 分钟后` : `${Math.round(this.cfg.countdownMs / 1000)} 秒后`;
    this.host.broadcast(`${PREFIX} ${by} 发动了怪物攻城！${when}怪物将进攻${this.towns}！`);
    for (const f of this.onStart) f(now);
    return { ok: true, message: `你发动了怪物攻城，${when}开始。` };
  }

  tick(now: number): void {
    if (this.stateNow === 'idle') return;
    if (now >= this.pruneAt) {
      this.pruneAt = now + PRUNE_MS;
      this.prune();
    }
    if (this.stateNow === 'countdown') {
      while (this.warnsLeft.length > 0 && now >= this.stateEnd - this.warnsLeft[0]) {
        const ms = this.warnsLeft.shift()!;
        const t = ms >= 60_000 ? `${Math.round(ms / 60_000)} 分钟后` : `${Math.round(ms / 1000)} 秒后`;
        this.host.broadcast(`${PREFIX} ${t}怪物将进攻${this.towns}！`);
      }
      if (now < this.stateEnd) return;
      this.stateNow = 'active';
      const at = this.stateEnd;
      this.stateEnd = at + this.cfg.activeMs;
      this.nextWaveAt = at;
      this.host.broadcast(`${PREFIX} 怪物开始进攻${this.towns}！`);
    }
    if (this.stateNow === 'active') {
      // The wave clock moves in fixed steps from the start, so a slow tick never skips a wave.
      while (this.waveNo < this.waves && now >= this.nextWaveAt) {
        this.spawnWave(now);
        this.nextWaveAt += this.cfg.waveIntervalMs;
      }
      if (now < this.stateEnd) return;
      this.stateNow = 'cleanup';
      this.stateEnd = this.stateEnd + this.cfg.cleanupGraceMs;
      this.prune();
      if (this.aliveCount() === 0) {
        this.finish(now, `${PREFIX} 怪物攻城结束！怪物已经全部被消灭。`);
        return;
      }
      this.host.broadcast(`${PREFIX} 怪物攻城结束！剩下的怪物将在 ${Math.round(this.cfg.cleanupGraceMs / 1000)} 秒后退去。`);
      return;
    }
    // cleanup
    if (this.aliveCount() === 0) {
      this.finish(now, `${PREFIX} 怪物已经全部被消灭。`);
    } else if (now >= this.stateEnd) {
      this.finish(now, `${PREFIX} 怪物已经退去。`);
    }
  }

  status(now: number): MonsterSiegeStatus {
    return {
      state: this.stateNow,
      msLeft: this.stateNow === 'idle' ? 0 : Math.max(0, this.stateEnd - now),
      wave: this.waveNo,
      waves: this.waves,
      alive: this.aliveCount(),
      spawned: this.spawned,
      killed: this.killed,
      startedBy: this.startedBy,
      towns: this.towns,
    };
  }

  /** Removes every siege monster that is left (alive or a corpse) and goes back to idle. */
  private finish(now: number, notice: string): void {
    for (const set of this.alive.values()) {
      for (const m of set) if (!m.ghost) this.host.remove(m, now);
      set.clear();
    }
    this.stateNow = 'idle';
    this.stateEnd = 0;
    this.host.broadcast(notice);
  }

  private prune(): void {
    for (const set of this.alive.values()) {
      for (const m of set) {
        if (m.death || m.ghost) {
          set.delete(m);
          if (m.death) this.killed++;
        }
      }
    }
  }

  private lerp(a: number, b: number): number {
    const t = this.waves <= 1 ? 1 : this.waveNo / (this.waves - 1);
    return a + (b - a) * t;
  }

  /** The tier mix of the wave being spawned (the weights move linearly from the first to the last wave). */
  tierWeights(): number[] {
    return SIEGE_TIERS.map((_, i) => this.lerp(this.cfg.tierWeightsFirst[i], this.cfg.tierWeightsLast[i]));
  }

  private rollTier(weights: readonly number[]): SiegeTier {
    const usable = SIEGE_TIERS.map((t, i) => (this.tiers[t].length > 0 ? weights[i] : 0));
    const sum = usable.reduce((a, b) => a + b, 0);
    if (sum <= 0) return 'elite';
    let roll = (this.host.random(1_000_000) / 1_000_000) * sum;
    for (let i = 0; i < SIEGE_TIERS.length; i++) {
      roll -= usable[i];
      if (roll < 0) return SIEGE_TIERS[i];
    }
    return SIEGE_TIERS[SIEGE_TIERS.length - 1];
  }

  /** Monsters per town for `count`: by share, the rest one by one to the towns with the biggest remainder. */
  private quotas(count: number): number[] {
    const towns = this.cfg.towns;
    const total = towns.reduce((a, t) => a + t.share, 0) || 1;
    const exact = towns.map((t) => (count * t.share) / total);
    const q = exact.map(Math.floor);
    let left = count - q.reduce((a, b) => a + b, 0);
    const order = exact.map((e, i) => ({ i, rem: e - Math.floor(e) })).sort((a, b) => b.rem - a.rem);
    for (let k = 0; left > 0; k = (k + 1) % order.length, left--) q[order[k].i]++;
    return q;
  }

  private spawnWave(now: number): void {
    const room = Math.max(0, this.cfg.maxAlive - this.aliveCount());
    const count = Math.min(this.cfg.monstersPerWave, room);
    const weights = this.tierWeights();
    const hpScale = this.lerp(this.cfg.hpScaleFirst, this.cfg.hpScaleLast);
    const q = this.quotas(count);
    this.cfg.towns.forEach((town, ti) => {
      const set = this.alive.get(town.key)!;
      const spawnWeight = town.spawns.reduce((a, s) => a + s.weight, 0);
      for (let n = 0; n < q[ti] && town.spawns.length > 0; n++) {
        const tier = this.rollTier(weights);
        const names = this.tiers[tier];
        if (names.length === 0) continue;
        const name = names[this.host.random(names.length)];
        let roll = this.host.random(Math.max(1, spawnWeight));
        let at = town.spawns[0];
        for (const s of town.spawns) {
          roll -= s.weight;
          if (roll < 0) {
            at = s;
            break;
          }
        }
        const m = this.host.spawn({ name, tier, town, x: at.x, y: at.y, r: at.r, hpScale, dropLoot: this.cfg.dropLoot }, now);
        if (!m) continue;
        m.isSiegeMonster = true;
        m.siegeTown = town.key;
        set.add(m);
        this.spawned++;
      }
    });
    this.waveNo++;
  }
}
