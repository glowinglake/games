// One actor on the client: action queue, frame counter, walk/run/rush/backstep shift (TActor, MirClient/Actor.pas).
// Walk/run/rush/rushKung/backstep frames advance on the 100 ms move tick (PlayScn.pas:955-981; TActor.Move 2637-2786).
// The other actions (turn, hits, spell, digup, struck, die) advance in update(now) (TActor.Run 2502-2636).
// Subclasses give the frame table (HA for humans, MA* for monsters) and the library layers.
import { STATE_STONE_MODE } from '@mir2/shared/game/magic';
import type { ActionFrames } from './frames';
import { actorShift, backstepShift, rushKungShift, smoothRushKungShift, smoothShift, type ShiftState } from './shift';

/** PlayScn.pas:955-961: actors move one frame per tick of at least 100 ms. */
export const MOVE_TICK_MS = 100;
export const MOVE_FRAMES = 6;
/** HA.ActRushLeft/Right (3 frames) and SM_BACKSTEP with fastmove (6 walk frames / 2 per tick = 3 ticks). */
export const RUSH_FRAMES = 3;

/**
 * Smooth movement (client option, not Delphi; PlayScene turns it on from the setting). Delphi moves walk, run, rush and
 * backstep in steps of one frame per 100 ms move tick (8 px per walk step, 16 px per run step). With `smooth`, the
 * drawn position glides between the steps. `tickAt` is the nominal time of the last shared move tick.
 */
/**
 * `midFrames` (技能补帧): in-between spell frames (magic_mid). `midBody` (人物补帧): in-between body, hair and weapon
 * frames (hum_mid, hair2_mid, weapon_mid). Either sets ActorView.mid.
 */
export const moveClock = { smooth: false, tickAt: 0, playerSpeed: 1, playerTickAt: 0, midFrames: false, midBody: false };

/**
 * Not Delphi: with moveClock.playerSpeed > 1 (server MIR2_PLAYER_SPEED, SM_SERVERCONFIG Tag) players (HumanActor) move
 * on their own tick of MOVE_TICK_MS / playerSpeed (`playerTickAt`) and play timed actions that much faster.
 */
export function playerTickMs(): number {
  return MOVE_TICK_MS / moveClock.playerSpeed;
}

/** Timed actions a fast player plays faster: the turn, the hits and the cast (struck and die keep Delphi times). */
const PLAYER_FAST_ACTIONS: ReadonlySet<string> = new Set([
  'turn', 'hit', 'heavyHit', 'bigHit', 'powerHit', 'longHit', 'wideHit', 'fireHit', 'spell',
]);

/** How far now is into the current move tick of the actor, 0..1. */
function tickPhase(now: number, player: boolean): number {
  const fast = player && moveClock.playerSpeed !== 1;
  const at = fast ? moveClock.playerTickAt : moveClock.tickAt;
  return Math.min(1, Math.max(0, (now - at) / (fast ? playerTickMs() : MOVE_TICK_MS)));
}
/** DefaultMotion: idle frames start 200 ms after a move and change every 500 ms (Actor.pas:3669-3681). */
export const IDLE_DELAY_MS = 200;
export const IDLE_FRAME_MS = 500;
/** ReadyAction SM_STRUCK (Actor.pas:1553-1559): max(80, 200 - Level * 5); other actors have level 0 here. */
export const DEFAULT_STRUCK_MS = 200;
/** TActor.Say (MirClient/Actor.pas:2825-2880, DrawScrn.pas:353): overhead speech bubble lifetime, max lines, and wrap width. */
export const SAY_DURATION_MS = 4000;
export const SAY_MAX_LINES = 5;
export const SAY_WRAP_WIDTH = 150;

export type ActorAction =
  | 'stand'
  | 'walk'
  | 'run'
  | 'turn'
  | 'hit'
  | 'heavyHit'
  | 'bigHit'
  | 'powerHit'
  | 'longHit'
  | 'wideHit'
  | 'fireHit'
  | 'spell'
  | 'rush'
  | 'rushKung'
  | 'backstep'
  | 'digup'
  | 'digdown'
  | 'struck'
  | 'die';

/** A queued message (TChrMsg): 'death' = SM_DEATH (already dead), 'alive' = SM_ALIVE (revive). */
export interface ActorMove {
  action: Exclude<ActorAction, 'stand'> | 'death' | 'alive';
  /** Destination cell for walk/run/rush/backstep, own cell otherwise. */
  x: number;
  y: number;
  dir: number;
  effect?: number;
  magicId?: number;
  targetX?: number;
  targetY?: number;
  targetId?: number;
}

export interface ActorView {
  rx: number;
  ry: number;
  shiftX: number;
  shiftY: number;
  /** Frame inside the appearance block (add the block offset for the library index). */
  frame: number;
  /**
   * Not Delphi (moveClock.midFrames / midBody): true in the second half of a frame when the action has a next frame,
   * so the sprite can show the in-between frame of `<lib>_mid` at the same index.
   */
  mid?: boolean;
}

export function actionFrame(a: ActionFrames, dir: number, n: number): number {
  return a.start + dir * (a.frame + a.skip) + n;
}

export function isMoveAction(action: ActorAction): boolean {
  return action === 'walk' || action === 'run' || action === 'rush' || action === 'rushKung' || action === 'backstep';
}

export abstract class Actor {
  name = '';
  /** Mir2 8-bit palette index for overhead nameplate (255 = white, ClMain.pas m_nNameColor). */
  nameColor = 255;
  action: ActorAction = 'stand';
  /** Frame inside the current action (m_nCurrentFrame - m_nStartFrame). */
  n = 0;
  /** Tick phase (0..1) where the current move step started: 0 on a tick, more for an own move started between ticks. */
  private stepFrom = 0;
  private inMoveTick = false;
  /** Fractional frame carry for smooth catch-up when 2..3 moves queue on a non-self actor. */
  private catchUpCarry = 0;
  readonly queue: ActorMove[] = [];
  oldX: number;
  oldY: number;
  oldDir: number;
  /** m_boDeath: set by SM_NOWDEATH / SM_DEATH; later messages are ignored (ReadyAction, Actor.pas:1460-1600). */
  death = false;
  /** 32-bit charStatus (m_nState, Actor.pas:1457, 2017-2049). */
  status = 0;
  /** Known HP (SM_STRUCK, SM_HEALTHSPELLCHANGED, SM_OPENHEALTH); -1 = unknown. */
  hp = -1;
  maxHp = 0;
  /** m_boOpenHealth: set by SM_OPENHEALTH / cleared by SM_CLOSEHEALTH (ClMain.pas:4880-4899). */
  openHealth = false;
  /** m_dwStruckFrameTime. */
  struckFrameMs = DEFAULT_STRUCK_MS;
  /** Overhead speech bubble text and expiration (Actor.Say, MirClient/Actor.pas:2825-2880). */
  sayText = '';
  sayUntil = 0;
  /** Client visual polish (not Delphi): timestamp until which the struck hit-flash shows. */
  hitFlashUntil = 0;
  protected actionStart = 0;
  protected frameMs = 0;
  protected idleSince: number;
  protected lastFrame: number;
  /** Alternates left (false) and right (true) foot across SM_RUSH steps (m_nRushDir, Actor.pas:3206-3226). */
  protected currentRushRight = false;
  private nextRushRight = false;

  constructor(
    readonly id: number,
    public x: number,
    public y: number,
    public dir: number,
    public feature: number,
    now: number,
    readonly isSelf = false,
  ) {
    this.oldX = x;
    this.oldY = y;
    this.oldDir = dir;
    this.idleSince = now - IDLE_DELAY_MS;
    this.lastFrame = 0;
  }

  /** The frame table entry of an action (stand for turn and idle). */
  protected abstract anim(action: Exclude<ActorAction, 'stand' | 'turn'> | 'stand'): ActionFrames;

  /** The idle frame when standing (THumActor overrides it for war mode). */
  protected idleFrame(now: number): number {
    const st = this.anim('stand');
    if ((this.status & STATE_STONE_MODE) !== 0) return actionFrame(st, this.dir, 0);
    const idle = now - this.idleSince;
    if (idle < IDLE_DELAY_MS) return this.lastFrame;
    return actionFrame(st, this.dir, Math.floor((idle - IDLE_DELAY_MS) / IDLE_FRAME_MS) % st.frame);
  }

  isIdle(): boolean {
    return this.action === 'stand' && this.queue.length === 0;
  }

  /** Sets the overhead speech bubble text for SAY_DURATION_MS (MirClient/Actor.pas:2825-2880). */
  say(text: string, now: number): void {
    const lines = text.replace(/\r\n?/g, '\n').split('\n');
    this.sayText = lines.length > SAY_MAX_LINES ? lines.slice(0, SAY_MAX_LINES).join('\n') : lines.join('\n');
    this.sayUntil = this.sayText !== '' ? now + SAY_DURATION_MS : 0;
  }

  /** Returns active speech bubble text, or null if dead, empty, or expired (DrawScrn.pas:353). */
  activeSay(now: number): string | null {
    return !this.death && this.sayText !== '' && now < this.sayUntil ? this.sayText : null;
  }

  /** Other actors (and server pushes on self): messages go to the actor's message list (PlayScn.pas:2374-2470). */
  enqueue(m: ActorMove): void {
    if (m.action === 'struck') {
      // UpdateMsg (Actor.pas:1315-1338): a newer SM_STRUCK replaces a waiting one; CancelAction stops a plain hit
      // (ClMain.pas:4850-4855, Actor.pas:2798-2810) for other actors.
      for (let i = this.queue.length - 1; i >= 0; i--) if (this.queue[i].action === 'struck') this.queue.splice(i, 1);
      if (!this.isSelf && this.action === 'hit') this.endAction(this.actionStart);
    }
    this.queue.push(m);
  }

  /** Own actor: ReadyAction starts at once (Actor.pas:1454-1600) and keeps the old cell for MoveFail. */
  startOwn(m: ActorMove, now: number): void {
    this.oldX = this.x;
    this.oldY = this.y;
    this.oldDir = this.dir;
    this.queue.length = 0;
    this.begin(m, now);
  }

  /** Actor.pas:2788-2796 MoveFail: stop, go back to the old cell and direction. */
  moveFail(now: number): void {
    this.endAction(now);
    this.x = this.oldX;
    this.y = this.oldY;
    this.dir = this.oldDir;
    this.queue.length = 0;
    this.lastFrame = actionFrame(this.anim('stand'), this.dir, 0);
  }

  /** Every 100 ms: walk/run advance 1 frame (2 when catching up); rush/rushKung/backstep advance 1 of 3 frames. */
  moveTick(now: number): void {
    this.inMoveTick = true;
    this.stepFrom = 0;
    if (this.action === 'walk' || this.action === 'run') {
      if (this.n < MOVE_FRAMES - 1) {
        let adv = 1;
        if (!this.isSelf && this.queue.length >= 2) {
          if (!moveClock.smooth || this.queue.length >= 4) {
            adv = 2;
            this.catchUpCarry = 0;
          } else {
            // Smooth catch-up (~1.3x): avoid harsh 2-frame jumps for normal 2..3 move queues.
            this.catchUpCarry += 0.3;
            if (this.catchUpCarry >= 1) {
              this.catchUpCarry -= 1;
              adv = 2;
            }
          }
        } else {
          this.catchUpCarry = 0;
        }
        this.n = Math.min(MOVE_FRAMES - 1, this.n + adv);
      } else {
        this.endAction(now);
      }
    } else if (this.action === 'rush' || this.action === 'rushKung' || this.action === 'backstep') {
      if (this.n < RUSH_FRAMES - 1) {
        this.n += 1;
      } else {
        this.endAction(now);
      }
    }
    while (this.action === 'stand' && this.queue.length > 0) this.begin(this.queue.shift()!, now);
    this.inMoveTick = false;
  }

  /** Every render frame: the timed actions (TActor.Run). The last frame shows ftime ms, then the action ends. */
  update(now: number): void {
    if (this.action === 'stand' || isMoveAction(this.action)) return;
    const a = this.anim(this.action === 'turn' ? 'stand' : this.action);
    const n = this.frameMs > 0 ? Math.floor((now - this.actionStart) / this.frameMs) : a.frame;
    if (n >= a.frame) this.endAction(now);
    else this.n = n;
  }

  frame(now: number): number {
    switch (this.action) {
      case 'stand':
        if (this.death) return this.deadFrame();
        return this.idleFrame(now);
      case 'turn':
        return actionFrame(this.anim('stand'), this.dir, this.n);
      case 'backstep':
        // Actor.pas:2727-2735: walks backward (frames 4, 2, 0) while keeping m_btDir.
        return actionFrame(this.anim('walk'), this.dir, (RUSH_FRAMES - 1 - this.n) * 2);
      case 'rushKung':
        return actionFrame(this.anim('run'), this.dir, this.n);
      case 'digup':
        // AxeMon.pas:352-356: SM_DIGUP appear animation has no per-direction stride.
        return this.anim('digup').start + this.n;
      case 'digdown': {
        const dd = this.anim('digdown');
        return dd.start + Math.max(0, dd.frame - 1 - this.n);
      }
      default:
        return actionFrame(this.anim(this.action), this.dir, this.n);
    }
  }

  /** GetDefaultFrame when dead: the last die frame (Actor.pas:2115-2134). */
  deadFrame(): number {
    const d = this.anim('die');
    return actionFrame(d, this.dir, d.frame - 1);
  }

  view(now: number): ActorView {
    const v = this.shiftView(now);
    if ((moveClock.midFrames || moveClock.midBody) && this.midHalf(now)) v.mid = true;
    return v;
  }

  /** Second half of the current frame of a walk, run or timed action that has a next frame (ActorView.mid). */
  private midHalf(now: number): boolean {
    switch (this.action) {
      case 'stand':
      case 'turn':
      case 'backstep':
      case 'rushKung':
      case 'rush':
      case 'digup':
      case 'digdown':
        return false;
      case 'walk':
      case 'run':
        return this.n + 1 < MOVE_FRAMES && tickPhase(now, this.isPlayer) >= 0.5;
      default: {
        if (this.frameMs <= 0 || this.n + 1 >= this.anim(this.action).frame) return false;
        const t = (now - this.actionStart) / this.frameMs;
        return Math.floor(t) === this.n && t - this.n >= 0.5;
      }
    }
  }

  private shiftView(now: number): ActorView {
    const frame = this.frame(now);
    if (this.action === 'walk' || this.action === 'run') {
      const step = this.action === 'run' ? 2 : 1;
      const s = actorShift(this.dir, step, this.n + 1, MOVE_FRAMES, this.x, this.y);
      return { ...this.smooth(s, this.dir, step, MOVE_FRAMES, now), frame };
    }
    if (this.action === 'rush') {
      const s = actorShift(this.dir, 1, this.n + 1, RUSH_FRAMES, this.x, this.y);
      return { ...this.smooth(s, this.dir, 1, RUSH_FRAMES, now), frame };
    }
    if (this.action === 'backstep') {
      const s = backstepShift(this.dir, this.n, this.x, this.y);
      return { ...this.smooth(s, (this.dir + 4) & 7, 1, RUSH_FRAMES, now), frame };
    }
    if (this.action === 'rushKung') {
      const s = rushKungShift(this.dir, this.n, this.x, this.y);
      if (!moveClock.smooth) return { ...s, frame };
      const from = Math.min(this.stepFrom, 0.999);
      const part = Math.min(1, Math.max(0, (tickPhase(now, this.isPlayer) - from) / (1 - from)));
      return { ...smoothRushKungShift(this.dir, this.n, part, this.x, this.y, s.rx, s.ry), frame };
    }
    return { rx: this.x, ry: this.y, shiftX: 0, shiftY: 0, frame };
  }

  /** With moveClock.smooth: progress (n + part of the current step) / frames, at constant speed; else the Delphi shift. */
  private smooth(s: ShiftState, moveDir: number, step: number, frames: number, now: number): ShiftState {
    if (!moveClock.smooth) return s;
    const from = Math.min(this.stepFrom, 0.999);
    const part = Math.min(1, Math.max(0, (tickPhase(now, this.isPlayer) - from) / (1 - from)));
    return smoothShift(moveDir, step, (this.n + part) / frames, this.x, this.y, s.rx, s.ry);
  }

  protected begin(m: ActorMove, now: number): void {
    if (m.action === 'alive') {
      this.death = false;
      this.x = m.x;
      this.y = m.y;
      this.dir = m.dir;
      this.action = 'stand';
      this.n = 0;
      this.idleSince = now;
      this.lastFrame = actionFrame(this.anim('stand'), this.dir, 0);
      this.onBegin(m, now);
      return;
    }
    if (this.death) return; // ReadyAction ignores everything after death
    if (m.action === 'struck') {
      // SM_STRUCK keeps own cell and facing direction (Actor.pas:1536).
    } else if (m.action === 'spell' || m.action === 'rushKung') {
      // SM_SPELL (msg.x/y = target) and SM_RUSHKUNG (msg.x/y = blocked front cell) keep the actor's own cell.
      this.dir = m.dir;
    } else {
      this.x = m.x;
      this.y = m.y;
      this.dir = m.dir;
    }
    if (m.action === 'death') {
      this.death = true;
      this.action = 'stand';
      this.idleSince = now;
      this.onBegin(m, now);
      return;
    }
    if (m.action === 'rush') {
      this.currentRushRight = this.nextRushRight;
      this.nextRushRight = !this.nextRushRight;
    }
    this.action = m.action;
    this.n = 0;
    this.actionStart = now;
    this.stepFrom = this.inMoveTick ? 0 : tickPhase(now, this.isPlayer);
    const ft =
      m.action === 'turn'
        ? this.anim('stand').ftime
        : m.action === 'struck'
          ? this.struckFrameMs
          : isMoveAction(m.action)
            ? 0
            : this.anim(m.action).ftime;
    // TActor.Run: other actors with 2 or more waiting messages play at 2/3 of the frame time.
    const fastFt = this.isPlayer && PLAYER_FAST_ACTIONS.has(m.action) ? ft / moveClock.playerSpeed : ft;
    this.frameMs = Math.round(!this.isSelf && this.queue.length >= 2 ? (fastFt * 2) / 3 : fastFt);
    if (m.action === 'die') this.death = true;
    this.onBegin(m, now);
  }

  /** A player character (HumanActor): moves on the player tick (playerTickMs). */
  get isPlayer(): boolean {
    return false;
  }

  /** Hook for subclasses (war mode, spell cast, hit/bubble overlays). */
  protected onBegin(_m: ActorMove, _now: number): void {}

  protected endAction(now: number): void {
    this.lastFrame = this.frame(now);
    this.action = 'stand';
    this.n = 0;
    this.idleSince = now;
  }
}
