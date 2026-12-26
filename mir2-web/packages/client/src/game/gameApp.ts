// The game route: one connection, one scene at a time (login -> select -> play).
// Messages that arrive while a scene loads wait in a backlog. window.__mir2 exposes state for e2e tests.
import type { Application } from 'pixi.js';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import type { LibraryLoader } from '../assets/libLoader';
import type { DebugGroundEvent } from '../effects/groundEvents';
import type { DebugMagicEffect } from '../effects/magicEff';
import { Connection } from '../net/connection';
import type { DebugDealState } from '../ui/dealDlg';
import type { DebugGuildState } from '../ui/guildDlg';
import type { DebugMiniMapState } from '../ui/miniMapView';
import type { DebugUserState } from '../ui/userStateWindow';
import type { Overlay } from '../ui/overlay';

export type { DebugDealState, DebugGroundEvent, DebugGuildState, DebugMagicEffect, DebugMiniMapState, DebugUserState };

export type SceneName = 'login' | 'select' | 'play';

export interface DebugActor {
  id: number;
  name: string;
  x: number;
  y: number;
  dir: number;
  action: string;
  /** Feature race byte: 0 human, else the monster RaceImg. */
  race: number;
  dead: boolean;
  /** Last known HP (-1 = unknown). */
  hp: number;
  maxHp: number;
  status: number;
  openHealth: boolean;
  /** The feature (dress, weapon, hair, race bytes). */
  feature: number;
  /** Mir2 8-bit palette index for overhead nameplate. */
  nameColor: number;
}

export interface DebugBagItem {
  slot: number;
  name: string;
  makeIndex: number;
  stdMode: number;
  dura: number;
  duraMax: number;
}

export interface DebugItem {
  id: number;
  x: number;
  y: number;
  looks: number;
  name: string;
}

export interface DebugStatus {
  level: number;
  exp: number;
  maxExp: number;
  hp: number;
  maxHp: number;
  mp: number;
  maxMp: number;
  gold: number;
  bag: string[];
  ac: { lo: number; hi: number };
  dc: { lo: number; hi: number };
  weight: number;
  wearWeight: number;
  handWeight: number;
}

/** A rectangle in game pixels (800x600). */
export interface DebugRect {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface DebugWindows {
  bag: boolean;
  state: boolean;
  statePage: number;
  keySel: boolean;
  magicPage: number;
  merchant: boolean;
  menu: boolean;
  sell: boolean;
  group: boolean;
  deal: boolean;
  guild: boolean;
  miniMap: number;
}

export interface DebugMerchantLink {
  name: string;
  text: string;
  cmd: string;
}

export interface DebugMerchant {
  open: boolean;
  npcId: number;
  npcName: string;
  text: string;
  links: DebugMerchantLink[];
}

export interface DebugMenuRow {
  index: number;
  name: string;
  priceText: string;
  duraText: string;
  subMenu: boolean;
  selected: boolean;
}

export interface DebugGroup {
  allow: boolean;
  members: string[];
}

export interface DebugBubble {
  id: number;
  name: string;
  text: string;
}

export interface DebugMagic {
  id: number;
  name: string;
  level: number;
  curTrain: number;
  maxTrain: number | null;
  key: number;
  effectType: number;
  effect: number;
}

export interface DebugSkillFlags {
  pwr: boolean;
  lng: boolean;
  wid: boolean;
  fir: boolean;
}

/** One slot of the character select scene, for the e2e tests. */
export interface DebugIntroChar {
  name: string;
  job: number;
  sex: number;
  level: number;
  selected: boolean;
}

export interface Scene {
  readonly name: SceneName;
  enter(): Promise<void>;
  leave(): void;
  handle(m: GameMessage): void;
  debugActors?(): DebugActor[];
  debugSelf?(): DebugActor | null;
  debugItems?(): DebugItem[];
  debugStatus?(): DebugStatus | null;
  debugScreenRect?(id: number): DebugRect | null;
  debugPickAt?(x: number, y: number): number | null;
  debugChat?(): string[];
  debugBag?(): DebugBagItem[];
  debugUseItems?(): (string | null)[];
  debugUseDura?(): (number | null)[];
  debugMoving?(): string | null;
  debugWindows?(): DebugWindows;
  debugUiRect?(name: string): DebugRect | null;
  debugMagics?(): DebugMagic[];
  debugSkillFlags?(): DebugSkillFlags | null;
  debugEffects?(): DebugMagicEffect[];
  debugEvents?(): DebugGroundEvent[];
  debugSounds?(): number[];
  debugMap?(): string;
  debugMerchant?(): DebugMerchant | null;
  debugMenuRows?(): DebugMenuRow[];
  debugGroup?(): DebugGroup | null;
  debugBubbles?(): DebugBubble[];
  debugDeal?(): DebugDealState | null;
  debugGuild?(): DebugGuildState | null;
  debugMiniMap?(): DebugMiniMapState | null;
  debugUserState?(): DebugUserState | null;
  debugAreaState?(): number;
  debugMapPosition?(): string;
  debugAttackMode?(): string;
  /** Text of the open intro message box, or null. */
  debugMsgBox?(): string | null;
  /** Character list of the select scene. */
  debugIntroChars?(): DebugIntroChar[];
}

/** Read by the e2e tests (e2e/mir2Debug.ts has the same shape). */
export interface Mir2Debug {
  scene(): string;
  actors(): DebugActor[];
  self(): DebugActor | null;
  items(): DebugItem[];
  status(): DebugStatus | null;
  screenRect(id: number): DebugRect | null;
  pickAt(x: number, y: number): number | null;
  chat(): string[];
  bag(): DebugBagItem[];
  useItems(): (string | null)[];
  useDura(): (number | null)[];
  moving(): string | null;
  windows(): DebugWindows | null;
  uiRect(name: string): DebugRect | null;
  magics(): DebugMagic[];
  skillFlags(): DebugSkillFlags | null;
  effects(): DebugMagicEffect[];
  events(): DebugGroundEvent[];
  sounds(): number[];
  map(): string;
  merchant(): DebugMerchant | null;
  menuRows(): DebugMenuRow[];
  group(): DebugGroup | null;
  bubbles(): DebugBubble[];
  deal(): DebugDealState | null;
  guild(): DebugGuildState | null;
  miniMap(): DebugMiniMapState | null;
  userState(): DebugUserState | null;
  areaState(): number;
  /** Bottom-left `map title x:y` text ('' when hidden). */
  mapPosition(): string;
  attackMode(): string;
  /** Text of the open intro message box, or null. */
  msgBox(): string | null;
  /** Character list on the select scene (empty on other scenes). */
  introChars(): DebugIntroChar[];
}

export class GameApp {
  private scene: Scene | null = null;
  private switching = false;
  private readonly backlog: GameMessage[] = [];
  private conn: Connection | null = null;

  constructor(readonly pixi: Application, readonly loader: LibraryLoader, readonly overlay: Overlay) {}

  async start(first: (app: GameApp) => Scene): Promise<void> {
    this.conn = await Connection.open();
    this.conn.onMessage = (m) => this.dispatch(m);
    this.conn.onClose = () => this.overlay.notice('Disconnected from the server. Reload the page to connect again.');
    const debug: Mir2Debug = {
      scene: () => this.scene?.name ?? 'none',
      actors: () => this.scene?.debugActors?.() ?? [],
      self: () => this.scene?.debugSelf?.() ?? null,
      items: () => this.scene?.debugItems?.() ?? [],
      status: () => this.scene?.debugStatus?.() ?? null,
      screenRect: (id) => this.scene?.debugScreenRect?.(id) ?? null,
      pickAt: (x, y) => this.scene?.debugPickAt?.(x, y) ?? null,
      chat: () => this.scene?.debugChat?.() ?? [],
      bag: () => this.scene?.debugBag?.() ?? [],
      useItems: () => this.scene?.debugUseItems?.() ?? [],
      useDura: () => this.scene?.debugUseDura?.() ?? [],
      moving: () => this.scene?.debugMoving?.() ?? null,
      windows: () => this.scene?.debugWindows?.() ?? null,
      uiRect: (name) => this.scene?.debugUiRect?.(name) ?? null,
      magics: () => this.scene?.debugMagics?.() ?? [],
      skillFlags: () => this.scene?.debugSkillFlags?.() ?? null,
      effects: () => this.scene?.debugEffects?.() ?? [],
      events: () => this.scene?.debugEvents?.() ?? [],
      sounds: () => this.scene?.debugSounds?.() ?? [],
      map: () => this.scene?.debugMap?.() ?? '',
      merchant: () => this.scene?.debugMerchant?.() ?? null,
      menuRows: () => this.scene?.debugMenuRows?.() ?? [],
      group: () => this.scene?.debugGroup?.() ?? null,
      bubbles: () => this.scene?.debugBubbles?.() ?? [],
      deal: () => this.scene?.debugDeal?.() ?? null,
      guild: () => this.scene?.debugGuild?.() ?? null,
      miniMap: () => this.scene?.debugMiniMap?.() ?? null,
      userState: () => this.scene?.debugUserState?.() ?? null,
      areaState: () => this.scene?.debugAreaState?.() ?? 0,
      mapPosition: () => this.scene?.debugMapPosition?.() ?? '',
      attackMode: () => this.scene?.debugAttackMode?.() ?? '',
      msgBox: () => this.scene?.debugMsgBox?.() ?? null,
      introChars: () => this.scene?.debugIntroChars?.() ?? [],
    };
    (window as unknown as { __mir2: Mir2Debug }).__mir2 = debug;
    await this.switchTo(first(this));
  }

  send(...msgs: GameMessage[]): void {
    this.conn?.send(...msgs);
  }

  async switchTo(next: Scene): Promise<void> {
    this.switching = true;
    this.scene?.leave();
    this.scene = next;
    await next.enter();
    this.switching = false;
    while (!this.switching && this.backlog.length > 0) this.scene!.handle(this.backlog.shift()!);
  }

  private dispatch(m: GameMessage): void {
    if (this.switching || !this.scene) {
      this.backlog.push(m);
      return;
    }
    this.scene.handle(m);
  }
}
