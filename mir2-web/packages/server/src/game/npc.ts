// Non-player NPCs (TNormNpc subset, M2Server/ObjNpc.pas:4157-4164, 5646-5670, 8428-8670) and per-player script session state.
import { makeMonsterFeature } from '@mir2/shared/game/monsters';
import type { ParsedScript } from '@mir2/shared/game/npcScript';
import { parseDialogLines } from '@mir2/shared/game/shop';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { RCC_MERCHANT, SM_HIT, SM_TURN } from '@mir2/shared/protocol/idents';
import { OBJECT_RUN_MS } from '../config';
import { actorMessage } from './actions';
import type { GameContext } from './context';
import { Creature } from './creature';
import type { Envir } from './envir';

export interface NpcSessionState {
  npcId: number;
  canJumpLabels: Set<string>;
  lastLabel: string;
  goBackLabel: string;
  scriptLabel: string;
  gotoCount: number;
  /** P0..P9 session integers (PlayObject.m_nVal[0..9]), reset when talking to a different NPC. */
  pVars: number[];
  /** N0.. dynamic integer variables. */
  nVars: Map<number, number>;
  /** S0.. dynamic string variables. */
  sVars: Map<number, string>;
}

export function createNpcSessionState(): NpcSessionState {
  return {
    npcId: 0,
    canJumpLabels: new Set<string>(),
    lastLabel: '',
    goBackLabel: '',
    scriptLabel: '',
    gotoCount: 0,
    pVars: new Array<number>(10).fill(0),
    nVars: new Map<number, number>(),
    sVars: new Map<number, string>(),
  };
}

/**
 * ObjNpc.pas:8457-8462: when talking to a different NPC, bind `npcId` and clear `pVars` (`m_nVal`).
 */
export function ensureNpcSession(state: NpcSessionState, npcId: number): void {
  if (state.npcId !== npcId) {
    state.npcId = npcId;
    state.pVars.fill(0);
    state.canJumpLabels.clear();
    state.lastLabel = '';
    state.goBackLabel = '';
    state.scriptLabel = '';
    state.gotoCount = 0;
  }
}

/**
 * ObjBase.pas:25372-25399 TPlayObject.GetScriptLabel: extracts clickable `<caption/@label>` link targets
 * from rendered dialog text, normalized to lowercase.
 */
export function extractJumpLabels(sayText: string): Set<string> {
  const labels = new Set<string>();
  for (const line of parseDialogLines(sayText)) {
    for (const seg of line) {
      if (seg.cmd && seg.cmd.trim() !== '') labels.add(seg.cmd.trim().toLowerCase());
    }
  }
  return labels;
}

/**
 * M2Server/ObjNpc.pas:5646-5670 TNormNpc + ObjBase.pas:20069 GetFeature.
 * Static script/town NPC placed on a map; `TMerchant` subclasses this with shop inventory and RPCs.
 */
export class Npc extends Creature {
  runTick = 0;

  constructor(
    id: number,
    readonly npcName: string,
    envir: Envir<Creature>,
    x: number,
    y: number,
    dir: number,
    readonly appr: number,
    readonly script: ParsedScript,
    readonly isMerchant: boolean,
    now = 0,
    readonly npcType = 0,
  ) {
    super(id, envir, x, y, dir, now);
    // ObjNpc.pas:5652 TNormNpc.Create
    this.antiPoison = 99;
  }

  get name(): string {
    return this.npcName;
  }

  get isPlayer(): boolean {
    return false;
  }

  /** ObjBase.pas:21335 RC_NPC: static NPCs are invulnerable to combat and magic. */
  override get isNpc(): boolean {
    return true;
  }

  get undead(): boolean {
    return false;
  }

  /** ObjBase.pas:20069 GetFeature -> MakeMonsterFeature(RCC_MERCHANT, 0, m_wAppr). */
  feature(): number {
    return makeMonsterFeature(RCC_MERCHANT, 0, this.appr);
  }

  /**
   * ObjNpc.pas:1633-1639 TMerchant.Run: every 250 ms (`OBJECT_RUN_MS`), 1/50 chance to turn to a random direction
   * (`SM_TURN`), else 1/50 chance to swing (`SM_HIT`).
   */
  runIdle(ctx: GameContext, now: number): void {
    if (now - this.runTick < OBJECT_RUN_MS) return;
    this.runTick = now;
    if (ctx.rng.random(50) === 0) {
      this.dir = ctx.rng.random(8);
      ctx.sendRef(this, actorMessage(SM_TURN, this));
    } else if (ctx.rng.random(50) === 0) {
      ctx.sendRef(this, makeMessage(SM_HIT, { recog: this.id, param: this.x, tag: this.y, series: this.dir }));
    }
  }
}
