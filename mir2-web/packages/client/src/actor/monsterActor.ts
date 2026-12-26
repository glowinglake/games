// A monster or NPC actor: frame table by RaceImg (GetRaceByPM), library and block offset by Appr (GetMonImg, GetOffset,
// GetNpcOffset). Feature = MakeMonsterFeature(RaceImg, weapon, Appr) (Common/Grobal2.pas:2733-2736).
import { raceOf } from '@mir2/shared/game/feature';
import { STATE_STONE_MODE } from '@mir2/shared/game/magic';
import { apprOf } from '@mir2/shared/game/monsters';
import { RCC_MERCHANT } from '@mir2/shared/protocol/idents';
import { Actor, actionFrame, IDLE_DELAY_MS, IDLE_FRAME_MS, type ActorAction } from './actor';
import {
  MA10,
  monsterFrames,
  monsterLibrary,
  monsterOffset,
  NPC_LIB,
  npcFrames,
  npcOffset,
  type ActionFrames,
  type MonsterFrames,
} from './frames';

/** Shinsu (RaceImg 54) in mon18 only has die frames at 270..279 (dir slot 0 from 270) and 310..319 (dir slot 4 from 270). */
function shinsuDieDir(dir: number): number {
  return dir >= 3 && dir <= 6 ? 4 : 0;
}

/**
 * RaceImg whose sprites have one direction: Delphi sets m_btDir := 0 in CalcActorFrame (HerbActor.pas:738-750
 * TBigHeartMon = 赤月恶魔, TSpiderHouseMon). With the server's direction the frames of dir 1..7 point past the art,
 * so 赤月恶魔 vanished (and could not be clicked) while it attacked.
 */
const ONE_DIR_RACES = new Set([34, 35]);

/** MirClient/Actor.pas:2893: TNpcActor sprites have 3 facing directions (dir mod 3). */
function npcDir(dir: number): number {
  return ((dir % 3) + 3) % 3;
}

function isNpcHitAction(action: ActorAction): boolean {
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

export class MonsterActor extends Actor {
  get raceImg(): number {
    return raceOf(this.feature);
  }

  get appr(): number {
    return apprOf(this.feature);
  }

  /** The frame table; MA10 stands in when the race has none (the server only spawns races with a table). */
  get table(): MonsterFrames {
    if (this.raceImg === RCC_MERCHANT) return npcFrames(this.appr);
    return monsterFrames(this.raceImg) ?? MA10;
  }

  get library(): string {
    if (this.raceImg === RCC_MERCHANT) return NPC_LIB;
    return monsterLibrary(this.appr);
  }

  get offset(): number {
    if (this.raceImg === RCC_MERCHANT) return npcOffset(this.appr);
    return monsterOffset(this.appr);
  }

  protected override idleFrame(now: number): number {
    if (this.raceImg === 99) {
      return this.dir === 7 ? 61 : actionFrame(this.anim('stand'), Math.min(3, this.dir), 0);
    }
    if (this.raceImg === 98) {
      return this.anim('stand').start + Math.min(4, this.dir);
    }
    if ((this.status & STATE_STONE_MODE) !== 0) {
      return actionFrame(this.anim('stand'), this.dir, 0);
    }
    if (this.raceImg !== RCC_MERCHANT) return super.idleFrame(now);
    const st = this.anim('stand');
    const idle = now - this.idleSince;
    if (idle < IDLE_DELAY_MS) return this.lastFrame;
    return actionFrame(st, npcDir(this.dir), Math.floor((idle - IDLE_DELAY_MS) / IDLE_FRAME_MS) % st.frame);
  }

  protected anim(action: Exclude<ActorAction, 'turn'>): ActionFrames {
    const t = this.table;
    switch (action) {
      case 'walk':
      case 'run':
      case 'rush':
      case 'rushKung':
      case 'backstep':
        return t.walk;
      case 'hit':
      case 'heavyHit':
      case 'bigHit':
      case 'powerHit':
      case 'longHit':
      case 'wideHit':
      case 'fireHit':
        return t.attack;
      case 'struck':
        return t.struck;
      case 'die':
        return t.die;
      case 'digup':
        return t.digup ?? (t.death.ftime > 0 ? t.death : t.stand);
      case 'digdown':
        if (this.raceImg === 99 && t.critical) return t.critical;
        return t.digup ?? (t.death.ftime > 0 ? t.death : t.stand);
      default:
        return t.stand;
    }
  }

  override frame(now: number): number {
    if (ONE_DIR_RACES.has(this.raceImg)) {
      const d = this.dir;
      this.dir = 0;
      try {
        // The idle frame without lastFrame (that one was taken with the server's direction).
        if (this.action === 'stand' && !this.death && (this.status & STATE_STONE_MODE) === 0) {
          const st = this.anim('stand');
          const idle = Math.max(0, now - this.idleSince - IDLE_DELAY_MS);
          return actionFrame(st, 0, Math.floor(idle / IDLE_FRAME_MS) % st.frame);
        }
        return this.frameOf(now);
      } finally {
        this.dir = d;
      }
    }
    return this.frameOf(now);
  }

  private frameOf(now: number): number {
    if (this.raceImg === RCC_MERCHANT) {
      if (this.action === 'stand' || this.action === 'digup') return super.frame(now);
      if (this.action === 'turn') return actionFrame(this.anim('stand'), npcDir(this.dir), this.n);
      if (isNpcHitAction(this.action)) return actionFrame(this.anim(this.action), 0, this.n);
      return actionFrame(this.anim(this.action), npcDir(this.dir), this.n);
    }
    if (this.raceImg === 99) {
      if (this.action === 'stand') return this.death ? this.deadFrame() : this.idleFrame(now);
      if (this.action === 'turn') return this.idleFrame(now);
      if (this.action === 'digup' || this.action === 'digdown' || this.action === 'die') {
        return this.anim(this.action).start + this.n;
      }
      if (this.action === 'struck') return actionFrame(this.anim('struck'), Math.min(3, this.dir), this.n);
    }
    if (this.raceImg === 98) {
      if (this.action === 'stand') return this.death ? this.deadFrame() : this.idleFrame(now);
      if (this.action === 'turn' || this.action === 'struck') return this.idleFrame(now);
      if (this.action === 'die' || this.action === 'digup') return 4;
    }
    if (this.action === 'die' && this.raceImg === 54) {
      return actionFrame(this.anim('die'), shinsuDieDir(this.dir), this.n);
    }
    return super.frame(now);
  }

  override deadFrame(): number {
    if (this.raceImg === RCC_MERCHANT) {
      const d = this.anim('die');
      return actionFrame(d, npcDir(this.dir), d.frame - 1);
    }
    if (this.raceImg === 99) {
      const d = this.anim('die');
      return d.start + d.frame - 1;
    }
    if (this.raceImg === 98) return 4;
    if (this.raceImg === 54) {
      const d = this.anim('die');
      return actionFrame(d, shinsuDieDir(this.dir), d.frame - 1);
    }
    return super.deadFrame();
  }

  /** Library index of a frame (LoadSurface: GetOffset(Appr) + frame, Actor.pas:1936-1948). */
  bodyIndex(frame: number): number {
    return this.offset + frame;
  }
}
