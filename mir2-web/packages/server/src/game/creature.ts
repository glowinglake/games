// The common part of players and monsters (TBaseObject subset, M2Server/ObjBase.pas).
import type { Range } from '@mir2/shared/game/combat';
import { POISON_DAMAGEARMOR, RED_POISON_RATE, STATUS_SLOTS } from '@mir2/shared/game/magic';
import { bankersRound } from '@mir2/shared/util/delphi';
import type { GameContext } from './context';
import type { Envir } from './envir';

export abstract class Creature {
  /** Not Delphi (speed): the add order in the current map (Envir.add sets it; declared here for a stable shape). */
  envSeq = 0;
  /** m_boDeath, m_dwDeathTick, m_boGhost, m_dwGhostTick. */
  death = false;
  deathTick = 0;
  ghost = false;
  ghostTick = 0;
  level = 1;
  hp = 1;
  mp = 0;
  maxHp = 1;
  maxMp = 0;
  ac: Range = { lo: 0, hi: 0 };
  mac: Range = { lo: 0, hi: 0 };
  dc: Range = { lo: 0, hi: 0 };
  /** m_btHitPoint (accuracy) and m_btSpeedPoint (agility). */
  hitPoint = 5;
  speedPoint = 15;
  luck = 0;
  /** m_AddAbil.btUndead: extra damage on undead targets (holy weapon, GetHitStruckDamage ObjBase.pas:22414-22439). */
  undeadBonus = 0;
  /** m_LastHiter (30 s), m_ExpHitter (first hitter, 6 s window), m_TargetCret (ObjBase.pas:3886-3920, 21205-21217). */
  lastHiter: Creature | null = null;
  lastHiterTick = 0;
  expHitter: Creature | null = null;
  expHitterTick = 0;
  target: Creature | null = null;
  targetFocusTick = 0;
  /** m_nHealthTick / m_nSpellTick (in 20 ms units) and m_dwHPMPTick (TBaseObject.Run 3724-3760). */
  healthTick = 0;
  spellTick = 0;
  hpmpTick: number;
  /** m_dwStruckTick. */
  struckTick = Number.NEGATIVE_INFINITY;
  /** m_nHitSpeed (players: RecalcAbilitys; monsters 0). SM_CHARSTATUSCHANGED Series. */
  hitSpeed = 0;
  /** m_nAntiMagic: a bolt passes when antiMagic <= Random(10) (players: RecalcAbilitys; monsters 0). */
  antiMagic = 0;
  /** m_btAntiPoison: Poisoning lands when Random(antiPoison + 7) <= 6 (players: RecalcAbilitys; monsters 0). */
  antiPoison = 0;
  /** m_boTransparent: set by Hide; a walk then ends the hide (ObjBase.pas:2061). */
  transparent = false;
  /** m_boShowHP, m_dwShowHPTick, m_dwShowHPInterval (Spiritual Revelation). */
  showHp = false;
  showHpTick = 0;
  showHpMs = 0;
  // M4 status (TBaseObject, Common/Grobal2.pas:75, 828): remaining seconds per slot and the last 1-s decrement tick.
  readonly statusTimes: number[] = new Array<number>(STATUS_SLOTS).fill(0);
  readonly statusTicks: number[] = new Array<number>(STATUS_SLOTS).fill(0);
  /** m_nCharStatus: the last GetCharStatus value sent to clients. */
  charStatus = 0;
  /** m_nCharStatusEx: STATE_OPENHEATH and friends (low 20 bits). */
  charStatusEx = 0;
  /** m_btGreenPoisoningPoint and m_dwPoisoningTick (ObjBase.pas:4265-4290). */
  greenPoisonPoint = 0;
  poisonTick: number;
  /** m_boAbilMagBubbleDefence / m_btMagBubbleDefenceLevel (Magic Shield). */
  bubble = false;
  bubbleLevel = 0;
  /** Not Delphi (CM_SHIELD_LOCK): a running Magic Shield neither counts down nor loses time to hits. */
  bubbleLock = false;
  /** m_boHideMode (Hide, ObjBase.pas:2061 WalkTo ends it). */
  hideMode = false;
  /** m_boHolySeize, m_dwHolySeizeTick, m_dwHolySeizeInterval (Trap Hexagon freeze, OpenHolySeizeMode). */
  holySeize = false;
  holySeizeTick = 0;
  holySeizeMs = 0;
  /** Heal-over-time pools (ObjBase.pas:3780-3855): potions (players) and Healing (m_nIncHealing, all creatures). */
  incHealth = 0;
  incSpell = 0;
  incHealing = 0;
  perHealth = 5;
  perSpell = 5;
  perHealing = 5;
  /** m_dwIncHealthSpellTick. */
  incHealthSpellTick: number;
  /** m_Master (a summoned or tamed monster) and m_SlaveList. */
  master: Creature | null = null;
  readonly slaves: Creature[] = [];
  /** m_boSlaveRelax (ObjBase.pas:166): the slaves rest (@Rest, Ctrl+A): they hold their place, no follow, no jump. */
  slaveRelax = false;

  constructor(
    readonly id: number,
    public envir: Envir<Creature>,
    public x: number,
    public y: number,
    public dir: number,
    now: number,
  ) {
    this.hpmpTick = now;
    this.poisonTick = now;
    this.incHealthSpellTick = now;
  }

  abstract get name(): string;
  abstract get isPlayer(): boolean;
  /** ObjBase.pas:21335 RC_NPC: NPCs cannot be attacked or damaged. */
  get isNpc(): boolean {
    return false;
  }
  /** Monster.Undead = 1 (LA_UNDEAD). */
  abstract get undead(): boolean;
  abstract feature(): number;

  /** RM_STRUCK addressed to this object (players: ObjBase.pas:5470-5490; monsters: TAnimalObject.Operate 2761-2786). */
  onStruck(_ctx: GameContext, _attacker: Creature, _now: number): void {}

  /** ObjBase.pas:21205-21217 SetLastHiter. */
  setLastHiter(c: Creature, now: number): void {
    this.lastHiter = c;
    this.lastHiterTick = now;
    if (this.expHitter === null) {
      this.expHitter = c;
      this.expHitterTick = now;
    } else if (this.expHitter === c) {
      this.expHitterTick = now;
    }
  }

  /** ObjBase.pas:21929-21933 SetTargetCreat. */
  setTarget(c: Creature, now: number): void {
    this.target = c;
    this.targetFocusTick = now;
  }

  /** ObjBase.pas:2451-2488 DamageHealth (MagicShield is M4) and ObjBase.pas:21335 RC_NPC invulnerability. */
  damageHealth(damage: number): void {
    if (this.isNpc) return;
    if (damage > 0) this.hp = Math.max(0, this.hp - damage);
    else this.hp = Math.min(this.maxHp, this.hp - damage);
  }

  /** RecalcAbilitys; players override it (the buffs of Soul Shield / Bless Armour need it). */
  recalcAbility(): void {}

  /**
   * StruckDamage (ObjBase.pas:22458-22470) without the armour wear: red poison multiplies the damage by 1.2
   * (nPosionDamagarmor 12 / 10), then DamageHealth.
   */
  struckDamage(damage: number): void {
    if (damage <= 0) return;
    if (this.statusTimes[POISON_DAMAGEARMOR] > 0) damage = bankersRound(damage * RED_POISON_RATE);
    this.damageHealth(damage);
  }

  /** ObjBase.pas:3615-3623 IncHealthSpell without the message (the caller sends it). */
  incHealthSpell(hp: number, mp: number): void {
    if (hp < 0 || mp < 0) return;
    this.hp = Math.min(this.maxHp, this.hp + hp);
    this.mp = Math.min(this.maxMp, this.mp + mp);
  }
}
