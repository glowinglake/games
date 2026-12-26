// A human actor: the HA frame table (Actor.pas:76-90), war mode after a hit/cast (DefaultMotion 2137-2147),
// ActSpell casting state and launch synchronisation (Actor.pas:2536-2625, 3377-3414, 3535-3656), warrior hit overlays
// (HitEffectBase, magiceff.pas:56-62, Actor.pas:3297-3336, 3913-3925), Magic Shield bubble overlays (3883-3896),
// and the body/hair/weapon layers of THumActor.DrawChr (Actor.pas:3721-3769).
import { bodyOffset, dressOf, hairOf, hairOffset, sexOfDress, weaponOf, weaponOffset } from '@mir2/shared/game/feature';
import { areaScale, CS_BUBBLE } from '@mir2/shared/game/magic';
import { BOT_STATE_CHARS } from '@mir2/shared/protocol/messages';
import { Actor, actionFrame, type ActorAction, type ActorMove } from './actor';
import { HA, type ActionFrames } from './frames';
import { weaponInFront } from './weaponOrder';

export {
  actionFrame,
  IDLE_DELAY_MS,
  IDLE_FRAME_MS,
  MOVE_FRAMES,
  MOVE_TICK_MS,
  RUSH_FRAMES,
  type ActorAction,
  type ActorMove,
  type ActorView,
} from './actor';

export const BODY_LIB = 'hum';
/** Shanda hair.wzl is an empty stub; hair2 (Legend of mirt) holds the hair art. */
export const HAIR_LIB = 'hair2';
export const WEAPON_LIB = 'weapon';
export const MAGIC_LIB = 'magic';
export const MAGIC2_LIB = 'magic2';

/** Turn plays the stand frames at HA.stand.ftime (Actor.pas:3168-3180). */
export const TURN_FRAME_MS = HA.stand.ftime;
/** DefaultMotion: war mode (HA.ActWarMode) lasts 4 s after a hit or spell (Actor.pas:2140-2144). */
export const WAR_MODE_MS = 4000;

/** DEFSPELLFRAME (Actor.pas:25) and Effect 26 Show HP 20-frame cast (Actor.pas:3372). */
export const DEF_SPELL_FRAMES = 10;
export const SHOW_HP_SPELL_FRAMES = 20;
/** MagicTimeOut (Actor.pas:3537-3545): 3000 ms for own actor, 2000 ms for others. */
export const SELF_SPELL_TIMEOUT_MS = 3000;
export const OTHER_SPELL_TIMEOUT_MS = 2000;

/** Magic Shield body overlays in magic.wil (Actor.pas:27-28, 3883-3895). */
export const MAG_BUBBLE_BASE = 3890;
export const MAG_BUBBLE_STRUCK_BASE = 3900;
export const BUBBLE_FRAME_MS = 150;
/** THumActor weapon break effect (Actor.pas:30-31 WPEFFECTBASE / MAXWPEFFECTFRAME, 3580-3587, 3951-3958). */
export const WP_EFFECT_BASE = 3750;
export const WP_EFFECT_FRAMES = 5;
export const WP_EFFECT_FRAME_MS = 120;

/**
 * EffectBase[Effect - 1] (magiceff.pas:46-81 / 65-96) for the 1.76 Effects 1..31.
 * Entries 5, 13, 23, 24, 25 are warrior skills with no cast animation.
 */
export const EFFECT_BASE: readonly number[] = [
  0, // 1 Fireball
  200, // 2 Healing
  400, // 3 Great Fireball
  600, // 4 Poisoning
  0, // 5 Slaying (warrior)
  900, // 6 Repulsion
  920, // 7 Hellfire
  940, // 8 Lightning Beam
  20, // 9 Thunderbolt (magic2)
  940, // 10 Soul Fireball
  940, // 11 Soul Shield
  940, // 12 Bless Armour
  0, // 13 Thrusting (warrior)
  1380, // 14 Trap Hexagon
  1500, // 15 Summon Skeleton
  1520, // 16 Hide
  940, // 17 Mass Hide
  1560, // 18 Taming
  1590, // 19 Teleport
  1620, // 20 Fire Wall
  1650, // 21 Fire Explosion
  1680, // 22 Thunder Storm
  0, // 23 Half Moon (warrior)
  0, // 24 Flaming Sword (warrior)
  0, // 25 Shoulder Dash (warrior)
  3960, // 26 Spiritual Revelation (Show HP)
  1790, // 27 Mass Healing
  0, // 28 Summon Shinsu (magic2)
  3880, // 29 Magic Shield
  3920, // 30 Turn Undead
  3840, // 31 Ice Storm
];

/** The Thunder Storm (地狱雷光) cast effect number: its art is drawn around the caster. */
const THUNDER_STORM_EFFECT = 22;

const NO_CAST_EFFECTS: ReadonlySet<number> = new Set([5, 13, 23, 24, 25]);

/** GetEffectBase (magiceff.pas:326-342): Effects 9 (Thunderbolt) and 28 (Summon Shinsu) use magic2; others use magic. */
export function effectLibrary(effect: number): 'magic' | 'magic2' {
  return effect === 9 || effect === 28 ? 'magic2' : 'magic';
}

/** HitEffectBase (magiceff.pas:56-62, Actor.pas:3305-3324): warrior melee overlays in magic.wil. */
export const HIT_EFFECT_BASE = {
  powerHit: 800,
  longHit: 1410,
  wideHit: 1700,
  fireHit: 3480,
} as const;

export interface ActorLayers {
  body: number;
  /** -1 = no hair. */
  hair: number;
  /** -1 = no weapon. */
  weapon: number;
  weaponInFront: boolean;
}

export interface SpellFireInfo {
  magicId: number;
  effectType: number;
  effect: number;
  startX: number;
  startY: number;
  targetX: number;
  targetY: number;
  targetId: number;
  /** Not Delphi: the area radius of a spell a player wizard cast bigger (SM_MAGICFIRE); the art is drawn larger. 0 = normal. */
  radius?: number;
}

export type SpellFireInput = Omit<SpellFireInfo, 'magicId' | 'startX' | 'startY'> & {
  magicId?: number;
  startX?: number;
  startY?: number;
};

export interface OverlayFrame {
  lib: 'magic' | 'magic2';
  index: number;
  /** Draw the frame this many times larger around the caster's cell (default 1). */
  scale?: number;
}

const MAX_LAUNCHED_QUEUE = 64;

function isHitAction(action: ActorMove['action']): boolean {
  return (
    action === 'hit' ||
    action === 'heavyHit' ||
    action === 'bigHit' ||
    action === 'powerHit' ||
    action === 'longHit' ||
    action === 'wideHit' ||
    action === 'fireHit'
  );
}

export class HumanActor extends Actor {
  /** Not Delphi: an AI bot (SM_TURN slow): it moves and hits at the Delphi rate, not on the faster player tick. */
  slow = false;
  /** A bot's level, job and status code (SM_TURN), shown over its HP bar. */
  botLevel = 0;
  botJob = 0;
  botState = 0;

  /** Lv + job + status char over the HP bar of a bot ('' for players). */
  get overheadTag(): string {
    if (!this.slow || this.botLevel <= 0) return '';
    const st = BOT_STATE_CHARS[this.botState] ?? '';
    return `Lv${this.botLevel} ${'战法道'[this.botJob] ?? ''}${st ? ` ${st}` : ''}`;
  }

  override get isPlayer(): boolean {
    return !this.slow;
  }

  /** m_dwWarModeTime + 4 s. */
  warModeUntil = 0;
  /** Current spell effect frame (m_nCurEffFrame, 0..spellFrames-1). */
  curEffFrame = 0;
  /** Total spell effect frames for the active cast (m_nSpellFrame: 20 for Effect 26, else 10). */
  spellFrames = DEF_SPELL_FRAMES;
  /** Optional hook invoked at the exact spell launch frame (curEffFrame === spellFrames - 1). */
  onSpellLaunch?: (fire: SpellFireInfo) => void;

  private spellEffect = 0;
  /** Not Delphi: the area radius SM_MAGICFIRE gave the running cast (0 = normal), see castOverlay. */
  private castRadius = 0;
  private spellMagicId = 0;
  private spellTargetX = 0;
  private spellTargetY = 0;
  private spellTargetId = 0;
  private spellStepMs = HA.spell.ftime;
  private spellStepAt = 0;
  private spellWaitSince = -1;
  private spellState: 'idle' | 'waiting' | 'fire' | 'fail' = 'idle';
  private spellHeld = false;
  private spellLaunched = false;
  private lastUpdateNow = 0;
  private pendingFire: SpellFireInfo | null = null;
  private queuedSpellResult: { kind: 'fire'; fire: SpellFireInput } | { kind: 'fail' } | null = null;
  private readonly launchedSpells: SpellFireInfo[] = [];
  private bubbleStruck = false;
  /** Start of the weapon break effect (DoWeaponBreakEffect), -1 = none. */
  private weaponBreakAt = -1;

  protected anim(action: Exclude<ActorAction, 'turn'>): ActionFrames {
    switch (action) {
      case 'walk':
      case 'backstep':
        return HA.walk;
      case 'run':
      case 'rushKung':
        return HA.run;
      case 'rush':
        return this.currentRushRight ? HA.rushRight : HA.rushLeft;
      case 'hit':
      case 'powerHit':
      case 'longHit':
      case 'wideHit':
      case 'fireHit':
        return HA.hit;
      case 'heavyHit':
        return HA.heavyHit;
      case 'bigHit':
        return HA.bigHit;
      case 'spell':
        return HA.spell;
      case 'struck':
        return HA.struck;
      case 'die':
        return HA.die;
      default:
        return HA.stand;
    }
  }

  /** THumActor.GetDefaultFrame (Actor.pas:3480-3500): war-mode frame while it lasts. */
  protected override idleFrame(now: number): number {
    if (now < this.warModeUntil) return actionFrame(HA.warMode, this.dir, 0);
    return super.idleFrame(now);
  }

  override enqueue(m: ActorMove): void {
    if (m.action === 'spell') this.queuedSpellResult = null;
    super.enqueue(m);
  }

  protected override onBegin(m: ActorMove, now: number): void {
    this.lastUpdateNow = now;
    this.bubbleStruck = m.action === 'struck' && (this.status & CS_BUBBLE) !== 0;

    if (isHitAction(m.action)) {
      this.warModeUntil = now + WAR_MODE_MS;
    }

    if (m.action === 'spell') {
      this.warModeUntil = now + WAR_MODE_MS;
      this.spellEffect = m.effect ?? 0;
      this.castRadius = 0;
      this.spellMagicId = m.magicId ?? 0;
      this.spellTargetX = m.targetX ?? m.x;
      this.spellTargetY = m.targetY ?? m.y;
      this.spellTargetId = m.targetId ?? 0;
      this.spellFrames = this.spellEffect === 26 ? SHOW_HP_SPELL_FRAMES : DEF_SPELL_FRAMES;
      const baseFt = this.spellEffect === 26 ? Math.floor(HA.spell.ftime / 2) : HA.spell.ftime;
      this.spellStepMs = this.isSelf ? baseFt : Math.round(baseFt / 1.8);
      this.curEffFrame = 0;
      this.spellStepAt = now;
      this.spellWaitSince = now;
      this.spellHeld = false;
      this.spellLaunched = false;
      if (this.queuedSpellResult) {
        const q = this.queuedSpellResult;
        this.queuedSpellResult = null;
        if (q.kind === 'fire') {
          this.spellState = 'fire';
          this.pendingFire = this.normalizeFire(q.fire);
        } else {
          this.spellState = 'fail';
          this.pendingFire = null;
        }
      } else {
        this.spellState = 'waiting';
        this.pendingFire = null;
      }
      return;
    }

    this.spellState = 'idle';
    this.pendingFire = null;
    this.spellHeld = false;
  }

  protected override endAction(now: number): void {
    super.endAction(now);
    this.bubbleStruck = false;
    this.spellHeld = false;
    this.pendingFire = null;
    if (this.spellState !== 'fail') this.spellState = 'idle';
  }

  override update(now: number): void {
    this.lastUpdateNow = now;
    if (this.action !== 'spell') {
      super.update(now);
      return;
    }

    const timeoutMs = this.isSelf ? SELF_SPELL_TIMEOUT_MS : OTHER_SPELL_TIMEOUT_MS;
    const timeoutAt = this.spellWaitSince + timeoutMs;
    if (this.spellState === 'waiting' && now >= timeoutAt) {
      this.spellState = 'fail';
      this.pendingFire = null;
      if (this.spellHeld) {
        this.spellHeld = false;
        this.spellStepAt = Math.max(this.spellStepAt, timeoutAt - this.spellStepMs);
      }
    }

    while (this.action === 'spell' && now - this.spellStepAt >= this.spellStepMs) {
      if (this.n < HA.spell.frame - 1) {
        if (this.curEffFrame === this.spellFrames - 2) {
          if (this.spellState === 'waiting') {
            this.spellHeld = true;
            break;
          }
          this.spellHeld = false;
          this.n += 1;
          this.curEffFrame += 1;
          this.spellStepAt += this.spellStepMs;
          this.checkSpellLaunch();
        } else {
          if (this.n < HA.spell.frame - 2) this.n += 1;
          this.curEffFrame += 1;
          this.spellStepAt += this.spellStepMs;
          if (this.curEffFrame === this.spellFrames - 1) this.checkSpellLaunch();
        }
      } else {
        this.endAction(now);
        break;
      }
    }
  }

  /** SM_MAGICFIRE (Actor.pas:1680-1692): resolves the pending cast so it can launch at spellFrames - 1. */
  resolveSpell(fire: SpellFireInput): void {
    const info = this.normalizeFire(fire);
    if (this.action === 'spell') {
      if (this.spellState === 'fail') return;
      this.spellState = 'fire';
      this.pendingFire = info;
      this.spellEffect = info.effect || this.spellEffect;
      this.castRadius = info.radius ?? 0;
      if (this.spellHeld) {
        this.spellHeld = false;
        this.n = HA.spell.frame - 1;
        this.curEffFrame = this.spellFrames - 1;
        this.spellStepAt = this.lastUpdateNow;
        this.checkSpellLaunch();
      } else if (this.curEffFrame >= this.spellFrames - 1 && !this.spellLaunched) {
        this.checkSpellLaunch();
      }
      return;
    }

    if (this.queue.some((q) => q.action === 'spell')) {
      this.queuedSpellResult = { kind: 'fire', fire };
      return;
    }

    const timeoutMs = this.isSelf ? SELF_SPELL_TIMEOUT_MS : OTHER_SPELL_TIMEOUT_MS;
    if (
      this.spellWaitSince >= 0 &&
      this.spellState !== 'fail' &&
      !this.spellLaunched &&
      this.lastUpdateNow - this.spellWaitSince < timeoutMs
    ) {
      this.spellState = 'fire';
      this.pendingFire = info;
      this.checkSpellLaunch();
    }
  }

  /** SM_MAGICFIRE_FAIL (Actor.pas:1693-1697): cancels the pending spell without launching MagicEff. */
  failSpell(): void {
    if (this.action === 'spell') {
      this.spellState = 'fail';
      this.pendingFire = null;
      if (this.spellHeld) {
        this.spellHeld = false;
        this.n = HA.spell.frame - 1;
        this.curEffFrame = this.spellFrames - 1;
        this.spellStepAt = this.lastUpdateNow;
      }
      return;
    }

    if (this.queue.some((q) => q.action === 'spell')) {
      this.queuedSpellResult = { kind: 'fail' };
      return;
    }

    this.spellState = 'fail';
    this.pendingFire = null;
  }

  /** Drains spells that reached their launch moment (curEffFrame === spellFrames - 1). */
  consumeLaunchedSpells(): SpellFireInfo[] {
    if (this.launchedSpells.length === 0) return [];
    return this.launchedSpells.splice(0, this.launchedSpells.length);
  }

  /** Cast animation overlay drawn on the caster (Actor.pas:3899-3911). */
  castOverlay(): OverlayFrame | null {
    if (this.action !== 'spell') return null;
    const eff = this.spellEffect;
    if (eff <= 0 || eff > EFFECT_BASE.length || NO_CAST_EFFECTS.has(eff)) return null;
    if (this.curEffFrame < 0 || this.curEffFrame >= this.spellFrames) return null;
    // Not Delphi: Thunder Storm (effect 22) is drawn around the caster; a player wizard's bigger radius scales it.
    const scale = eff === THUNDER_STORM_EFFECT ? areaScale(this.castRadius) : 1;
    return { lib: effectLibrary(eff), index: EFFECT_BASE[eff - 1] + this.curEffFrame, ...(scale !== 1 ? { scale } : {}) };
  }

  /** Warrior melee skill overlay drawn on the attacker (Actor.pas:3914-3924). */
  hitOverlay(): { lib: 'magic'; index: number } | null {
    if (
      this.action !== 'powerHit' &&
      this.action !== 'longHit' &&
      this.action !== 'wideHit' &&
      this.action !== 'fireHit'
    ) {
      return null;
    }
    const base = HIT_EFFECT_BASE[this.action];
    return { lib: 'magic', index: base + this.dir * 10 + this.n };
  }

  /** SM_BREAKWEAPON (ClMain.pas:4912-4918): THumActor.DoWeaponBreakEffect (Actor.pas:3552-3556). */
  startWeaponBreak(now: number): void {
    this.weaponBreakAt = now;
  }

  /** The weapon break effect: magic WP_EFFECT_BASE + dir * 10 + frame, 5 frames of 120 ms, blended (Actor.pas:3951-3958). */
  weaponBreakOverlay(now: number): { lib: 'magic'; index: number } | null {
    if (this.weaponBreakAt < 0) return null;
    const f = Math.floor(Math.max(0, now - this.weaponBreakAt) / WP_EFFECT_FRAME_MS);
    if (f >= WP_EFFECT_FRAMES) {
      this.weaponBreakAt = -1;
      return null;
    }
    return { lib: 'magic', index: WP_EFFECT_BASE + this.dir * 10 + f };
  }

  /** Magic Shield bubble overlay (3890..3892 idle, 3900..3902 while struck; Actor.pas:3884-3895). */
  bubbleOverlay(now: number): { lib: 'magic'; index: number } | null {
    if ((this.status & CS_BUBBLE) === 0 || this.death) return null;
    if (this.action === 'struck' && this.bubbleStruck && this.n < 3) {
      return { lib: 'magic', index: MAG_BUBBLE_STRUCK_BASE + this.n };
    }
    const step = Math.floor(Math.max(0, now) / BUBBLE_FRAME_MS) % 3;
    return { lib: 'magic', index: MAG_BUBBLE_BASE + step };
  }

  /** THumActor.DrawChr library indices: body, hair, weapon, and WORDER (Actor.pas:3721-3769, 3787-3788). */
  layers(frame: number): ActorLayers {
    const dress = dressOf(this.feature);
    const sex = sexOfDress(dress);
    const hair = hairOffset(hairOf(this.feature), sex);
    const weapon = weaponOffset(weaponOf(this.feature));
    return {
      body: bodyOffset(dress) + frame,
      hair: hair < 0 ? -1 : hair + frame,
      weapon: weapon < 0 ? -1 : weapon + frame,
      weaponInFront: weaponInFront(sex, frame),
    };
  }

  private normalizeFire(fire: SpellFireInput): SpellFireInfo {
    return {
      magicId: fire.magicId ?? this.spellMagicId,
      effectType: fire.effectType,
      effect: fire.effect,
      startX: fire.startX ?? this.x,
      startY: fire.startY ?? this.y,
      targetX: fire.targetX ?? this.spellTargetX,
      targetY: fire.targetY ?? this.spellTargetY,
      targetId: fire.targetId ?? this.spellTargetId,
      ...(fire.radius ? { radius: fire.radius } : {}),
    };
  }

  private checkSpellLaunch(): void {
    if (this.spellLaunched || this.spellState !== 'fire' || !this.pendingFire) return;
    this.spellLaunched = true;
    const info = this.pendingFire;
    this.pendingFire = null;
    if (this.launchedSpells.length >= MAX_LAUNCHED_QUEUE) this.launchedSpells.shift();
    this.launchedSpells.push(info);
    this.onSpellLaunch?.(info);
  }
}
