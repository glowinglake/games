// Web Audio sound manager ported from MirClient/SoundUtil.pas and Actor.pas:2236-2492.
// Loads `/assets/sounds/manifest.json` (sound id -> `<id>.ogg`), lazily creates/resumes `AudioContext` on `unlock()`,
// caches decoded `AudioBuffer`s by file URL, and records every valid triggered sound id in a 64-entry ring buffer
// regardless of whether `AudioContext` is running or unavailable (headless browsers / Node tests).
import {
  magicSound, monsterSound, S_FIREHIT, S_LONGHIT, S_MAN_DIE, S_MAN_STRUCK, S_RUN_GROUND_L, S_RUN_GROUND_R,
  S_SPACEMOVE_IN, S_SPACEMOVE_OUT, S_WALK_GROUND_L, S_WALK_GROUND_R, S_WIDEHIT, S_WOM_DIE, S_WOM_STRUCK,
  S_YEDO_MAN, S_YEDO_WOMAN, struckBodySound, weaponHitSound,
} from '@mir2/shared/assets/sounds';

export const MAX_RECENT_SOUNDS = 64;
export const DEFAULT_SOUNDS_BASE_URL = '/assets/sounds';

export type SoundManifest = Record<string, string>;

export type WarriorHitKind = 'powerHit' | 'longHit' | 'wideHit' | 'fireHit';

export interface AudioSourceLike {
  buffer: AudioBuffer | null;
  connect(destination: unknown): void;
  start(when?: number): void;
}

export interface AudioContextLike {
  readonly state: string;
  readonly destination: unknown;
  resume(): Promise<void>;
  decodeAudioData(audioData: ArrayBuffer): Promise<AudioBuffer>;
  createBufferSource(): AudioSourceLike;
}

export interface SoundManagerOptions {
  manifest?: SoundManifest;
  baseUrl?: string;
  createContext?: () => AudioContextLike | null;
  fetchFn?: typeof fetch;
}

function defaultCreateContext(): AudioContextLike | null {
  const g = globalThis as unknown as {
    AudioContext?: new () => AudioContextLike;
    webkitAudioContext?: new () => AudioContextLike;
  };
  const Ctor = g.AudioContext ?? g.webkitAudioContext;
  if (!Ctor) return null;
  try {
    return new Ctor();
  } catch {
    return null;
  }
}

export class SoundManager {
  enabled = true;
  private manifest: SoundManifest;
  private baseUrl: string;
  private readonly createContext: () => AudioContextLike | null;
  private readonly fetchFn: typeof fetch | undefined;
  private ctx: AudioContextLike | null = null;
  private readonly buffers = new Map<string, AudioBuffer>();
  private readonly inflight = new Map<string, Promise<AudioBuffer | null>>();
  private readonly recent: number[] = [];

  constructor(opts: SoundManagerOptions = {}) {
    this.manifest = opts.manifest ? { ...opts.manifest } : {};
    this.baseUrl = opts.baseUrl ?? DEFAULT_SOUNDS_BASE_URL;
    this.createContext = opts.createContext ?? defaultCreateContext;
    this.fetchFn = opts.fetchFn ?? (typeof globalThis.fetch === 'function' ? globalThis.fetch.bind(globalThis) : undefined);
  }

  /** Loads `${baseUrl}/manifest.json`. Fails silently if fetch is unavailable or fails. */
  async load(baseUrl = this.baseUrl): Promise<void> {
    this.baseUrl = baseUrl.replace(/\/+$/, '');
    if (!this.fetchFn) return;
    try {
      const res = await this.fetchFn(`${this.baseUrl}/manifest.json`);
      if (!res.ok) return;
      const data = (await res.json()) as unknown;
      if (data && typeof data === 'object' && !Array.isArray(data)) {
        const next: SoundManifest = {};
        for (const [k, v] of Object.entries(data as Record<string, unknown>)) {
          if (typeof v === 'string' && v.length > 0) next[k] = v;
        }
        this.manifest = next;
      }
    } catch {
      // Fail silently when offline or missing sound assets.
    }
  }

  setManifest(manifest: SoundManifest): void {
    this.manifest = { ...manifest };
  }

  has(id: number): boolean {
    const key = String(id);
    return Object.hasOwn(this.manifest, key) && this.manifest[key] !== '';
  }

  /** Lazily creates and resumes the Web Audio `AudioContext` on a user gesture. */
  async unlock(): Promise<void> {
    if (!this.ctx) {
      try {
        this.ctx = this.createContext();
      } catch {
        this.ctx = null;
      }
    }
    if (!this.ctx) return;
    if (this.ctx.state === 'suspended') {
      try {
        await this.ctx.resume();
      } catch {
        // Ignore browser autoplay rejection when called outside a gesture.
      }
    }
  }

  /**
   * Plays sound `id` when present in `manifest`. Always records valid `id`s into the 64-entry `recent` ring buffer
   * even when `AudioContext` is unavailable or suspended.
   */
  play(id: number): void {
    if (!Number.isFinite(id)) return;
    const key = String(id);
    if (!Object.hasOwn(this.manifest, key)) return;
    const file = this.manifest[key];
    if (!file) return;

    this.recent.push(id);
    if (this.recent.length > MAX_RECENT_SOUNDS) this.recent.shift();

    if (!this.enabled || !this.ctx || this.ctx.state !== 'running') return;

    const url = `${this.baseUrl}/${file}`;
    const cached = this.buffers.get(url);
    if (cached) {
      this.startBuffer(cached);
      return;
    }

    void this.loadBuffer(url).then((buf) => {
      if (buf && this.enabled && this.ctx && this.ctx.state === 'running') {
        this.startBuffer(buf);
      }
    });
  }

  recentSounds(): number[] {
    return [...this.recent];
  }

  clearRecent(): void {
    this.recent.length = 0;
  }

  // Convenience helpers built on @mir2/shared/assets/sounds (Actor.pas:2252-2490).

  /** Actor.pas:2299-2301: stage 0 = cast start (SM_SPELL), 1 = flight, 2 = explosion. */
  playMagic(magicId: number, stage: 0 | 1 | 2): void {
    if (magicId > 0) this.play(magicSound(magicId, stage));
  }

  playMagicCast(magicId: number): void {
    this.playMagic(magicId, 0);
  }

  playMagicFly(magicId: number): void {
    this.playMagic(magicId, 1);
  }

  playMagicExplosion(magicId: number): void {
    this.playMagic(magicId, 2);
  }

  /** Actor.pas:2325-2331: k = 0 appear, 1 normal, 2 attack, 3 weapon, 4 scream, 5 die, 6 die2. */
  playMonster(appearance: number, k: number): void {
    this.play(monsterSound(appearance, k));
  }

  /** SoundUtil.pas:36-39: ground footsteps for walk vs run, left vs right foot. */
  playFootstep(run: boolean, rightFoot: boolean): void {
    if (run) this.play(rightFoot ? S_RUN_GROUND_R : S_RUN_GROUND_L);
    else this.play(rightFoot ? S_WALK_GROUND_R : S_WALK_GROUND_L);
  }

  /** Actor.pas:2252-2262: human weapon swing sound by weaponLook (`weaponByte >> 1`). */
  playWeaponHit(weaponLook: number): void {
    this.play(weaponHitSound(weaponLook));
  }

  /** Actor.pas:2422-2448: warrior special swing = weapon swing + skill shout/slash. */
  playWarriorHit(kind: WarriorHitKind, weaponLook: number, sex = 0): void {
    this.play(weaponHitSound(weaponLook));
    switch (kind) {
      case 'powerHit':
        this.play(sex === 0 ? S_YEDO_MAN : S_YEDO_WOMAN);
        break;
      case 'longHit':
        this.play(S_LONGHIT);
        break;
      case 'wideHit':
        this.play(S_WIDEHIT);
        break;
      case 'fireHit':
        this.play(S_FIREHIT);
        break;
    }
  }

  /** Actor.pas:2268-2290, 2382-2387: human struck body/armour sound + male/female scream. */
  playHumanStruck(sex: number, hitterWeaponLook?: number, armour = false): void {
    if (hitterWeaponLook !== undefined) {
      this.play(struckBodySound(hitterWeaponLook, armour));
    }
    this.play(sex === 0 ? S_MAN_STRUCK : S_WOM_STRUCK);
  }

  /** Actor.pas:2329-2339, 2382-2387: monster struck body sound + monster scream (k = 4). */
  playMonsterStruck(appearance: number, hitterWeaponLook?: number): void {
    if (hitterWeaponLook !== undefined) {
      this.play(struckBodySound(hitterWeaponLook, false));
    }
    this.play(monsterSound(appearance, 4));
  }

  playHumanDie(sex: number): void {
    this.play(sex === 0 ? S_MAN_DIE : S_WOM_DIE);
  }

  playSpaceMove(out: boolean): void {
    this.play(out ? S_SPACEMOVE_OUT : S_SPACEMOVE_IN);
  }

  private startBuffer(buf: AudioBuffer): void {
    if (!this.ctx) return;
    try {
      const source = this.ctx.createBufferSource();
      source.buffer = buf;
      source.connect(this.ctx.destination);
      source.start(0);
    } catch {
      // Fail silently on Web Audio state errors.
    }
  }

  private loadBuffer(url: string): Promise<AudioBuffer | null> {
    const existing = this.inflight.get(url);
    if (existing) return existing;
    if (!this.fetchFn || !this.ctx) return Promise.resolve(null);
    const ctx = this.ctx;
    const p = this.fetchFn(url)
      .then(async (res) => {
        if (!res.ok) return null;
        const ab = await res.arrayBuffer();
        const decoded = await ctx.decodeAudioData(ab);
        this.buffers.set(url, decoded);
        return decoded;
      })
      .catch(() => null)
      .finally(() => {
        this.inflight.delete(url);
      });
    this.inflight.set(url, p);
    return p;
  }
}
