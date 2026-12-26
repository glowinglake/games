// The window.__mir2 debug hook of the game client (packages/client/src/game/gameApp.ts), for the e2e tests.
export interface DebugActor {
  id: number;
  name: string;
  x: number;
  y: number;
  dir: number;
  action: string;
  race: number;
  dead: boolean;
  hp: number;
  maxHp: number;
  status: number;
  openHealth: boolean;
  feature: number;
  nameColor: number;
}
export interface DebugItem { id: number; x: number; y: number; looks: number; name: string }
export interface DebugStatus {
  level: number; exp: number; maxExp: number; hp: number; maxHp: number; mp: number; maxMp: number; gold: number; bag: string[];
  ac: { lo: number; hi: number }; dc: { lo: number; hi: number }; weight: number; wearWeight: number; handWeight: number;
}
export interface DebugBagItem { slot: number; name: string; makeIndex: number; stdMode: number; dura: number; duraMax: number }
export interface DebugRect { x: number; y: number; w: number; h: number }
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
export interface DebugMerchantLink { name: string; text: string; cmd: string }
export interface DebugMerchant { open: boolean; npcId: number; npcName: string; text: string; links: DebugMerchantLink[] }
export interface DebugMenuRow { index: number; name: string; priceText: string; duraText: string; subMenu: boolean; selected: boolean }
export interface DebugGroup { allow: boolean; members: string[] }
export interface DebugBubble { id: number; name: string; text: string }
export interface DebugDealState {
  open: boolean;
  partnerName: string;
  myGold: number;
  remoteGold: number;
  confirmed: boolean;
  myItems: string[];
  remoteItems: string[];
}
export interface DebugGuildState {
  open: boolean;
  guildName: string;
  isMaster: boolean;
  tab: 'home' | 'members' | 'chat';
  notices: string[];
  warGuilds: string[];
  allyGuilds: string[];
  ranks: { rankNo: number; rankName: string; members: string[] }[];
  lines: string[];
}
export interface DebugMiniMapState { visible: boolean; mode: 0 | 1 | 2; mapIndex: number; full: boolean; gates: number; gateTitles: string[]; bosses: number; bossTitles: string[] }
export interface DebugUserState { name: string; guild: string; items: (string | null)[] }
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
export interface DebugSkillFlags { pwr: boolean; lng: boolean; wid: boolean; fir: boolean }
export interface DebugMagicEffect {
  effectType: number;
  effect: number;
  phase: 'fly' | 'boom';
  x: number;
  y: number;
  targetId: number;
}
export interface DebugGroundEvent { id: number; type: number; x: number; y: number }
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
  mapPosition(): string;
  attackMode(): string;
  /** Text of the open intro message box, or null. */
  msgBox(): string | null;
  /** Character list on the select scene (empty on other scenes). */
  introChars(): { name: string; job: number; sex: number; level: number; selected: boolean }[];
}
declare global {
  interface Window { __mir2?: Mir2Debug }
}
