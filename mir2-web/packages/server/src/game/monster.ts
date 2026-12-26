// Monsters: TAnimalObject / TMonster / TATMonster (M2Server/ObjBase.pas 2685-2830, 22667-22728; ObjMon.pas 248-632).
import { backPos } from '@mir2/shared/game/direction';
import { getRandXY } from '@mir2/shared/game/items';
import { charStatusOf, POISON_STONE, STATE_DEFENCEUP, STATE_MAGDEFENCEUP, STATE_TRANSPARENT } from '@mir2/shared/game/magic';
import { makeMonsterFeature, ANIMAL_RACES, SLAVE_RACES, SUPPORTED_RACES, type MonsterAi } from '@mir2/shared/game/monsters';
import { rollMonItems, type UserItem } from '@mir2/shared/game/spawns';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_DISAPPEAR, SM_TURN } from '@mir2/shared/protocol/idents';
import { bankersRound, loByte } from '@mir2/shared/util/delphi';
import type { MonsterDef } from '../data/gameData';
import { actorMessage, walkTo } from './actions';
import { attackDir, attackDirTo, isProperTarget } from './attack';
import type { GameContext, TaoistOptions } from './context';
import { Creature } from './creature';
import type { Envir } from './envir';
import { incHealthSpellRun } from './consume';
import { baseRun, type LifeHost } from './life';
import {
  applyCreateRaceRolls, handleCustomAttack, initMonsterDefaults, preRunMonsterAi, syncStructureCells,
} from './monsterAi';
import { statusRun } from './status';
import { breakHolySeize } from './events';
import { FLOW_UNKNOWN } from './siegeFlow';
import { Player } from './player';

/** ObjMon.pas:252-255 TMonster: view range 5, Run every 250 ms. */
export const MONSTER_VIEW_RANGE = 5;
export const MONSTER_RUN_MS = 250;
/** M2Share.pas:2202 nProcessMonsterInterval (GeeM2 !setup.txt:1037): with nobody in view a monster runs every 3rd time. */
export const PROCESS_MONSTER_INTERVAL = 2;
/** TMonster.Think (ObjMon.pas:359-381) every 3 s. */
export const THINK_MS = 3000;

export class Monster extends Creature {
  readonly ai: MonsterAi;
  readonly animal: boolean;
  coolEye = false;
  /** m_nGold and m_ItemList: rolled at spawn (MonGetRandomItems), dropped on death. */
  gold = 0;
  items: UserItem[] = [];
  /** The mongen line this monster belongs to (null for test spawns). */
  genLine: number | null = null;
  // Scheduling (UsrEngn.pas:1205-1235).
  runTick: number;
  searchTick: number;
  searchTime = 3000;
  processRunCount = 0;
  visibleActive = false;
  /** m_VisibleActors: the players in view range at the last SearchViewRange. */
  visible: Creature[] = [];
  // TMonster.Run state.
  walkTick: number;
  hitTick: number;
  walkCount = 0;
  walkWaitLocked = false;
  walkWaitTick = 0;
  thinkTick: number;
  dupMode = false;
  searchEnemyTick: number;
  targetX = -1;
  targetY = -1;
  /** RM_STRUCK messages waiting for the next Run (TAnimalObject.Operate). */
  readonly struckQueue: Creature[] = [];
  // Slaves (MakeSlave ObjBase.pas:7159-7186, MagTamming Magic.pas:773-900).
  /** m_btSlaveMakeLevel (the skill level that made it) and m_btSlaveExpLevel. */
  slaveMakeLevel = 0;
  slaveExpLevel = 0;
  /** Not Delphi (MIR2_SUMMON_DC_MULT): DC multiplier for taoist summons, kept across recalcAbility and morphShinsu. */
  slaveDcMult = 1;
  /** m_dwMasterRoyaltyTick: the slave turns wild after this time (10 days for summons). */
  masterRoyaltyTick = 0;
  /** m_boNoTame: a tamed monster cannot be tamed again. */
  noTame = false;
  /** m_nWalkSpeed / m_nNextHitTime when a slave class changes them (null = the Monster row). */
  walkSpeedMs: number | null = null;
  nextHitMs: number | null = null;
  // M6 race AI state
  viewRange = MONSTER_VIEW_RANGE;
  stickMode = false;
  stoneMode = false;
  fixedHideMode = false;
  reviveCount = 0;
  reviveAt = 0;
  revivedOnce = false;
  doorOpen = false;
  doorCellsBlocked = false;
  spawnTick = 0;
  children: Monster[] = [];
  axeCount = 0;
  cowRageTick = 0;
  cowTeleTick = 0;
  cowHpPhase = 0;
  cowRageMode: 0 | 1 | 2 = 0;
  digHideTick = 0;
  scultureCallHp = 0;
  elfIdleTick = 0;
  guardHome: { x: number; y: number; dir: number } | null = null;
  castleOwned = false;
  /** Not Delphi (怪物攻城, monsterSiege.ts): a siege monster marches to its town's safe point and is removed at the end. */
  isSiegeMonster = false;
  /** The town key of a siege monster (monsterSiegeConfig.ts). */
  siegeTown: string | null = null;
  /** With no target, look for one this often (TAnimalObject.Run: 1 s; siege monsters: monsterSiegeConfig searchMs). */
  idleSearchMs = 1000;
  /** With a target, look for a nearer one this often (TAnimalObject.Run: 8 s; siege monsters: retargetMs). */
  retargetMs = 8000;
  /** The cell a siege monster walks to while it roams its town's safe zone (null = pick one). */
  private siegeRoam: { x: number; y: number } | null = null;

  constructor(id: number, readonly def: MonsterDef, envir: Envir<Creature>, x: number, y: number, dir: number, now: number) {
    super(id, envir, x, y, dir, now);
    const ai = SUPPORTED_RACES.get(def.race) ?? (SLAVE_RACES.has(def.race) ? 'passive' : undefined);
    if (!ai) throw new Error(`monster ${def.name}: race ${def.race} is not supported`);
    this.ai = ai;
    this.animal = ANIMAL_RACES.has(def.race);
    // UsrEngn.pas:2578-2611 MonInitialize.
    this.level = def.level;
    this.hp = this.maxHp = def.hp;
    this.mp = 0;
    this.maxMp = def.mp;
    this.ac = { lo: def.ac, hi: def.ac };
    this.mac = { lo: def.mac, hi: def.mac };
    this.dc = { lo: def.dc, hi: def.dcMax };
    this.hitPoint = def.hit;
    this.speedPoint = def.speed;
    this.runTick = now;
    this.searchTick = now;
    this.walkTick = now;
    this.hitTick = now;
    this.thinkTick = now;
    this.searchEnemyTick = now;
    this.spawnTick = now;
    this.cowTeleTick = now;
    this.scultureCallHp = this.hp;
    initMonsterDefaults(this, now);
    this.charStatus = charStatusOf(this.statusTimes, this.charStatusEx);
  }

  /**
   * AddBaseObject (UsrEngn.pas:1819-1953) without the placement loop: constructor timers (TAnimalObject
   * ObjBase.pas:2700-2705, TMonster ObjMon.pas:257, TATMonster ObjMon.pas:605), direction, CoolEye, drop roll.
   */
  static create(ctx: GameContext, id: number, def: MonsterDef, envir: Envir<Creature>, x: number, y: number, now: number): Monster {
    const m = new Monster(id, def, envir, x, y, 0, now);
    m.hitTick = now - ctx.rng.random(3000);
    m.walkTick = now - ctx.rng.random(3000);
    m.searchTime = 3000 + ctx.rng.random(2000);
    if (m.ai === 'aggressive') m.searchTime = ctx.rng.random(1500) + 1500;
    m.dir = ctx.rng.random(8);
    m.coolEye = m.coolEye || ctx.rng.random(100) < def.coolEye;
    applyCreateRaceRolls(m, ctx.rng);
    const lines = ctx.data.monItems.get(def.name) ?? [];
    const drops = rollMonItems(ctx.rng, lines, (n) => ctx.data.stdItems.get(n), () => ctx.nextMakeIndex());
    m.gold = drops.gold;
    m.items = drops.items;
    return m;
  }

  get exp(): number {
    return this.revivedOnce ? Math.floor(this.def.exp / 2) : this.def.exp;
  }

  onDeath(ctx: GameContext, now: number): void {
    if (this.def.race === 96 && this.reviveCount > 0) {
      this.reviveAt = now + (ctx.rng.random(20) + 4) * 1000;
    }
    if (this.def.race === 110 || this.def.race === 111) {
      syncStructureCells(this);
    }
  }

  get name(): string {
    return this.def.name;
  }

  get isPlayer(): boolean {
    return false;
  }

  get undead(): boolean {
    return this.def.undead;
  }

  /** ObjBase.pas:20071 MakeMonsterFeature(RaceImg, m_btMonsterWeapon = LoByte(MP), Appr). */
  feature(): number {
    return makeMonsterFeature(this.def.raceImg, loByte(this.def.mp), this.def.appr);
  }

  get walkSpeed(): number {
    return this.walkSpeedMs ?? this.def.walkSpeed;
  }

  get nextHitTime(): number {
    return this.nextHitMs ?? this.def.attackSpeed;
  }

  /**
   * Slave class timings for summons (TWhiteSkeleton.sub_4AAD54 ObjMon.pas:1348-1353; TElfWarriorMonster.ResetElfMon
   * ObjMon.pas:1739-1744). Not Delphi: `taoist.speed` scales walk speed; `taoist.summonAttackSpeed` (default `speed`)
   * scales attack speed. The summon of an AI bot keeps the Delphi timings.
   */
  applySlaveSpeeds(options?: TaoistOptions): void {
    const taoist = (this.master as { bot?: boolean } | null)?.bot ? undefined : options;
    if (this.def.race === 100) {
      this.nextHitMs = 3000 - this.slaveMakeLevel * 600;
      this.walkSpeedMs = 1200 - this.slaveMakeLevel * 250;
    } else if (this.def.race === 113 || this.def.race === 114) {
      this.nextHitMs = 1500 - this.slaveMakeLevel * 100;
      this.walkSpeedMs = 500 - this.slaveMakeLevel * 50;
    } else {
      return;
    }
    const walkSpeed = taoist?.speed ?? 1;
    const attackSpeed = taoist?.summonAttackSpeed ?? walkSpeed;
    if (attackSpeed !== 1) this.nextHitMs = Math.round(this.nextHitMs / attackSpeed);
    if (walkSpeed !== 1) this.walkSpeedMs = Math.round(this.walkSpeedMs / walkSpeed);
  }

  /**
   * RecalcAbilitys for a monster: the Monster row, then MonsterRecalcAbilitys (ObjBase.pas:19234-19262) for the slave
   * exp level (skeleton and shinsu races: DC.hi + Round((e * 0.1 + 0.3) * 3 * e), MaxHP + Round((e * 0.1 + 0.3) *
   * MaxHP) * e; other races: DC.hi + e * 2, MaxHP min(MaxHP + e * 60, MaxHP + Round(MaxHP * 0.15) * e)), then the
   * Bless Armour / Soul Shield buffs (2 + Level div 7).
   */
  override recalcAbility(): void {
    const d = this.def;
    const e = this.slaveExpLevel;
    let dcHi = d.dcMax;
    let maxHp = d.hp;
    if (SLAVE_RACES.has(d.race) || d.race === 114) {
      dcHi = bankersRound((e * 0.1 + 0.3) * 3.0 * e + dcHi);
      if (e > 0) maxHp = bankersRound((e * 0.1 + 0.3) * d.hp) * e + d.hp;
    } else {
      dcHi = bankersRound(e * 2 + dcHi);
      maxHp = Math.min(bankersRound(d.hp + e * 60), d.hp + bankersRound(d.hp * 0.15) * e);
    }
    const dcMult = this.slaveDcMult;
    this.dc = dcMult !== 1
      ? { lo: Math.round(d.dc * dcMult), hi: Math.round(dcHi * dcMult) }
      : { lo: d.dc, hi: dcHi };
    this.maxHp = maxHp;
    this.hp = Math.min(this.hp, maxHp);
    const buff = 2 + Math.floor(this.level / 7);
    this.ac = { lo: d.ac, hi: d.ac + (this.statusTimes[STATE_DEFENCEUP] > 0 ? buff : 0) };
    this.mac = { lo: d.mac, hi: d.mac + (this.statusTimes[STATE_MAGDEFENCEUP] > 0 ? buff : 0) };
  }

  override onStruck(_ctx: GameContext, attacker: Creature): void {
    this.struckQueue.push(attacker);
  }

  /**
   * SearchViewRange for a monster (ObjBase.pas:19812-19975): only players are listed (M2 shortcut; hidden players stay
   * listed so visibleActive remains true), and a slave lists every creature (it fights monsters).
   */
  searchViewRange(): void {
    this.visible = [];
    for (const o of this.envir.objectsInRange(this.x, this.y, this.viewRange)) {
      if (o.ghost || o === this) continue;
      if (o instanceof Player || this.master || this.def.race === 11 || this.def.race === 12 || this.def.race === 112) {
        this.visible.push(o);
      }
    }
    this.visibleActive = this.visible.length > 0;
  }

  /**
   * TAnimalObject.SearchTarget (ObjBase.pas:22667-22692): the nearest proper target by |dx| + |dy|; ignores hidden
   * creatures (`m_boHideMode` / `STATE_TRANSPARENT`) unless `m_boCoolEye` is set (22680).
   */
  searchTarget(now: number, ctx?: GameContext): void {
    let best: Creature | null = null;
    let bestDist = 999;
    for (const o of this.visible) {
      const hidden = o.hideMode || o.statusTimes[STATE_TRANSPARENT] > 0;
      if (o.death || !isProperTarget(this, o, now, ctx) || (hidden && !this.coolEye)) continue;
      const d = Math.abs(this.x - o.x) + Math.abs(this.y - o.y);
      if (d < bestDist) {
        bestDist = d;
        best = o;
      }
    }
    if (best) this.setTarget(best, now);
  }

  /** TAnimalObject.Struck (ObjBase.pas:2794-2816). The meat-quality loss of animals is for butchering (M5). */
  struck(ctx: GameContext, hiter: Creature, now: number): void {
    this.struckTick = now;
    if (this.target === null || attackDirTo(this, this.target) !== null || ctx.rng.random(6) === 0) {
      if (isProperTarget(this, hiter, now, ctx)) this.setTarget(hiter, now);
    }
    this.hitTick += 150 - Math.min(130, this.level * 4);
  }

  /** TurnTo: face dir and send RM_TURN. */
  turnTo(ctx: GameContext, dir: number): void {
    this.dir = dir;
    ctx.sendRef(this, actorMessage(SM_TURN, this));
  }

  /** TMonster.Think (ObjMon.pas:359-381): every 3 s check for a shared cell and drop an improper target. */
  private think(ctx: GameContext, now: number): boolean {
    if (now - this.thinkTick > THINK_MS) {
      this.thinkTick = now;
      if (this.envir.objectsAt(this.x, this.y).filter((o) => !o.death).length >= 2) this.dupMode = true;
      if (!isProperTarget(this, this.target, now, ctx)) this.target = null;
    }
    if (this.dupMode && !this.stickMode) {
      const ox = this.x;
      const oy = this.y;
      walkTo(ctx, this, ctx.rng.random(8));
      if (ox !== this.x || oy !== this.y) {
        this.dupMode = false;
        return true;
      }
    }
    return false;
  }

  /** TMonster.AttackTarget (ObjMon.pas:383-413). */
  private attackTarget(ctx: GameContext, now: number): boolean {
    const t = this.target;
    if (!t) return false;
    const dir = attackDirTo(this, t);
    if (dir !== null) {
      if (now - this.hitTick > this.nextHitTime) {
        this.hitTick = now;
        this.targetFocusTick = now;
        attackDir(ctx, this, t, 0, dir, now);
        breakHolySeize(this); // ObjMon.pas:397
      }
      return true;
    }
    if (t.envir === this.envir) {
      this.targetX = t.x;
      this.targetY = t.y;
    } else {
      this.target = null;
    }
    return false;
  }

  /** TAnimalObject.GotoTargetXY (ObjBase.pas:2709-2759): one greedy step, turning if blocked. */
  gotoTargetXY(ctx: GameContext): void {
    if (this.x === this.targetX && this.y === this.targetY) return;
    const tx = this.targetX;
    const ty = this.targetY;
    let dir = 4;
    if (tx > this.x) dir = ty > this.y ? 3 : ty < this.y ? 1 : 2;
    else if (tx < this.x) dir = ty > this.y ? 5 : ty < this.y ? 7 : 6;
    else if (ty > this.y) dir = 4;
    else if (ty < this.y) dir = 0;
    const ox = this.x;
    const oy = this.y;
    walkTo(ctx, this, dir);
    const n20 = ctx.rng.random(3);
    for (let i = 0; i < 8; i++) {
      if (ox !== this.x || oy !== this.y) break;
      if (n20 !== 0) dir++;
      else if (dir > 0) dir--;
      else dir = 7;
      if (dir > 7) dir = 0;
      walkTo(ctx, this, dir);
    }
  }

  /** TAnimalObject.Wondering (ObjBase.pas:22723-22728). */
  private wondering(ctx: GameContext): void {
    if (ctx.rng.random(20) === 0) {
      if (ctx.rng.random(4) === 1) this.turnTo(ctx, ctx.rng.random(8));
      else walkTo(ctx, this, this.dir);
    }
  }

  /** TATMonster.Run + TMonster.Run (ObjMon.pas:614-632, 415-529), then TBaseObject.Run (messages, then life). */
  run(ctx: GameContext, host: LifeHost, now: number): void {
    if (this.master && this.masterGone(host, now)) return;
    const customHandled = preRunMonsterAi(ctx, this, now);
    if (!customHandled && (this.ai === 'aggressive' || this.master || this.isSiegeMonster) && !this.death && !this.ghost) {
      const since = now - this.searchEnemyTick;
      if (since > this.retargetMs || (since > this.idleSearchMs && this.target === null)) {
        this.searchEnemyTick = now;
        this.searchTarget(now, ctx);
      }
    }
    if (!customHandled && !this.ghost && !this.death) this.act(ctx, now);
    for (const hiter of this.struckQueue.splice(0)) {
      this.setLastHiter(hiter, now);
      this.struck(ctx, hiter, now);
      breakHolySeize(this); // TAnimalObject.Operate RM_STRUCK (ObjBase.pas:2770)
    }
    // TBaseObject.Run (ObjBase.pas:4020-4023): the hold ends after its time.
    if (this.holySeize && now - this.holySeizeTick > this.holySeizeMs) breakHolySeize(this);
    incHealthSpellRun(this, now);
    statusRun(ctx, this, now);
    baseRun(host, this, now);
  }

  /**
   * TBaseObject.Run (ObjBase.pas:3966-3999, 4011-4017): a slave dies 1 s after its master died and vanishes 1 s after
   * its master left the world (MasterDieMutiny is off); a dead or ghost slave leaves its master's list.
   */
  private masterGone(host: LifeHost, now: number): boolean {
    const master = this.master!;
    if (this.death || this.ghost) {
      const i = master.slaves.indexOf(this);
      if (i >= 0) master.slaves.splice(i, 1);
      return false;
    }
    if (master.death && now - master.deathTick > 1000) this.hp = 0;
    if (master.ghost && now - master.ghostTick > 1000) {
      const i = master.slaves.indexOf(this);
      if (i >= 0) master.slaves.splice(i, 1);
      host.makeGhost(this, now);
      return true;
    }
    return false;
  }

  /**
   * TMonster.Run slave part (ObjMon.pas:466-494): without a target it heads for the cell behind its master (or stays
   * when that cell is taken and it is near); farther than 20 cells (or on another map) it jumps there, unless the
   * slaves rest (@Rest).
   */
  private followMaster(ctx: GameContext): void {
    const master = this.master!;
    if (!this.target) {
      const back = backPos(master.x, master.y, master.dir);
      if (Math.abs(this.targetX - back.x) > 1 || Math.abs(this.targetY - back.y) > 1) {
        this.targetX = back.x;
        this.targetY = back.y;
        if (master.envir === this.envir && Math.abs(this.x - back.x) <= 2 && Math.abs(this.y - back.y) <= 2 &&
            this.envir.objectsAt(back.x, back.y).some((o) => !o.death)) {
          this.targetX = this.x;
          this.targetY = this.y;
        }
      }
    }
    const crossMap = master.envir !== this.envir;
    // ObjMon.pas:489: a resting slave (master's m_boSlaveRelax) does not jump to its master.
    if (!master.slaveRelax && (crossMap || Math.abs(this.x - master.x) > 20 || Math.abs(this.y - master.y) > 20)) {
      // SpaceMove(master map, targetX, targetY): viewers forget it, it appears at the new cell.
      const dest = master.envir;
      const tx = crossMap || this.targetX === -1 ? master.x : this.targetX;
      const ty = crossMap || this.targetY === -1 ? master.y : this.targetY;
      const cell = getRandXY(ctx.rng.random, dest.width, dest.height, tx, ty, (x, y) => dest.canWalk(x, y));
      if (cell) {
        ctx.sendRef(this, makeMessage(SM_DISAPPEAR, { recog: this.id }));
        if (crossMap) {
          this.envir.remove(this);
          this.envir = dest;
          dest.add(this);
          this.visible = [];
          this.visibleActive = false;
          this.target = null;
          const back = backPos(master.x, master.y, master.dir);
          this.targetX = back.x;
          this.targetY = back.y;
        }
        dest.relocate(this, cell.x, cell.y);
        ctx.sendRef(this, actorMessage(SM_TURN, this));
      }
    }
  }

  /**
   * Not Delphi (怪物攻城): with no target a siege monster never idles. It follows its town's flow field to the safe
   * point (through the gates), goes straight there when it is outside the field, and roams the safe zone when it is
   * near the point.
   */
  private siegeMarch(ctx: GameContext): void {
    const goal = this.siegeTown ? ctx.siegeGoal?.(this.siegeTown) : null;
    if (!goal || goal.map !== this.envir.name) {
      this.wondering(ctx);
      return;
    }
    const d = goal.flow.dist(this.x, this.y);
    if (d === FLOW_UNKNOWN) {
      this.targetX = goal.flow.cx;
      this.targetY = goal.flow.cy;
      this.gotoTargetXY(ctx);
      return;
    }
    if (d <= goal.arrive) {
      const r = this.siegeRoam;
      if (!r || (Math.abs(this.x - r.x) <= 1 && Math.abs(this.y - r.y) <= 1) || ctx.rng.random(12) === 0) {
        const span = goal.roam * 2 + 1;
        this.siegeRoam = { x: goal.flow.cx - goal.roam + ctx.rng.random(span), y: goal.flow.cy - goal.roam + ctx.rng.random(span) };
      }
      this.targetX = this.siegeRoam!.x;
      this.targetY = this.siegeRoam!.y;
      this.gotoTargetXY(ctx);
      return;
    }
    this.siegeRoam = null;
    const dir = goal.flow.nextDir(this.x, this.y, (x, y) => this.envir.canWalk(x, y), (n) => ctx.rng.random(n));
    if (dir !== null) walkTo(ctx, this, dir);
  }

  private act(ctx: GameContext, now: number): void {
    if (this.statusTimes[POISON_STONE] > 0) return;
    if (this.think(ctx, now)) return;
    if (this.walkWaitLocked && now - this.walkWaitTick > this.def.walkWait) this.walkWaitLocked = false;
    if (this.walkWaitLocked || !(now - this.walkTick > this.walkSpeed)) return;
    this.walkTick = now;
    this.walkCount++;
    if (this.walkCount > this.def.walkStep) {
      this.walkCount = 0;
      this.walkWaitLocked = true;
      this.walkWaitTick = now;
    }
    if (this.target) {
      if (handleCustomAttack(ctx, this, this.target, now) || this.attackTarget(ctx, now)) return;
    } else {
      this.targetX = -1;
    }
    if (this.master) {
      this.followMaster(ctx);
      // ObjMon.pas:506-514: a resting slave hits a target it has (above), else holds its place (no walk, no wander).
      if (this.master.slaveRelax) return;
    }
    if (this.stickMode) return;
    if (!this.target && this.isSiegeMonster) {
      this.siegeMarch(ctx);
      return;
    }
    if (this.targetX !== -1) this.gotoTargetXY(ctx);
    else if (!this.target) this.wondering(ctx);
  }
}

/** ProcessMonsters inner loop (UsrEngn.pas:1205-1235, NEWMONSTERMODE): one monster, called every tick. */
export function processMonster(ctx: GameContext, host: LifeHost, m: Monster, now: number): void {
  if (m.ghost || !(now - m.runTick > MONSTER_RUN_MS)) return;
  m.runTick = now;
  if (now - m.searchTick > m.searchTime) {
    m.searchTick = now;
    m.searchViewRange();
  }
  // A siege monster marches with nobody in view, so it runs every time.
  if (!m.visibleActive && !m.isSiegeMonster && m.processRunCount < PROCESS_MONSTER_INTERVAL) {
    m.processRunCount++;
    return;
  }
  m.processRunCount = 0;
  m.run(ctx, host, now);
}
