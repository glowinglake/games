// Game screen: map, actors and ground items with the Delphi camera, the bottom bar, mouse movement with prediction,
// melee targeting and pickup; M3: bag, belt, equipment window, eating, dropping, the grey death screen and Restart;
// M4: skills, casting, projectiles/explosions, ground events, summons, warrior melee skills, status visuals and Web Audio.
// Ports: PlayScn.pas (draw order, camera, picking, NewMagic, ground events, the death colour effect 1476-1477),
// ClMain.pas (mouse and key input, UseMagic, AttackTarget, MouseTimer, ProcessActionMessages gating, ActionLock,
// ActionFailed, message handlers), FState.pas (windows, through ui/hud.ts), Actor.pas, SoundUtil.pas.
import { ColorMatrixFilter, Container, type Filter, Graphics, Rectangle, Sprite, type Ticker } from 'pixi.js';
import { backPos, DIR_DX, DIR_DY, getNextDirection } from '@mir2/shared/game/direction';
import { dressOf, raceOf, sexOfDress, weaponOf } from '@mir2/shared/game/feature';
import { U_WEAPON } from '@mir2/shared/game/items';
import {
  clientCanCast, CS_BUBBLE, CS_HIDE, isPassiveMagic, MAGIC_ATTACK_RANGE, nextTrain, SKILL_BIGCLOAK, SKILL_BIGHEALLING,
  SKILL_CLOAK, SKILL_DEJIWONHO, SKILL_FIRESWORD, SKILL_HANGMAJINBUB, SKILL_HEALLING, SKILL_MOOTEBO, SKILL_SHIELD,
} from '@mir2/shared/game/magic';
import { marketGuidePrice } from '@mir2/shared/game/marketPrices';
import { apprOf } from '@mir2/shared/game/monsters';
import { walkGridFromMap, type WalkGrid } from '@mir2/shared/game/movement';
import { castleDoorBlockedOffsets, encodeRankEditText } from '@mir2/shared/game/social';
import { parseMap } from '@mir2/shared/map/mapFile';
import {
  decodeAbility, decodeClientItem, decodeClientMagic, decodeFlyAxe, decodeGoodsList, decodeGuildHome,
  decodeGuildMemberList, decodeItemList, decodeMagicFireEx, decodeMagicList, decodeSpell, decodeStruck, decodeUseItems, decodeUserState,
  type Ability, type ClientItem, type ClientMagic,
} from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_ADDGROUPMEMBER, CM_BIGHIT, CM_CLICKNPC, CM_CREATEGROUP, CM_DEALADDITEM, CM_DEALCANCEL, CM_DEALCHGGOLD,
  CM_DEALDELITEM, CM_DEALEND, CM_DEALTRY, CM_DELGROUPMEMBER, CM_DROPGOLD, CM_DROPITEM, CM_EAT, CM_FIREHIT,
  CM_GROUPMODE, CM_GUILDADDMEMBER, CM_GUILDALLY, CM_GUILDBREAKALLY, CM_GUILDDELMEMBER, CM_GUILDHOME, CM_GUILDMEMBERLIST,
  CM_GUILDUPDATENOTICE, CM_GUILDUPDATERANKINFO, CM_HEAVYHIT, CM_HIT, CM_LONGHIT, CM_MAGICKEYCHANGE,
  CM_MERCHANTDLGSELECT, CM_MERCHANTQUERYREPAIRCOST, CM_MERCHANTQUERYSELLPRICE, CM_OPENGUILDDLG, CM_PICKUP,
  CM_POWERHIT, CM_QUERYCHR, CM_RUN, CM_SAY, CM_SOFTCLOSE, CM_SPELL, CM_TAKEOFFITEM, CM_TAKEONITEM, CM_TURN,
  CM_USERBUYITEM, CM_USERGETDETAILITEM, CM_USERMAKEDRUGITEM, CM_USERREPAIRITEM, CM_USERSELLITEM, CM_USERSTORAGEITEM,
  CM_USERTAKEBACKSTORAGEITEM, CM_WALK, CM_QUERYUSERSTATE, CM_WANTMINIMAP, CM_WIDEHIT, RCC_MERCHANT, SKILL_FLAG_FIR, SKILL_FLAG_LNG,
  SKILL_FLAG_PWR, SKILL_FLAG_ULNG, SKILL_FLAG_UWID, SKILL_FLAG_WID, SM_716, SM_ABILITY, SM_ACTION_FAIL,
  SM_ACTION_GOOD, SM_ADDITEM, SM_ADDMAGIC, SM_ALIVE, SM_AREASTATE, SM_BACKSTEP, SM_BAGITEMS, SM_BIGHIT,
  SM_BUILDGUILD_FAIL, SM_BUILDGUILD_OK, SM_MAPDESCRIPTION, SM_SERVERCONFIG, SM_BUYITEM_FAIL, SM_BUYITEM_SUCCESS, SM_CHANGEGUILDNAME, SM_CHANGEMAP,
  SM_CHANGENAMECOLOR, SM_CHARSTATUSCHANGED, SM_CLOSEHEALTH, SM_CREATEGROUP_FAIL, SM_CREATEGROUP_OK, SM_DEALADDITEM_FAIL,
  SM_DEALADDITEM_OK, SM_DEALCANCEL, SM_DEALCHGGOLD_FAIL, SM_DEALCHGGOLD_OK, SM_DEALDELITEM_FAIL, SM_DEALDELITEM_OK,
  SM_DEALMENU, SM_DEALREMOTEADDITEM, SM_DEALREMOTECHGGOLD, SM_DEALREMOTEDELITEM, SM_DEALSUCCESS, SM_DEALTRY_FAIL,
  SM_DEATH, SM_DELITEM, SM_DELITEMS, SM_DELMAGIC, SM_DIGDOWN, SM_DIGUP, SM_DISAPPEAR, SM_DROPITEM_FAIL,
  SM_DROPITEM_SUCCESS, SM_DURACHANGE, SM_EAT_FAIL, SM_EAT_OK, SM_FEATURECHANGED, SM_FIREHIT, SM_FLYAXE, SM_GOLDCHANGED,
  SM_GROUPADDMEM_FAIL, SM_GROUPADDMEM_OK, SM_GROUPCANCEL, SM_GROUPDELMEM_FAIL, SM_GROUPDELMEM_OK, SM_GROUPMEMBERS,
  SM_GROUPMODECHANGED, SM_GUILDADDMEMBER_FAIL, SM_GUILDADDMEMBER_OK, SM_GUILDBREAKALLY_FAIL, SM_GUILDBREAKALLY_OK,
  SM_GUILDDELMEMBER_FAIL, SM_GUILDDELMEMBER_OK, SM_GUILDMAKEALLY_FAIL, SM_GUILDMAKEALLY_OK, SM_GUILDMESSAGE,
  SM_GUILDRANKUPDATE_FAIL, SM_HEALTHSPELLCHANGED, SM_HEAR, SM_HEAVYHIT, SM_HIDEEVENT, SM_HIT, SM_ITEMHIDE, SM_ITEMSHOW,
  SM_LEVELUP, SM_LIGHTING, SM_LOGON, SM_LONGHIT, SM_MAGIC_LVEXP, SM_MAGICFIRE, SM_MAGICFIRE_FAIL, SM_MENU_OK,
  SM_MERCHANTDLGCLOSE, SM_MERCHANTSAY, SM_NEWMAP, SM_NOWDEATH, SM_OPENGUILDDLG, SM_OPENGUILDDLG_FAIL, SM_OPENHEALTH,
  SM_POWERHIT, SM_READMINIMAP_FAIL, SM_READMINIMAP_OK, SM_SENDUSERSTATE, SM_RUN, SM_RUSH, SM_RUSHKUNG, SM_SAVEITEMLIST, SM_SENDBUYPRICE,
  SM_BREAKWEAPON, SM_SENDDETAILGOODSLIST, SM_SENDGOODSLIST, SM_SENDGUILDMEMBERLIST, SM_SENDUSERMAKEDRUGITEMLIST, SM_MAKEDRUG_FAIL, SM_MAKEDRUG_SUCCESS, SM_SENDMYMAGIC, SM_SENDREPAIRCOST, SM_SENDUSEITEMS,
  SM_SENDUSERREPAIR, SM_SENDUSERSELL, SM_SENDUSERSTORAGEITEM, SM_SHOWEVENT, SM_SKILL_FLAG, SM_SPACEMOVE_HIDE, SM_SPACEMOVE_HIDE2,
  SM_SPACEMOVE_SHOW, SM_SPACEMOVE_SHOW2, SM_SPELL, SM_STORAGE_FAIL, SM_STORAGE_FULL, SM_STORAGE_OK, SM_STRUCK, SM_SUBABILITY,
  SM_SYSMESSAGE, SM_TAKEBACKSTORAGEITEM_FAIL, SM_TAKEBACKSTORAGEITEM_FULLBAG, SM_TAKEBACKSTORAGEITEM_OK,
  SM_TAKEOFF_FAIL, SM_TAKEOFF_OK, SM_TAKEON_FAIL, SM_TAKEON_OK, SM_TURN, SM_USERNAME, SM_USERREPAIRITEM_FAIL,
  SM_USERREPAIRITEM_OK, SM_USERSELLITEM_FAIL, SM_USERSELLITEM_OK, SM_WALK, SM_WEIGHTCHANGED, SM_WHISPER, SM_WIDEHIT,
  SM_WINEXP,
  CM_MARKET_BUY, CM_MARKET_LIST, CM_MARKET_SELL, CM_MARKET_TAKEBACK, CM_SHIELD_LOCK, CM_AUTO_POTION, CM_AUTO_HUNT, SM_MARKET_LIST, SM_MARKET_SELL_RESULT, SM_MARKET_SELLBOX, SM_AUTO_HUNT,
} from '@mir2/shared/protocol/idents';
import { decodeMarketList } from '@mir2/shared/protocol/market';
import { actionMessage, decodeCharDesc, decodeLogon, decodeString, decodeTurn, encodeString } from '@mir2/shared/protocol/messages';
import { hiByte, hiWord, loByte, loWord, makeLong } from '@mir2/shared/util/delphi';
import { Actor, MOVE_TICK_MS, moveClock, playerTickMs, type ActorMove } from '../actor/actor';
import { type AutoPotionSetting, saveAutoHunt, savedAutoHunt, saveAutoPotion, savedAutoPotion, saveMiniMapMode, savedMiniMapMode } from '../game/settings';
import { decodeClientConf, SERVER_CONFIG_AUTO_FIRE_SWORD } from '@mir2/shared/protocol/clientConf';
import { ActorSprite, hpDisplay, type SpriteLike } from '../actor/actorSprite';
import { GhostLayer } from '../actor/ghostLayer';
import { monsterLibrary, monsterOffset, NPC_LIB } from '../actor/frames';
import { BODY_LIB, HAIR_LIB, HumanActor, MAGIC2_LIB, MAGIC_LIB, WEAPON_LIB } from '../actor/humanActor';
import { MonsterActor } from '../actor/monsterActor';
import { MonsterSprite } from '../actor/monsterSprite';
import { SoundManager, type WarriorHitKind } from '../audio/soundManager';
import { FloatingTextLayer } from '../effects/floatingText';
import { GroundEvents, type DebugGroundEvent } from '../effects/groundEvents';
import { EffectManager, loadLibrary, type DebugMagicEffect, type LoadedLibrary } from '../effects/magicEff';
import { createCasFilter, createEffectBloomFilter, createSharpBilinearFilter, createXbrzFilter } from '../effects/visualFilters';
import { MAP_VIEW_HEIGHT, MAP_VIEW_WIDTH, mouseToCell, SmoothCamera, worldOffset } from '../game/camera';
import { loadAutoShield, saveAutoShield, shouldAutoCastShield } from '../game/autoShield';
import { loadVisualSettings, saveVisualSettings, visualFx, type VisualSettings } from '../game/visualSettings';
import type {
  DebugActor, DebugBagItem, DebugBubble, DebugDealState, DebugGroup, DebugGuildState, DebugItem, DebugMagic,
  DebugMenuRow, DebugMerchant, DebugMiniMapState, DebugRect, DebugSkillFlags, DebugStatus, DebugWindows, GameApp,
  Scene,
} from '../game/gameApp';
import { SpellInputBuffer } from '../game/inputBuffer';
import { Inventory, MOVING_GOLD, type ItemRequest } from '../game/inventory';
import { planMove, type MoveMode, type PlannedMove } from '../game/ownController';
import { pickActor } from '../game/picking';
import { UNIT_X, UNIT_Y } from '../map/cellLayers';
import { GroundItems } from '../map/groundItems';
import { MapRenderer } from '../map/mapRenderer';
import { alphaMaskOf } from '../ui/alphaMask';
import { ChatInput } from '../ui/chatInput';
import { Hud } from '../ui/hud';
import type { BossArea } from '@mir2/shared/game/bosses';
import type { MiniMapGate } from '../ui/miniMapView';
import type { DebugUserState } from '../ui/userStateWindow';
import { spellKeyOf } from '../ui/spellKeys';
import { mirRgb } from '../ui/palette';
import type { SubAbility } from '../ui/stateWindow';
import { StatusBar } from '../ui/statusBar';
import { BAG_COLS, BAG_DEFAULT_POS, buyFailMessage, DEAL_COLS, MAGICON_LIB, MAKE_DRUG_OK_MESSAGE, makeDrugFailMessage } from '../ui/uiLayout';
import { parseMakeDrugList } from '@mir2/shared/game/shop';
import { BotPanel } from '../ui/botPanel';
import { VisualPanel } from '../ui/visualPanel';
import { SelectScene } from './selectScene';

/** FState.pas:13 BOTTOMBOARD800, drawn at (0, 600 - height) (FState.pas:1276-1284). */
const BOTTOM_BAR = 1;
/**
 * The white chat area of the Shanda Prguse[1] (measured in the converted frame: x 208..594, y 469..592 on screen;
 * Delphi chat lines start at x 208, FState.pas:2002-2003). A dark see-through box covers it (docs/notes/m0-ui-check.md).
 */
const CHAT_BOX = { x: 208, y: 469, w: 387, h: 124 };
const CHAT_BOX_ALPHA = 0.8;
/** ClMain.pas:3962-3973 ServerAcceptNextAction: ActionLock clears itself after 10 s. */
const ACTION_LOCK_TIMEOUT_MS = 10000;
/** ClMain.pas:4013-4020 IsUnLockAction: no move for 1 s after a FAIL. */
const FAIL_LOCK_MS = 1000;
/** ClMain.pas:2685-2687: a held button repeats the mouse-down action after 300 ms. */
const HOLD_REPEAT_MS = 300;
const MAX_CATCH_UP_MS = 1000;
/** ClMain.dfm MouseTimer Interval 50: AttackTarget repeats while the target lives. */
const MOUSE_TIMER_MS = 50;
/**
 * g_nHitTime: SM_SERVERCONFIG sends HitIntervalTime + 500 (ObjBase.pas:16838) = 1020 with GeeM2; M2 does not send
 * SM_SERVERCONFIG, so the client uses that value directly (Delphi default without it: 1400, MShare.pas:413).
 */
const HIT_TIME_MS = 1020;
/** ClMain.pas:2915: after an attack the mouse does not start a walk for 1 s. */
const WALK_AFTER_ATTACK_MS = 1000;
/** ClMain.pas:6999 g_nItemSpeed = ClientConf.btItemSpeed (M2Share.pas:2170: 25): ms per point of item hit speed. */
const ITEM_SPEED = 25;
/** ClMain.pas:2038-2050, 2371-2378: spell and warrior skill cooldowns. */
const SPELL_TIME_MS = 500;
const FIRE_SWORD_COOLDOWN_MS = 10_000;
const MOTAEBO_COOLDOWN_MS = 3_000;
/** ClMain.pas:1723: the Restart confirmation; FState.pas:1955: the gold drop question. */
const MSG_RESTART = '是否重新选择人物 ?';
const MSG_DROP_GOLD = '金币 你想放下多少金币?';
const GOLD_NAME = '金币';
/** SoundUtil.pas:136: Flaming Sword ready sound (played if present in manifest). */
const S_FIREHIT_READY = 136;

/** Friendly / area spells that use hovered focus (or self/tile) instead of magicLockTarget (ClMain.pas:2396-2416). */
const FRIENDLY_SPELLS: ReadonlySet<number> = new Set([
  SKILL_HEALLING, SKILL_BIGHEALLING, SKILL_HANGMAJINBUB, SKILL_DEJIWONHO, SKILL_CLOAK, SKILL_BIGCLOAK,
]);

/** The bag layout key in localStorage (Delphi: .\Data\<server>.<char>.itm, ClMain.pas:1736). */
export function layoutKey(charName: string): string {
  return `mir2.bag.${charName}`;
}

interface ActorEntry {
  actor: Actor;
  sprite: SpriteLike;
}

function toDebug(a: Actor): DebugActor {
  return {
    id: a.id,
    name: a.name,
    x: a.x,
    y: a.y,
    dir: a.dir,
    action: a.action,
    race: raceOf(a.feature),
    dead: a.death,
    hp: a.hp,
    maxHp: a.maxHp,
    status: a.status,
    openHealth: a.openHealth,
    feature: a.feature,
    nameColor: a.nameColor,
  };
}

const HIT_ACTION: Record<number, ActorMove['action']> = {
  [SM_HIT]: 'hit',
  [SM_HEAVYHIT]: 'heavyHit',
  [SM_BIGHIT]: 'bigHit',
  [SM_POWERHIT]: 'powerHit',
  [SM_LONGHIT]: 'longHit',
  [SM_WIDEHIT]: 'wideHit',
  [SM_FIREHIT]: 'fireHit',
};

const OWN_HIT_ACTION: Record<number, ActorMove['action']> = {
  [CM_HIT]: 'hit',
  [CM_HEAVYHIT]: 'heavyHit',
  [CM_BIGHIT]: 'bigHit',
  [CM_POWERHIT]: 'powerHit',
  [CM_LONGHIT]: 'longHit',
  [CM_WIDEHIT]: 'wideHit',
  [CM_FIREHIT]: 'fireHit',
};

function isWarriorHitAction(action: ActorMove['action']): action is WarriorHitKind {
  return action === 'powerHit' || action === 'longHit' || action === 'wideHit' || action === 'fireHit';
}

export class PlayScene implements Scene {
  readonly name = 'play';
  private readonly root = new Container();
  private readonly view = new Container();
  private readonly names = new Container();
  /** Unfiltered HiDPI world-space overlay (HP bars, HP numbers, speech bubbles, names, floating damage). */
  private readonly worldOverlayView = new Container();
  private readonly worldOverlay = new Container();
  private readonly actorOverlays = new Container();
  private readonly floatingText = new FloatingTextLayer();
  /** Own character and focused creature drawn again over the map objects (PlayScn.pas:1361-1385). */
  private ghosts!: GhostLayer;
  private readonly actors = new Map<number, ActorEntry>();
  private readonly sounds = new SoundManager();
  private magicLib!: LoadedLibrary;
  private magic2Lib!: LoadedLibrary;
  private magiconLib!: LoadedLibrary;
  private effectLib!: LoadedLibrary;
  private mon3Lib!: LoadedLibrary;
  private mon6Lib!: LoadedLibrary;
  private mon7Lib!: LoadedLibrary;
  private mon14Lib!: LoadedLibrary;
  private groundEvents!: GroundEvents;
  private effects!: EffectManager;
  private renderer!: MapRenderer;
  private items!: GroundItems;
  private status!: StatusBar;
  private grid!: WalkGrid;
  private areaState = 0;
  private attackMode = '[攻击模式: 全体攻击]';
  private pendingGradeEdit = false;
  private self: ActorEntry | null = null;
  private moveElapsed = 0;
  /** The players' own move tick (moveClock.playerSpeed > 1). */
  private playerMoveElapsed = 0;
  private mouseTimerElapsed = 0;
  // ClMain.pas globals: g_nTargetX/Y, g_ChrAction, g_nRunReadyCount, ActionLock, ActionFailLock, g_TargetCret, g_MagicLockActor.
  private target: { x: number; y: number } | null = null;
  private mode: MoveMode = 'walk';
  private runReadyCount = 0;
  private actionLockAt = -1;
  private failLockUntil = 0;
  private attackTarget: ActorEntry | null = null;
  private magicLockTarget: ActorEntry | null = null;
  private focus: ActorEntry | null = null;
  private lastHitTick = Number.NEGATIVE_INFINITY;
  private lastAttackTick = Number.NEGATIVE_INFINITY;
  private lastSpellTick = Number.NEGATIVE_INFINITY;
  private lastFireSwordTick = Number.NEGATIVE_INFINITY;
  /** Not Delphi (SM_SERVERCONFIG Series): the 烈火剑法 key is an on/off toggle, so it has the 500 ms skill key gap. */
  private autoFireSword = false;
  /** Not Delphi: Auto Magic Shield (自动魔法盾) — automatically casts 魔法盾 when shield is off. */
  private autoMagicShield = false;
  private lastAutoShieldAt = Number.NEGATIVE_INFINITY;
  private autoShieldBtn: HTMLButtonElement | null = null;
  private lastMotaeboTick = Number.NEGATIVE_INFINITY;
  private magicDelayMs = 0;
  private readonly spellBuffer = new SpellInputBuffer();
  private buttons = 0;
  private ctrl = false;
  private shift = false;
  private lastMoveTick = Number.NEGATIVE_INFINITY;
  private mdlgOrigin: { x: number; y: number } | null = null;
  private pendingDetailItem = '';
  private mouse = { x: 0, y: 0 };
  private mouseDownAt = 0;
  private pendingMap: string | null = null;
  private swappingMap = false;
  private readonly mapSwapQueue: GameMessage[] = [];
  // g_MySelf.m_Abil, g_MagicArr, warrior skill flags and friends.
  private ability: Ability | null = null;
  private job = 0;
  private gold = 0;
  private sub: SubAbility = { hit: 0, speed: 0, antiMagic: 0, antiPoison: 0, poisonRecover: 0, healthRecover: 0, spellRecover: 0 };
  /** m_nHitSpeed of the own actor (SM_CHARSTATUSCHANGED Series). */
  private hitSpeed = 0;
  private magics: ClientMagic[] = [];
  private skillFlags: DebugSkillFlags = { pwr: false, lng: false, wid: false, fir: false };
  private readonly inv = new Inventory(() => this.sex());
  private hud!: Hud;
  private chatInput!: ChatInput;
  private bagLoaded = false;
  private savedVersion = -1;
  private readonly grey = new ColorMatrixFilter();
  private greyOn = false;
  private xbrzFilter: Filter | null = null;
  private casFilter: Filter | null = null;
  private sharpFilter: Filter | null = null;
  private bloomFilter: Filter | null = null;
  private readonly smoothCam = new SmoothCamera();
  private readonly preloadedMon = new Set<number>();
  private visualSettings!: VisualSettings;
  private visualPanel: VisualPanel | null = null;
  private botPanel: BotPanel | null = null;
  private storage: Storage | null = null;
  /** Not Delphi: the 自动喝药 lines, set in the bot window's 刷怪 tab. */
  private autoPotion: AutoPotionSetting = { hp: 0, mp: 0 };
  /** Not Delphi: server-side 自动挂机 state & low-HP escape threshold (刷怪 tab). */
  private autoHunt = { enabled: false, escapeHp: 0 };
  private autoHuntBtn: HTMLButtonElement | null = null;
  private readonly cleanups: (() => void)[] = [];
  private readonly onTick = (t: Ticker): void => this.frame(t.deltaMS * this.timeScale);

  /**
   * Not Delphi (debug, F12 慢动作, not saved): the scene clock runs at `timeScale` of real time, so every animation,
   * move and effect slows down evenly. All game times come from clockNow(); at 1 it is this.clockNow().
   */
  private timeScale = 1;
  private clockReal = 0;
  private clockGame = 0;

  private clockNow(): number {
    const real = performance.now();
    if (this.clockReal === 0) this.clockGame = real;
    else this.clockGame += (real - this.clockReal) * this.timeScale;
    this.clockReal = real;
    return this.clockGame;
  }

  constructor(private readonly app: GameApp, private mapName: string, private readonly logon: GameMessage) {}

  async enter(): Promise<void> {
    void this.sounds.load();
    let storage: Storage | null = null;
    try {
      storage = localStorage;
    } catch {
      storage = null;
    }
    this.storage = storage;
    this.autoPotion = savedAutoPotion(storage);
    this.autoHunt = { enabled: false, escapeHp: savedAutoHunt(storage).escapeHp };
    this.autoMagicShield = loadAutoShield(storage);
    this.visualSettings = loadVisualSettings(location.search, storage);
    moveClock.smooth = this.visualSettings.smoothMove;
    moveClock.midFrames = this.visualSettings.midFrames;
    moveClock.midBody = this.visualSettings.midBody;
    visualFx.combatFx = this.visualSettings.combatFx;
    hpDisplay.allBars = false; // Delphi defaults until SM_SERVERCONFIG arrives
    moveClock.playerSpeed = 1;
    hpDisplay.numbers = false;
    const emptyLib: LoadedLibrary = { frame: () => null };
    const safeLib = (lib: string): Promise<LoadedLibrary> => loadLibrary(this.app.loader, lib).catch(() => emptyLib);
    const [res, magicLib, magic2Lib, magiconLib, effectLib, mon3Lib, mon6Lib, mon7Lib, mon14Lib] = await Promise.all([
      fetch(`/assets/maps/${encodeURIComponent(this.mapName)}.map`),
      loadLibrary(this.app.loader, MAGIC_LIB),
      loadLibrary(this.app.loader, MAGIC2_LIB),
      loadLibrary(this.app.loader, MAGICON_LIB),
      safeLib('effect'),
      safeLib('mon3'),
      safeLib('mon6'),
      safeLib('mon7'),
      safeLib('mon14'),
    ]);
    if (!res.ok) throw new Error(`map ${this.mapName}: HTTP ${res.status}`);
    this.magicLib = magicLib;
    this.magic2Lib = magic2Lib;
    this.magiconLib = magiconLib;
    this.effectLib = effectLib;
    this.mon3Lib = mon3Lib;
    this.mon6Lib = mon6Lib;
    this.mon7Lib = mon7Lib;
    this.mon14Lib = mon14Lib;

    const map = parseMap(new Uint8Array(await res.arrayBuffer()));
    this.grid = walkGridFromMap(map);
    this.renderer = new MapRenderer(this.app.loader, map);
    this.groundEvents = new GroundEvents({ magic: this.magicLib, effect: this.effectLib, mon6: this.mon6Lib, mon7: this.mon7Lib });
    this.effects = new EffectManager({
      magic: this.magicLib,
      magic2: this.magic2Lib,
      effect: this.effectLib,
      mon3: this.mon3Lib,
      mon14: this.mon14Lib,
      actorWorldPos: (actorId, t) => {
        const e = this.actors.get(actorId);
        if (!e) return null;
        const v = e.actor.view(t);
        return { x: v.rx * UNIT_X + v.shiftX, y: v.ry * UNIT_Y + v.shiftY };
      },
      onSound: (s) => this.sounds.play(s),
      smoothEffects: this.visualSettings.spellSmooth,
    });
    // PlayScn.pas draw order: bg < mid < flat < groundEvents < objects < ghosts < effects.
    // Unfiltered HiDPI text/HP/bubbles/damage live in worldOverlay above this.view.
    this.ghosts = new GhostLayer(
      {
        body: { frame: (i) => this.app.loader.frame(BODY_LIB, i) },
        hair: { frame: (i) => this.app.loader.frame(HAIR_LIB, i) },
        weapon: { frame: (i) => this.app.loader.frame(WEAPON_LIB, i) },
      },
      this.app.loader,
    );
    this.renderer.world.addChildAt(this.groundEvents.container, 3);
    this.renderer.world.addChild(this.ghosts.container, this.effects.container);
    this.worldOverlay.addChild(this.actorOverlays, this.names, this.floatingText.container);
    this.items = new GroundItems(this.app.loader, this.renderer.objects, this.names);
    this.app.loader.preloadFrame(NPC_LIB, 0);
    this.app.loader.preloadFrame(BODY_LIB, 0);
    this.createSelf(this.logon, this.clockNow());

    const mask = new Graphics().rect(0, 0, MAP_VIEW_WIDTH, MAP_VIEW_HEIGHT).fill(0xffffff);
    const overlayMask = new Graphics().rect(0, 0, MAP_VIEW_WIDTH, MAP_VIEW_HEIGHT).fill(0xffffff);
    this.view.filterArea = new Rectangle(0, 0, MAP_VIEW_WIDTH, MAP_VIEW_HEIGHT);
    this.view.addChild(this.renderer.world);
    this.view.mask = mask;
    this.worldOverlayView.addChild(this.worldOverlay);
    this.worldOverlayView.mask = overlayMask;
    this.root.addChild(this.view, mask, this.worldOverlayView, overlayMask);
    this.applyVisualSettings(this.visualSettings, false);
    const stageEl = this.app.pixi.canvas.parentElement;
    if (stageEl) {
      this.visualPanel = new VisualPanel(
        stageEl,
        this.visualSettings,
        (next) => this.applyVisualSettings(next, true),
        (scale) => {
          this.clockNow();
          this.timeScale = scale;
        },
        () => this.toggleAutoMagicShield(),
      );
      this.botPanel = new BotPanel(
        stageEl,
        undefined,
        this.app.loader,
        () => this.self?.actor.name ?? '',
        {
          get: () => this.autoPotion,
          set: (v) => {
            this.autoPotion = v;
            saveAutoPotion(this.storage, v);
            this.sendAutoPotion();
          },
        },
        {
          get: () => this.autoHunt,
          set: (v) => this.setAutoHunt(v),
        },
      );
      const huntBtn = document.createElement('button');
      huntBtn.type = 'button';
      huntBtn.className = 'mir-hunt-btn';
      huntBtn.textContent = '挂机中 · 点击停止';
      huntBtn.title = '当前地图全图自动打怪（点此停止挂机）';
      huntBtn.hidden = true;
      for (const ev of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'dblclick', 'contextmenu']) {
        huntBtn.addEventListener(ev, (e) => e.stopPropagation());
      }
      huntBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.setAutoHunt({ ...this.autoHunt, enabled: false });
        huntBtn.blur();
      });
      stageEl.appendChild(huntBtn);
      this.autoHuntBtn = huntBtn;
      const shieldBtn = document.createElement('button');
      shieldBtn.type = 'button';
      shieldBtn.className = 'mir-shield-btn';
      shieldBtn.title = '开启后魔法盾消失时自动重施（仍可手动施放）';
      shieldBtn.hidden = true;
      for (const ev of ['pointerdown', 'pointerup', 'mousedown', 'mouseup', 'dblclick', 'contextmenu']) {
        shieldBtn.addEventListener(ev, (e) => e.stopPropagation());
      }
      shieldBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        this.toggleAutoMagicShield();
        shieldBtn.blur();
      });
      stageEl.appendChild(shieldBtn);
      this.autoShieldBtn = shieldBtn;
      this.syncAutoShieldUi();
    }
    const bar = await this.app.loader.frame('prguse', BOTTOM_BAR);
    const barMask = bar ? alphaMaskOf(bar) : null;
    if (bar) {
      const s = new Sprite(bar.texture);
      s.y = 600 - bar.height;
      this.root.addChild(s);
    }
    this.root.addChild(new Graphics().rect(CHAT_BOX.x, CHAT_BOX.y, CHAT_BOX.w, CHAT_BOX.h).fill({ color: 0x000000, alpha: CHAT_BOX_ALPHA }));
    this.status = new StatusBar(this.app.loader);
    await this.status.load();
    this.root.addChild(this.status.root);
    this.grey.desaturate();
    this.chatInput = new ChatInput(this.app.overlay, (text) => this.submitChat(text));
    this.hud = new Hud(this.app.loader, this.inv, {
      slot: (idx) => this.sendRequest(CM_TAKEOFFITEM, this.inv.clickBag(idx)),
      slotDbl: (idx, ctrl) => this.bagDblClick(idx, ctrl),
      gold: () => this.inv.clickGold(this.gold),
      beltClick: (idx) => this.sendRequest(CM_TAKEOFFITEM, this.inv.clickBag(idx)),
      beltDblClick: (idx) => this.bagDblClick(idx, false),
      stateSlot: (slot) => this.sendRequest(CM_TAKEONITEM, this.inv.clickUse(slot)),
      logout: () => void this.restart(),
      magicon: this.magiconLib,
      overlay: this.app.overlay,
      onMagicKeyChange: (magicId, key) => this.app.send(makeMessage(CM_MAGICKEYCHANGE, { recog: magicId, param: key })),
      merchantSelect: (npcId, cmd) => {
        if (cmd.startsWith('@@')) {
          void this.promptScriptInput(npcId, cmd);
        } else {
          this.app.send(makeMessage(CM_MERCHANTDLGSELECT, { recog: npcId }, encodeString(cmd)));
        }
      },
      merchantClose: () => {
        this.mdlgOrigin = null;
        this.pendingDetailItem = '';
      },
      menuSelectGoods: (npcId, row) => {
        this.app.send(
          makeMessage(CM_USERBUYITEM, { recog: npcId, param: loWord(row.stock), tag: hiWord(row.stock) }, encodeString(row.name)),
        );
      },
      menuMakeDrug: (npcId, itemName) => {
        this.app.send(makeMessage(CM_USERMAKEDRUGITEM, { recog: npcId }, encodeString(itemName)));
      },
      menuGetDetail: (npcId, itemName, topLine) => {
        this.pendingDetailItem = itemName;
        this.app.send(makeMessage(CM_USERGETDETAILITEM, { recog: npcId, param: topLine }, encodeString(itemName)));
      },
      menuRequestDetailPage: (npcId, itemName, newTopLine) => {
        this.pendingDetailItem = itemName;
        this.app.send(makeMessage(CM_USERGETDETAILITEM, { recog: npcId, param: newTopLine }, encodeString(itemName)));
      },
      menuBuyDetail: (npcId, item) => {
        this.app.send(
          makeMessage(
            CM_USERBUYITEM,
            { recog: npcId, param: loWord(item.makeIndex), tag: hiWord(item.makeIndex) },
            encodeString(item.name),
          ),
        );
      },
      menuTakeBackStorage: (npcId, item) => {
        this.app.send(
          makeMessage(
            CM_USERTAKEBACKSTORAGEITEM,
            { recog: npcId, param: loWord(item.makeIndex), tag: hiWord(item.makeIndex) },
            encodeString(item.name),
          ),
        );
      },
      marketBuy: (npcId, row, kind, page) => {
        this.app.send(makeMessage(
          CM_MARKET_BUY,
          { recog: npcId, param: loWord(row.item.makeIndex), tag: hiWord(row.item.makeIndex) },
          encodeString(`${row.price}/${kind}/${page}`),
        ));
      },
      marketTakeBack: (npcId, row) => {
        this.app.send(makeMessage(CM_MARKET_TAKEBACK, { recog: npcId, param: loWord(row.item.makeIndex), tag: hiWord(row.item.makeIndex) }));
      },
      marketPage: (npcId, kind, page) => this.app.send(makeMessage(CM_MARKET_LIST, { recog: npcId, param: kind, tag: page })),
      sellQueryPrice: (mode, npcId, item) => {
        const id = mode === 'sell' ? CM_MERCHANTQUERYSELLPRICE : mode === 'repair' ? CM_MERCHANTQUERYREPAIRCOST : 0;
        if (id) {
          this.app.send(
            makeMessage(id, { recog: npcId, param: loWord(item.makeIndex), tag: hiWord(item.makeIndex) }, encodeString(item.name)),
          );
        }
      },
      sellConfirm: (mode, npcId, item) => {
        if (mode === 'market') {
          void this.askMarketPrice(npcId, item);
          return;
        }
        const id = mode === 'sell' ? CM_USERSELLITEM : mode === 'repair' ? CM_USERREPAIRITEM : CM_USERSTORAGEITEM;
        this.app.send(
          makeMessage(id, { recog: npcId, param: loWord(item.makeIndex), tag: hiWord(item.makeIndex) }, encodeString(item.name)),
        );
      },
      groupToggleAllow: (allow) => {
        this.app.send(makeMessage(CM_GROUPMODE, { param: allow ? 1 : 0 }));
      },
      groupCreate: () => void this.promptGroupAction('create'),
      groupAdd: () => void this.promptGroupAction('add'),
      groupDelete: () => void this.promptGroupAction('del'),
      dealTry: () => this.requestDeal(),
      dealAddItem: (item) => {
        this.app.send(makeMessage(CM_DEALADDITEM, { recog: item.makeIndex }, encodeString(item.name)));
      },
      dealClickGold: () => void this.promptDealGold(),
      dealConfirm: () => this.app.send(makeMessage(CM_DEALEND)),
      dealCancel: () => this.app.send(makeMessage(CM_DEALCANCEL)),
      guildToggle: () => this.toggleGuild(),
      guildHome: () => this.app.send(makeMessage(CM_GUILDHOME)),
      guildList: () => this.app.send(makeMessage(CM_GUILDMEMBERLIST)),
      guildAddMem: () => void this.promptGuildText('add'),
      guildDelMem: () => void this.promptGuildText('del'),
      guildEditNotice: (notices) => void this.promptGuildNotice(notices),
      guildEditGrade: (ranks) => void this.promptGuildGrade(ranks),
      guildAlly: () => this.app.send(makeMessage(CM_GUILDALLY)),
      guildBreakAlly: () => void this.promptGuildText('break'),
      guildWar: () => void this.promptGuildText('war'),
      requestMiniMap: () => this.app.send(makeMessage(CM_WANTMINIMAP)),
      cycleAttackMode: () => this.toggleAttackMode(),
    });
    if (bar && barMask) {
      // DBottomInRealArea: the board takes the mouse only on the bar's visible pixels.
      const dy = this.hud.board.y - (600 - bar.height);
      this.hud.board.realArea = (x, y) => barMask.opaque(x, y + dy);
    }
    // Not Delphi: the minimap mode is kept across logins (game/settings.ts).
    this.hud.miniMap.onModeChange = (mode) => saveMiniMapMode(storage, mode);
    this.hud.miniMap.restore(savedMiniMapMode(storage));
    void this.loadGates(this.mapName);
    this.root.addChild(this.hud.view);
    this.app.pixi.stage.addChild(this.root);
    this.bindInput();
    this.app.pixi.ticker.add(this.onTick);
    // The server keeps these per login, so tell it now (a later SM_LOGON is a respawn or a teleport).
    this.sendShieldLock();
    this.sendAutoPotion();
    this.frame(0);
  }

  leave(): void {
    this.app.pixi.ticker.remove(this.onTick);
    for (const c of this.cleanups) c();
    this.visualPanel?.dispose();
    this.visualPanel = null;
    this.botPanel?.dispose();
    this.botPanel = null;
    this.autoShieldBtn?.remove();
    this.autoShieldBtn = null;
    this.autoHuntBtn?.remove();
    this.autoHuntBtn = null;
    this.app.loader.setScaleMode('nearest');
    this.chatInput?.dispose();
    this.groundEvents?.clear();
    this.effects?.clear();
    this.floatingText.clear();
    this.spellBuffer.clear();
    this.actors.clear();
    this.renderer?.destroy();
    this.root.destroy({ children: true });
    this.app.overlay.clear();
  }

  private magicMidLib: Promise<LoadedLibrary | null> | null = null;

  /** 补帧动画: preloads magic_mid the first time it is turned on (missing library: the effects keep the cross-fade). */
  private applyMidFrames(on: boolean): void {
    if (!on) {
      this.effects.magicMid = null;
      return;
    }
    this.magicMidLib ??= loadLibrary(this.app.loader, 'magic_mid').catch(() => null);
    void this.magicMidLib.then((lib) => {
      if (this.visualSettings.midFrames && !this.root.destroyed) this.effects.magicMid = lib;
    });
  }

  private applyVisualSettings(next: VisualSettings, persist: boolean): void {
    this.visualSettings = { ...next };
    if (persist) saveVisualSettings(this.storage, this.visualSettings);
    moveClock.smooth = next.smoothMove;
    moveClock.midFrames = next.midFrames;
    moveClock.midBody = next.midBody;
    visualFx.combatFx = next.combatFx;
    if (!next.combatFx) this.floatingText.clear();
    this.effects.smoothEffects = next.spellSmooth;
    this.applyMidFrames(next.midFrames);
    this.app.loader.setScaleMode(next.filter === 'cas' ? 'linear' : 'nearest');
    if (next.spellSmooth) {
      this.bloomFilter ??= createEffectBloomFilter();
      this.effects.container.filters = this.bloomFilter ? [this.bloomFilter] : [];
    } else {
      this.effects.container.filters = [];
    }
    this.syncWorldFilters(this.greyOn);
  }

  private syncWorldFilters(dead: boolean): void {
    const filters: Filter[] = [];
    if (this.visualSettings.filter === 'xbrz') {
      this.xbrzFilter ??= createXbrzFilter();
      if (this.xbrzFilter) filters.push(this.xbrzFilter);
    } else if (this.visualSettings.filter === 'cas') {
      this.casFilter ??= createCasFilter();
      if (this.casFilter) filters.push(this.casFilter);
    } else if (this.visualSettings.filter === 'sharp') {
      this.sharpFilter ??= createSharpBilinearFilter(this.app.pixi.renderer.resolution);
      if (this.sharpFilter) filters.push(this.sharpFilter);
    }
    if (dead) filters.push(this.grey);
    this.view.filters = filters;
  }

  handle(m: GameMessage): void {
    if (this.swappingMap) {
      this.mapSwapQueue.push(m);
      return;
    }
    const now = this.clockNow();
    const me = this.self?.actor;
    switch (m.ident) {
      case SM_TURN:
      case SM_WALK:
      case SM_RUN: {
        // ClMain.pas:4588-4612: manual own moves are not echoed; server-driven 自动挂机 echoes them to self.
        if (m.recog === me?.id && !this.autoHunt.enabled) return;
        const dir = loByte(m.series) & 7;
        let feature: number;
        let status: number;
        let name: string | null = null;
        let nameColor: number | null = null;
        let slow: boolean | null = null;
        let botLevel = 0;
        let botJob = 0;
        let botState = 0;
        if (m.ident === SM_TURN) {
          const t = decodeTurn(m.body);
          slow = t.slow ?? false;
          botLevel = t.level ?? 0;
          botJob = t.job ?? 0;
          botState = t.botState ?? 0;
          feature = t.feature;
          status = t.status;
          if (t.name !== '') {
            name = t.name;
            nameColor = t.nameColor || 255;
          }
        } else {
          const d = decodeCharDesc(m.body);
          feature = d.feature;
          status = d.status;
        }
        // PlayScn.pas:2434-2443: a message for an unknown id creates the actor (appear).
        const e = this.actors.get(m.recog) ?? this.addActor(m.recog, m.param, m.tag, dir, feature, now);
        e.actor.feature = feature;
        e.actor.status = status;
        if (name !== null) e.actor.name = name;
        if (nameColor !== null) e.actor.nameColor = nameColor;
        if (slow !== null && e.actor instanceof HumanActor) {
          e.actor.slow = slow;
          e.actor.botLevel = botLevel;
          e.actor.botJob = botJob;
          e.actor.botState = botState;
        }
        const action: ActorMove['action'] = m.ident === SM_TURN ? 'turn' : m.ident === SM_WALK ? 'walk' : 'run';
        if (e === this.self) {
          e.actor.oldX = m.param;
          e.actor.oldY = m.tag;
          e.actor.oldDir = dir;
          if (e.actor.queue.length >= 3) {
            // Returning from a background tab: snap to latest server position instead of replaying old steps.
            e.actor.queue.length = 0;
            e.actor.x = m.param;
            e.actor.y = m.tag;
            e.actor.dir = dir;
          }
        }
        e.actor.enqueue({ action, x: m.param, y: m.tag, dir });
        return;
      }
      case SM_RUSH:
      case SM_BACKSTEP: {
        // Server DoMotaebo / CharPushed sends to everyone in view including self (includeSelf = true).
        const d = decodeCharDesc(m.body);
        const dir = loByte(m.series) & 7;
        const e = this.actors.get(m.recog) ?? this.addActor(m.recog, m.param, m.tag, dir, d.feature, now);
        e.actor.feature = d.feature;
        e.actor.status = d.status;
        if (e === this.self) {
          e.actor.oldX = m.param;
          e.actor.oldY = m.tag;
          e.actor.oldDir = dir;
        }
        e.actor.enqueue({ action: m.ident === SM_RUSH ? 'rush' : 'backstep', x: m.param, y: m.tag, dir });
        return;
      }
      case SM_RUSHKUNG: {
        const dir = loByte(m.series) & 7;
        const e = this.actors.get(m.recog);
        if (!e) return;
        if (m.body.length > 0) {
          const d = decodeCharDesc(m.body);
          e.actor.feature = d.feature;
          e.actor.status = d.status;
        }
        e.actor.enqueue({ action: 'rushKung', x: m.param, y: m.tag, dir });
        return;
      }
      case SM_DIGUP: {
        const d = decodeCharDesc(m.body);
        const dir = loByte(m.series) & 7;
        const appr = apprOf(d.feature);
        this.ensureMonsterLib(appr);
        const e = this.actors.get(m.recog) ?? this.addActor(m.recog, m.param, m.tag, dir, d.feature, now);
        e.actor.feature = d.feature;
        e.actor.status = d.status;
        e.actor.x = m.param;
        e.actor.y = m.tag;
        e.actor.dir = dir;
        for (let i = e.actor.queue.length - 1; i >= 0; i--) {
          if (e.actor.queue[i].action === 'turn') e.actor.queue.splice(i, 1);
        }
        e.actor.enqueue({ action: 'digup', x: m.param, y: m.tag, dir });
        this.sounds.playMonster(appr, 0);
        return;
      }
      case SM_DIGDOWN: {
        const e = this.actors.get(m.recog);
        if (e) e.actor.enqueue({ action: 'digdown', x: m.param, y: m.tag, dir: loByte(m.series) & 7 });
        return;
      }
      case SM_ALIVE: {
        const dir = loByte(m.series) & 7;
        const e = this.actors.get(m.recog);
        if (e) {
          if (m.body.length > 0) {
            const d = decodeCharDesc(m.body);
            e.actor.feature = d.feature;
            e.actor.status = d.status;
          }
          e.actor.enqueue({ action: 'alive', x: m.param, y: m.tag, dir });
        }
        return;
      }
      case SM_FLYAXE: {
        const f = decodeFlyAxe(m.body);
        const dir = m.series & 7;
        const e = this.actors.get(m.recog);
        if (e) e.actor.enqueue({ action: 'hit', x: m.param, y: m.tag, dir });
        this.effects.spawnFlyAxe(
          {
            raceImg: e?.actor instanceof MonsterActor ? e.actor.raceImg : 0,
            startX: m.param,
            startY: m.tag,
            targetX: f.targetX,
            targetY: f.targetY,
            targetId: f.targetId,
          },
          now,
        );
        return;
      }
      case SM_LIGHTING: {
        const f = decodeFlyAxe(m.body);
        const dir = m.series & 7;
        const e = this.actors.get(m.recog);
        if (e) e.actor.enqueue({ action: 'hit', x: m.param, y: m.tag, dir });
        this.effects.spawnMonsterLightning(
          { startX: m.param, startY: m.tag, targetX: f.targetX, targetY: f.targetY, targetId: f.targetId },
          now,
        );
        return;
      }
      case SM_716:
        this.effects.spawnEffectHum(m.series, m.param, m.tag, now);
        return;
      case SM_BREAKWEAPON: {
        // ClMain.pas:4912-4918: THumActor.DoWeaponBreakEffect.
        const e = this.actors.get(m.recog);
        if (e && e.actor instanceof HumanActor) e.actor.startWeaponBreak(now);
        return;
      }
      case SM_HIT:
      case SM_HEAVYHIT:
      case SM_BIGHIT:
      case SM_POWERHIT:
      case SM_LONGHIT:
      case SM_WIDEHIT:
      case SM_FIREHIT: {
        // ClMain.pas:4676-4698: manual own swings are not echoed; server-driven 自动挂机 echoes them to self.
        if (m.recog === me?.id && !this.autoHunt.enabled) return;
        const e = this.actors.get(m.recog);
        if (!e) return;
        const action = HIT_ACTION[m.ident];
        e.actor.enqueue({ action, x: m.param, y: m.tag, dir: m.series & 7 });
        if (e.actor instanceof HumanActor) {
          this.playHumanHitSound(e.actor, action);
        } else if (e.actor instanceof MonsterActor && e.actor.raceImg !== RCC_MERCHANT) {
          this.sounds.playMonster(e.actor.appr, 2);
          this.sounds.playMonster(e.actor.appr, 3);
        }
        return;
      }
      case SM_STRUCK: {
        // ClMain.pas:4844-4863: UpdateMsg(SM_STRUCK), HP, MaxHP and status of the victim.
        const e = this.actors.get(m.recog);
        if (!e) return;
        const s = decodeStruck(m.body);
        const prevHp = e.actor.hp;
        e.actor.feature = s.feature;
        e.actor.status = s.status;
        e.actor.hp = m.param;
        e.actor.maxHp = m.tag;
        e.actor.hitFlashUntil = now + 90;
        if (visualFx.combatFx && prevHp > 0 && m.param >= 0 && prevHp > m.param) {
          const v = e.actor.view(now);
          this.floatingText.spawn(
            prevHp - m.param,
            v.rx * UNIT_X + v.shiftX,
            v.ry * UNIT_Y + v.shiftY,
            e === this.self ? 'selfHit' : 'hit',
            now,
          );
        }
        if (e === this.self && this.ability) this.ability = { ...this.ability, hp: m.param, maxHp: m.tag };
        e.actor.enqueue({ action: 'struck', x: e.actor.x, y: e.actor.y, dir: e.actor.dir });
        const attacker = s.attackerId !== 0 ? this.actors.get(s.attackerId)?.actor : undefined;
        const hitterWeapon = s.magic ? undefined : attacker instanceof HumanActor ? weaponOf(attacker.feature) >>> 1 : 0;
        if (e.actor instanceof HumanActor) {
          const sex = sexOfDress(dressOf(e.actor.feature));
          const armour = (dressOf(e.actor.feature) >>> 1) === 3;
          this.sounds.playHumanStruck(sex, hitterWeapon, armour);
        } else if (e.actor instanceof MonsterActor && e.actor.raceImg !== RCC_MERCHANT) {
          this.sounds.playMonsterStruck(e.actor.appr, hitterWeapon);
        }
        return;
      }
      case SM_NOWDEATH:
      case SM_DEATH: {
        // ClMain.pas:4766-4780: the actor dies (or is shown dead); unknown ids appear as corpses.
        const d = decodeCharDesc(m.body);
        const dir = m.series & 7;
        const existed = this.actors.get(m.recog);
        const prevHp = existed ? existed.actor.hp : -1;
        const e = existed ?? this.addActor(m.recog, m.param, m.tag, dir, d.feature, now);
        e.actor.feature = d.feature;
        e.actor.status = d.status;
        e.actor.hp = 0;
        if (m.ident === SM_NOWDEATH && visualFx.combatFx && prevHp > 0) {
          const v = e.actor.view(now);
          this.floatingText.spawn(prevHp, v.rx * UNIT_X + v.shiftX, v.ry * UNIT_Y + v.shiftY, e === this.self ? 'selfHit' : 'hit', now);
        }
        if (e === this.self && this.ability) this.ability = { ...this.ability, hp: 0 };
        e.actor.enqueue({ action: m.ident === SM_NOWDEATH ? 'die' : 'death', x: m.param, y: m.tag, dir });
        if (m.ident === SM_NOWDEATH) {
          if (e.actor instanceof HumanActor) {
            this.sounds.playHumanDie(sexOfDress(dressOf(e.actor.feature)));
          } else if (e.actor instanceof MonsterActor && e.actor.raceImg !== RCC_MERCHANT) {
            this.sounds.playMonster(e.actor.appr, 5);
          }
        }
        if (this.attackTarget === e) this.attackTarget = null;
        if (this.magicLockTarget === e) this.magicLockTarget = null;
        return;
      }
      case SM_DISAPPEAR:
        this.removeActor(m.recog); // ClMain.pas:4962-4968, PlayScn.pas:2341-2358
        return;
      case SM_USERNAME: {
        const e = this.actors.get(m.recog);
        if (e) {
          e.actor.name = decodeString(m.body);
          e.actor.nameColor = m.param !== 0 ? (m.param & 0xff) : 255;
        }
        return;
      }
      case SM_CHANGENAMECOLOR: {
        const e = this.actors.get(m.recog);
        if (e) e.actor.nameColor = m.param & 0xff;
        return;
      }
      case SM_ITEMSHOW:
        this.items.show({ id: m.recog, x: m.param, y: m.tag, looks: m.series, name: decodeString(m.body) });
        return;
      case SM_ITEMHIDE:
        this.items.hide(m.recog);
        return;
      case SM_ABILITY:
        // ClMain.pas:4792-4798.
        this.gold = m.recog;
        this.job = loByte(m.param);
        this.ability = decodeAbility(m.body);
        if (me) {
          me.hp = this.ability.hp;
          me.maxHp = this.ability.maxHp;
          me.struckFrameMs = Math.max(80, 200 - this.ability.level * 5);
        }
        return;
      case SM_HEALTHSPELLCHANGED: {
        const e = this.actors.get(m.recog);
        if (e) {
          const prevHp = e.actor.hp;
          e.actor.hp = m.param;
          e.actor.maxHp = m.series;
          if (visualFx.combatFx && prevHp >= 0 && m.param - prevHp >= 5) {
            const v = e.actor.view(now);
            this.floatingText.spawn(m.param - prevHp, v.rx * UNIT_X + v.shiftX, v.ry * UNIT_Y + v.shiftY, 'heal', now);
          }
        }
        if (e === this.self && this.ability) this.ability = { ...this.ability, hp: m.param, mp: m.tag, maxHp: m.series };
        return;
      }
      case SM_OPENHEALTH: {
        const e = this.actors.get(m.recog);
        if (e) {
          e.actor.hp = m.param;
          e.actor.maxHp = m.tag;
          e.actor.openHealth = true;
        }
        return;
      }
      case SM_CLOSEHEALTH: {
        const e = this.actors.get(m.recog);
        if (e) e.actor.openHealth = false;
        return;
      }
      case SM_WINEXP:
        // ClMain.pas:4818-4823: "已获得 N 点经验值" in the chat board.
        if (this.ability) this.ability = { ...this.ability, exp: m.recog };
        this.status.addChatLine(`已获得 ${makeLong(m.param, m.tag) >>> 0} 点经验值`);
        return;
      case SM_LEVELUP:
        // ClMain.pas:4825-4833.
        if (this.ability) this.ability = { ...this.ability, level: m.param, exp: m.recog };
        this.status.addChatLine('恭喜！你升级了!');
        return;
      case SM_GOLDCHANGED:
        // ClMain.pas:5078-5085.
        if (m.recog > this.gold) this.status.addChatLine(`${m.recog - this.gold} 金币`);
        this.gold = m.recog;
        return;
      case SM_ADDITEM: {
        // ClMain.pas:5858-5867: AddItemBag and a chat line.
        const it = decodeClientItem(m.body);
        this.inv.addItemBag(it);
        this.status.addChatLine(`${it.name}`);
        return;
      }
      case SM_BAGITEMS:
        this.inv.setBag(decodeItemList(m.body), this.loadLayout());
        this.bagLoaded = true;
        return;
      case SM_DELITEM: {
        const it = decodeClientItem(m.body);
        this.inv.delItem(it.name, it.makeIndex);
        return;
      }
      case SM_DELITEMS: {
        const parts = decodeString(m.body).split('/');
        for (let i = 0; i + 1 < parts.length; i += 2) {
          if (parts[i] !== '' && parts[i + 1] !== '') this.inv.delItem(parts[i], parseInt(parts[i + 1], 10));
        }
        return;
      }
      case SM_DURACHANGE:
        this.inv.setUseDura(m.param, m.recog, makeLong(m.tag, m.series) >>> 0);
        return;
      case SM_SENDUSEITEMS:
        this.inv.setUse(decodeUseItems(m.body));
        return;
      case SM_TAKEON_OK:
      case SM_TAKEOFF_OK:
        // ClMain.pas:5038-5056: the own feature (Recog) and the waiting item.
        if (me) me.feature = m.recog >>> 0;
        if (m.ident === SM_TAKEON_OK) this.inv.takeOnOk();
        else this.inv.takeOffOk();
        return;
      case SM_TAKEON_FAIL:
        this.inv.takeOnFail();
        return;
      case SM_TAKEOFF_FAIL:
        this.inv.takeOffFail();
        return;
      case SM_EAT_OK:
        this.inv.eatOk();
        return;
      case SM_EAT_FAIL:
        this.inv.eatFail();
        return;
      case SM_DROPITEM_SUCCESS:
        this.inv.dropOk(decodeString(m.body), m.recog);
        return;
      case SM_DROPITEM_FAIL:
        this.inv.dropFail(decodeString(m.body), m.recog);
        return;
      case SM_WEIGHTCHANGED:
        // ClMain.pas:5072-5077.
        if (this.ability) this.ability = { ...this.ability, weight: m.recog, wearWeight: m.param, handWeight: m.tag };
        return;
      case SM_FEATURECHANGED: {
        // ClMain.pas:5087-5089 -> PlayScn FeatureChanged: the new look of any actor in view (the own one too).
        const e = this.actors.get(m.recog);
        if (e) e.actor.feature = makeLong(m.param, m.tag) >>> 0;
        return;
      }
      case SM_CHARSTATUSCHANGED: {
        // ClMain.pas:5090-5092, PlayScn.pas:2459-2462: Param/Tag = 32-bit status, Series = m_nHitSpeed (16-bit signed).
        const e = this.actors.get(m.recog);
        if (e) {
          const prevStatus = e.actor.status;
          e.actor.status = makeLong(m.param, m.tag) >>> 0;
          if (e === this.self && (prevStatus & CS_BUBBLE) !== 0 && (e.actor.status & CS_BUBBLE) === 0) {
            this.lastAutoShieldAt = Number.NEGATIVE_INFINITY;
          }
          if ((e.actor.status & CS_HIDE) !== 0 && e !== this.self) {
            if (this.focus === e) this.focus = null;
            if (this.magicLockTarget === e) this.magicLockTarget = null;
          }
        }
        if (m.recog === me?.id) this.hitSpeed = (m.series << 16) >> 16;
        return;
      }
      case SM_SUBABILITY:
        // ClMain.pas:4800-4809.
        this.sub = {
          antiMagic: loByte(m.recog), hit: loByte(m.param), speed: hiByte(m.param), antiPoison: loByte(m.tag),
          poisonRecover: hiByte(m.tag), healthRecover: loByte(m.series), spellRecover: hiByte(m.series),
        };
        return;
      case SM_SENDMYMAGIC:
        this.magics = decodeMagicList(m.body);
        this.syncAutoShieldUi();
        return;
      case SM_ADDMAGIC: {
        const added = decodeClientMagic(m.body);
        const idx = this.magics.findIndex((x) => x.def.id === added.def.id);
        if (idx >= 0) this.magics[idx] = added;
        else this.magics.push(added);
        this.syncAutoShieldUi();
        return;
      }
      case SM_DELMAGIC:
        this.magics = this.magics.filter((x) => x.def.id !== m.recog);
        this.syncAutoShieldUi();
        return;
      case SM_MAGIC_LVEXP: {
        const mag = this.magics.find((x) => x.def.id === m.recog);
        if (mag) {
          mag.level = m.param;
          mag.curTrain = makeLong(m.tag, m.series) >>> 0;
        }
        return;
      }
      case SM_AUTO_HUNT: {
        const on = m.param === 1;
        this.autoHunt = { ...this.autoHunt, enabled: on };
        this.syncAutoHuntUi();
        if (m.body.length > 0) {
          this.status.addChatLine(decodeString(m.body), on ? 0x00ff00 : 0xffcc66, 0x000000);
        }
        return;
      }
      case SM_SPELL: {
        // ClMain.pas:4737-4739, 2456-2470: cast animation + sound (echoed to self only during server-driven 自动挂机).
        const magicId = decodeSpell(m.body);
        if (m.recog === me?.id && !this.autoHunt.enabled) return;
        const e = this.actors.get(m.recog);
        if (!e) return;
        const tx = m.param;
        const ty = m.tag;
        const dir = tx === e.actor.x && ty === e.actor.y ? e.actor.dir : getNextDirection(e.actor.x, e.actor.y, tx, ty);
        this.sounds.playMagicCast(magicId);
        e.actor.enqueue({ action: 'spell', x: tx, y: ty, dir, effect: m.series, magicId, targetX: tx, targetY: ty });
        return;
      }
      case SM_MAGICFIRE: {
        // ClMain.pas:4741-4746, 2472-2490: Series = MakeWord(EffectType, Effect), body = targetId.
        const { targetId, radius } = decodeMagicFireEx(m.body);
        const effectType = loByte(m.series);
        const effect = hiByte(m.series);
        const targetX = m.param;
        const targetY = m.tag;
        const e = this.actors.get(m.recog);
        if (e && e.actor instanceof HumanActor) {
          e.actor.resolveSpell({ effectType, effect, targetX, targetY, targetId, radius });
        } else {
          this.effects.spawn(
            {
              magicId: 0,
              effectType,
              effect,
              startX: e ? e.actor.x : targetX,
              startY: e ? e.actor.y : targetY,
              targetX,
              targetY,
              targetId,
              radius,
            },
            now,
          );
        }
        return;
      }
      case SM_MAGICFIRE_FAIL: {
        const e = this.actors.get(m.recog);
        if (e && e.actor instanceof HumanActor) e.actor.failSpell();
        return;
      }
      case SM_SHOWEVENT:
        this.groundEvents.show(m.recog, m.param, m.tag, m.series, now);
        return;
      case SM_HIDEEVENT:
        this.groundEvents.hide(m.recog);
        return;
      case SM_SPACEMOVE_HIDE:
      case SM_SPACEMOVE_HIDE2: {
        const e = this.actors.get(m.recog);
        this.effects.spawnSpaceMoveHide(e ? e.actor.x : m.param, e ? e.actor.y : m.tag, now, m.ident === SM_SPACEMOVE_HIDE);
        return;
      }
      case SM_SPACEMOVE_SHOW:
      case SM_SPACEMOVE_SHOW2: {
        const d = decodeCharDesc(m.body);
        const dir = loByte(m.series) & 7;
        let e = this.actors.get(m.recog);
        if (!e) {
          e = this.addActor(m.recog, m.param, m.tag, dir, d.feature, now);
        } else {
          e.actor.x = m.param;
          e.actor.y = m.tag;
          e.actor.oldX = m.param;
          e.actor.oldY = m.tag;
          e.actor.dir = dir;
          e.actor.oldDir = dir;
          e.actor.queue.length = 0;
        }
        e.actor.feature = d.feature;
        e.actor.status = d.status;
        this.effects.spawnSpaceMoveShow(m.param, m.tag, m.recog, now, m.ident === SM_SPACEMOVE_SHOW);
        return;
      }
      case SM_SKILL_FLAG:
        switch (m.param) {
          case SKILL_FLAG_PWR:
            this.skillFlags.pwr = true;
            break;
          case SKILL_FLAG_LNG:
            this.skillFlags.lng = true;
            break;
          case SKILL_FLAG_ULNG:
            this.skillFlags.lng = false;
            break;
          case SKILL_FLAG_WID:
            this.skillFlags.wid = true;
            break;
          case SKILL_FLAG_UWID:
            this.skillFlags.wid = false;
            break;
          case SKILL_FLAG_FIR:
            this.skillFlags.fir = true;
            this.sounds.play(S_FIREHIT_READY);
            break;
          default:
            break;
        }
        return;
      case SM_SYSMESSAGE: {
        const text = decodeString(m.body);
        this.addColoredChat(text, m.param);
        if (/^\[攻击模式:\s*.+\]$/.test(text)) {
          this.attackMode = text;
          this.hud.setAttackMode(text);
        }
        return;
      }
      case SM_HEAR: {
        const text = decodeString(m.body);
        this.addColoredChat(text, m.param);
        if (m.recog !== 0) {
          const e = this.actors.get(m.recog);
          if (e) e.actor.say(text, now);
        }
        return;
      }
      case SM_WHISPER: {
        const text = decodeString(m.body);
        this.addColoredChat(text, m.param);
        const arrow = text.indexOf('=>');
        if (arrow > 0) this.chatInput.recordWhisper(text.slice(0, arrow));
        return;
      }
      case SM_GUILDMESSAGE: {
        const text = decodeString(m.body);
        this.addColoredChat(text, m.param);
        this.hud.guild.addChat(text);
        return;
      }
      case SM_MERCHANTSAY: {
        const raw = decodeString(m.body);
        const slash = raw.indexOf('/');
        const npcName = slash >= 0 ? raw.slice(0, slash) : '';
        const text = slash >= 0 ? raw.slice(slash + 1) : raw;
        const prev = this.hud.merchant.current();
        if (prev && prev.npcId !== m.recog) {
          this.hud.menu.close();
          this.hud.sell.close();
        }
        if (me) this.mdlgOrigin = { x: me.x, y: me.y };
        this.hud.openMerchant(m.recog, npcName, text);
        this.hud.ui.toFront(this.hud.merchant.control);
        return;
      }
      case SM_MERCHANTDLGCLOSE:
        this.closeMerchantDialogs();
        return;
      case SM_SENDGOODSLIST: {
        this.hud.merchant.unlock();
        this.hud.sell.close();
        this.hud.menu.openGoods(m.recog, decodeGoodsList(m.body));
        this.hud.bag.control.visible = true;
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.menu.control);
        return;
      }
      case SM_SENDDETAILGOODSLIST: {
        this.hud.merchant.unlock();
        this.hud.sell.close();
        const items = decodeItemList(m.body);
        const itemName = this.pendingDetailItem || (items[0]?.name ?? '');
        this.hud.menu.openDetail(m.recog, itemName, m.tag, items);
        this.hud.bag.control.visible = true;
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.menu.control);
        return;
      }
      case SM_BUYITEM_SUCCESS:
        this.hud.merchant.unlock();
        this.gold = m.recog;
        this.hud.menu.soldOut(makeLong(m.param, m.tag) >>> 0);
        return;
      case SM_BUYITEM_FAIL:
        this.hud.merchant.unlock();
        void this.app.overlay.dialog(buyFailMessage(m.recog), false);
        return;
      case SM_SENDUSERMAKEDRUGITEMLIST: {
        this.hud.merchant.unlock();
        this.hud.sell.close();
        this.hud.menu.openGoods(m.recog, parseMakeDrugList(decodeString(m.body)), true);
        this.hud.bag.control.visible = true;
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.menu.control);
        return;
      }
      case SM_MAKEDRUG_SUCCESS:
        this.gold = m.recog;
        void this.app.overlay.dialog(MAKE_DRUG_OK_MESSAGE, false);
        return;
      case SM_MAKEDRUG_FAIL:
        void this.app.overlay.dialog(makeDrugFailMessage(m.recog), false);
        return;
      case SM_MARKET_LIST: {
        const body = decodeMarketList(m.body);
        if (!body) return;
        this.hud.merchant.unlock();
        this.hud.sell.close();
        this.hud.menu.openMarket(m.recog, body);
        this.hud.bag.control.visible = true;
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.menu.control);
        return;
      }
      case SM_MARKET_SELLBOX:
        this.hud.merchant.unlock();
        this.hud.menu.close();
        this.hud.sell.open('market', m.recog);
        this.hud.bag.control.visible = true;
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.sell.control);
        return;
      case SM_MARKET_SELL_RESULT:
        if (m.param === 1) this.hud.sell.confirmOk();
        else this.hud.sell.confirmFail();
        return;
      case SM_SENDUSERSELL:
      case SM_SENDUSERREPAIR:
      case SM_SENDUSERSTORAGEITEM: {
        this.hud.merchant.unlock();
        this.hud.menu.close();
        const mode = m.ident === SM_SENDUSERSELL ? 'sell' : m.ident === SM_SENDUSERREPAIR ? 'repair' : 'storage';
        this.hud.sell.open(mode, m.recog);
        this.hud.bag.control.visible = true;
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.sell.control);
        return;
      }
      case SM_SENDBUYPRICE:
      case SM_SENDREPAIRCOST:
        if (this.hud.sell.heldItem) this.hud.sell.setPrice(m.recog);
        return;
      case SM_USERSELLITEM_OK:
        this.hud.merchant.unlock();
        this.gold = m.recog;
        this.hud.sell.confirmOk();
        return;
      case SM_USERSELLITEM_FAIL:
        this.hud.merchant.unlock();
        this.hud.sell.confirmFail();
        void this.app.overlay.dialog('你不能卖这个物品.', false);
        return;
      case SM_USERREPAIRITEM_OK:
        this.hud.merchant.unlock();
        this.gold = m.recog;
        this.hud.sell.confirmOk({ dura: m.param, duraMax: m.tag });
        return;
      case SM_USERREPAIRITEM_FAIL:
        this.hud.merchant.unlock();
        this.hud.sell.confirmFail();
        void this.app.overlay.dialog('你不能修理该物品。', false);
        return;
      case SM_STORAGE_OK:
        this.hud.merchant.unlock();
        this.hud.sell.confirmOk();
        return;
      case SM_STORAGE_FULL:
      case SM_STORAGE_FAIL:
        this.hud.merchant.unlock();
        this.hud.sell.confirmFail();
        void this.app.overlay.dialog(m.ident === SM_STORAGE_FULL ? '仓库已满。请取出在放' : '保管失败。', false);
        return;
      case SM_SAVEITEMLIST:
        this.hud.merchant.unlock();
        this.hud.sell.close();
        this.hud.menu.openStorage(m.recog, decodeItemList(m.body));
        this.hud.bag.control.visible = true;
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.menu.control);
        return;
      case SM_TAKEBACKSTORAGEITEM_OK:
        this.hud.merchant.unlock();
        this.hud.menu.removeStorage(m.recog >>> 0);
        return;
      case SM_TAKEBACKSTORAGEITEM_FULLBAG:
      case SM_TAKEBACKSTORAGEITEM_FAIL:
        this.hud.merchant.unlock();
        void this.app.overlay.dialog(
          m.ident === SM_TAKEBACKSTORAGEITEM_FULLBAG ? '背包已满。' : '你不能取回。',
          false,
        );
        return;
      case SM_MENU_OK: {
        this.hud.merchant.unlock();
        const text = m.body.length > 0 ? decodeString(m.body) : '';
        if (text !== '') void this.app.overlay.dialog(text, false);
        return;
      }
      case SM_GROUPMODECHANGED:
        this.hud.group.setAllowGroup(m.param > 0);
        return;
      case SM_CREATEGROUP_OK:
        this.hud.group.setAllowGroup(true);
        return;
      case SM_CREATEGROUP_FAIL: {
        const msg =
          m.recog === -1
            ? '创建队伍失败，人数已到最大'
            : m.recog === -2
              ? '无法创建队伍，请重新创建'
              : m.recog === -3
                ? '对方已经加入其他小组'
                : m.recog === -4
                  ? '对方不允许组队或拒绝组队'
                  : '创建小组失败。';
        void this.app.overlay.dialog(msg, false);
        return;
      }
      case SM_GROUPADDMEM_OK:
      case SM_GROUPDELMEM_OK:
        return;
      case SM_GROUPADDMEM_FAIL: {
        const msg =
          m.recog === -1
            ? '只有小组组长才能添加队员'
            : m.recog === -2
              ? '无法找到该玩家'
              : m.recog === -3
                ? '对方已经加入小组'
                : m.recog === -4
                  ? '对方不允许组队。'
                  : m.recog === -5
                    ? '小组成员人数已满'
                    : '添加队员失败。';
        void this.app.overlay.dialog(msg, false);
        return;
      }
      case SM_GROUPDELMEM_FAIL: {
        const msg =
          m.recog === -1
            ? '编组还未成立或者您不是组长。'
            : m.recog === -2
              ? '输入的人物名称不正确！'
              : m.recog === -3
                ? '此人不在本组中！'
                : '删除队员失败。';
        void this.app.overlay.dialog(msg, false);
        return;
      }
      case SM_GROUPCANCEL:
        this.hud.group.setMembers([]);
        return;
      case SM_GROUPMEMBERS:
        this.hud.group.setMembers(decodeString(m.body).split('/').filter((s) => s.length > 0));
        return;
      case SM_SERVERCONFIG: {
        // ClMain.pas:6980-7012 ClientGetServerConfig. Only the HP display switches are used; the other TClientConf
        // fields keep the client constants above (they match what this server sends).
        const conf = decodeClientConf(m.body);
        hpDisplay.allBars = conf.boShowRedHPLable;
        hpDisplay.numbers = conf.boShowHPNumber;
        // Not Delphi: Tag = player speed x 100 (server MIR2_PLAYER_SPEED); 0 from a Delphi server = 100.
        moveClock.playerSpeed = m.tag >= 100 && m.tag <= 300 ? m.tag / 100 : 1;
        this.autoFireSword = (m.series & SERVER_CONFIG_AUTO_FIRE_SWORD) !== 0;
        return;
      }
      case SM_MAPDESCRIPTION:
        // ClMain.pas:5820-5829: the title is the body up to the first #13; Recog (map music) is not ported.
        this.hud.setMapTitle(decodeString(m.body).split('\r')[0]);
        return;
      case SM_AREASTATE:
        this.areaState = m.recog;
        this.hud.setAreaState(m.recog);
        return;
      case SM_READMINIMAP_OK:
        this.hud.miniMap.setMapIndex(m.param);
        return;
      case SM_SENDUSERSTATE:
        // ClMain.pas:5450-5452 ClientGetSendUserState -> FrmDlg.OpenUserState.
        this.hud.userState.open(decodeUserState(m.body));
        this.hud.ui.toFront(this.hud.userState.control);
        return;
      case SM_READMINIMAP_FAIL:
        // ClMain.pas:5442-5446; after a map change the minimap only hides (MiniMapView.unavailable).
        if (this.hud.miniMap.unavailable()) this.status.addChatLine('没有可用的小地图。', 0xffffff, 0xff0000);
        return;
      case SM_DEALMENU:
        this.closeMerchantDialogs();
        this.hud.deal.open(decodeString(m.body), me?.name ?? '');
        this.hud.bag.control.visible = true;
        this.hud.bag.setPosition(BAG_DEFAULT_POS.x, BAG_DEFAULT_POS.y);
        this.hud.ui.toFront(this.hud.bag.control);
        this.hud.ui.toFront(this.hud.deal.control);
        return;
      case SM_DEALTRY_FAIL:
        void this.app.overlay.dialog('交易被取消。要正确交易你必须和对方面对面。', false);
        return;
      case SM_DEALADDITEM_OK:
        this.hud.deal.addItemOk();
        return;
      case SM_DEALADDITEM_FAIL:
        this.hud.deal.addItemFail();
        return;
      case SM_DEALDELITEM_OK:
      case SM_DEALDELITEM_FAIL:
        return;
      case SM_DEALREMOTEADDITEM:
        this.hud.deal.remoteAddItem(decodeClientItem(m.body));
        return;
      case SM_DEALREMOTEDELITEM:
        this.hud.deal.remoteDelItem(decodeClientItem(m.body));
        return;
      case SM_DEALCHGGOLD_OK:
      case SM_DEALCHGGOLD_FAIL:
        this.hud.deal.setMyGold(m.recog);
        this.gold = makeLong(m.param, m.tag) >>> 0;
        return;
      case SM_DEALREMOTECHGGOLD:
        this.hud.deal.setRemoteGold(m.recog);
        return;
      case SM_DEALCANCEL:
        if (this.hud.deal.pendingItem) this.hud.deal.addItemFail();
        this.hud.deal.completeDeal();
        return;
      case SM_DEALSUCCESS:
        this.hud.deal.completeDeal();
        return;
      case SM_CHANGEGUILDNAME:
        decodeString(m.body);
        return;
      case SM_OPENGUILDDLG:
        this.hud.guild.openHome(decodeGuildHome(m.body));
        this.hud.ui.toFront(this.hud.guild.control);
        return;
      case SM_OPENGUILDDLG_FAIL:
        this.status.addChatLine('您还没有加入行会！', 0xffff00);
        return;
      case SM_SENDGUILDMEMBERLIST: {
        const ranks = decodeGuildMemberList(m.body);
        this.hud.guild.setMembers(ranks);
        if (this.pendingGradeEdit) {
          this.pendingGradeEdit = false;
          void this.promptGuildGrade(ranks);
        }
        return;
      }
      case SM_GUILDADDMEMBER_OK:
      case SM_GUILDDELMEMBER_OK:
        if (this.hud.guild.isOpen()) this.app.send(makeMessage(CM_GUILDMEMBERLIST));
        return;
      case SM_GUILDADDMEMBER_FAIL:
        this.status.addChatLine(
          m.recog === 1 ? '您没有权限添加行会成员。'
            : m.recog === 2 ? '无法找到该玩家。'
            : m.recog === 3 ? '该玩家已经加入了行会。'
            : m.recog === 4 ? '对方不允许加入行会。'
            : m.recog === 5 ? '行会成员人数已达上限。'
            : '添加行会成员失败。',
          0xff5555,
        );
        return;
      case SM_GUILDDELMEMBER_FAIL:
        this.status.addChatLine(
          m.recog === 1 ? '您没有权限删除行会成员。'
            : m.recog === 2 ? '该玩家不在行会中。'
            : '不能踢出该成员。',
          0xff5555,
        );
        return;
      case SM_GUILDRANKUPDATE_FAIL:
        this.status.addChatLine(`修改行会职位失败 (错误码 ${m.recog})。`, 0xff5555);
        return;
      case SM_BUILDGUILD_OK:
        this.status.addChatLine('行会创立成功！', 0xffff00);
        return;
      case SM_BUILDGUILD_FAIL:
        this.status.addChatLine(
          m.recog === -1 ? '您已经加入了其他行会。'
            : m.recog === -2 ? '建立行会需要100万金币。'
            : m.recog === -3 ? '建立行会需要沃玛号角。'
            : '行会名称不合法或已被使用。',
          0xff5555,
        );
        return;
      case SM_GUILDMAKEALLY_OK:
        this.status.addChatLine('行会联盟已建立。', 0x55ff55);
        if (this.hud.guild.isOpen()) this.app.send(makeMessage(CM_GUILDHOME));
        return;
      case SM_GUILDMAKEALLY_FAIL:
        this.status.addChatLine('行会联盟失败：请确认双方掌门面对面且已允许联盟。', 0xff5555);
        return;
      case SM_GUILDBREAKALLY_OK:
        this.status.addChatLine('已解除行会联盟。', 0xffff00);
        if (this.hud.guild.isOpen()) this.app.send(makeMessage(CM_GUILDHOME));
        return;
      case SM_GUILDBREAKALLY_FAIL:
        this.status.addChatLine('解除行会联盟失败。', 0xff5555);
        return;
      case SM_NEWMAP:
      case SM_CHANGEMAP:
        this.pendingMap = decodeString(m.body);
        return;
      case SM_LOGON:
        this.relogon(m, now);
        this.sendShieldLock();
        return;
      case SM_ACTION_GOOD:
        this.actionLockAt = -1; // '+GOOD': ActionLock off (ClMain.pas:4214-4217)
        return;
      case SM_ACTION_FAIL:
        this.actionFailed(now);
        return;
      default:
        return;
    }
  }

  debugActors(): DebugActor[] {
    return [...this.actors.values()].filter((e) => e !== this.self).map((e) => toDebug(e.actor));
  }

  debugSelf(): DebugActor | null {
    return this.self ? toDebug(this.self.actor) : null;
  }

  debugItems(): DebugItem[] {
    return this.items.list();
  }

  debugStatus(): DebugStatus | null {
    const a = this.ability;
    if (!a) return null;
    return {
      level: a.level, exp: a.exp, maxExp: a.maxExp, hp: a.hp, maxHp: a.maxHp, mp: a.mp, maxMp: a.maxMp, gold: this.gold,
      bag: this.inv.items().map((i) => i.name), ac: a.ac, dc: a.dc, weight: a.weight, wearWeight: a.wearWeight,
      handWeight: a.handWeight,
    };
  }

  debugScreenRect(id: number): DebugRect | null {
    const r = this.actors.get(id)?.sprite.bodyRect();
    if (!r) return null;
    const p = this.renderer.world.position;
    return { x: r.x + p.x, y: r.y + p.y, w: r.w, h: r.h };
  }

  /** The actor a click at game pixel (x, y) would pick (live actors only), or null. */
  debugPickAt(x: number, y: number): number | null {
    return this.pick(x, y, true, this.clockNow())?.actor.id ?? null;
  }

  debugChat(): string[] {
    return [...this.status.chatLines()];
  }

  debugBag(): DebugBagItem[] {
    return this.inv.bag.flatMap((b, slot) =>
      b ? [{ slot, name: b.name, makeIndex: b.makeIndex, stdMode: b.stdMode, dura: b.dura, duraMax: b.duraMax }] : [],
    );
  }

  debugUseItems(): (string | null)[] {
    return this.inv.use.map((u) => u?.name ?? null);
  }

  debugUseDura(): (number | null)[] {
    return this.inv.use.map((u) => u?.dura ?? null);
  }

  debugMoving(): string | null {
    return this.inv.moving?.item.name ?? null;
  }

  debugWindows(): DebugWindows {
    return {
      bag: this.hud.bag.control.visible,
      state: this.hud.state.control.visible,
      statePage: this.hud.state.page,
      keySel: this.hud.keySel.control.visible,
      magicPage: this.hud.state.magicPage,
      merchant: this.hud.merchant.control.visible,
      menu: this.hud.menu.control.visible,
      sell: this.hud.sell.control.visible,
      group: this.hud.group.control.visible,
      deal: this.hud.deal.control.visible,
      guild: this.hud.guild.control.visible,
      miniMap: this.hud.miniMap.mode,
    };
  }

  debugDeal(): DebugDealState {
    return this.hud.deal.debugState();
  }

  debugGuild(): DebugGuildState {
    return this.hud.guild.debugState();
  }

  debugMiniMap(): DebugMiniMapState {
    return this.hud.miniMap.debugState();
  }

  debugUserState(): DebugUserState | null {
    return this.hud.userState.debugState();
  }

  debugAreaState(): number {
    return this.areaState;
  }

  debugAttackMode(): string {
    return this.attackMode;
  }

  debugMap(): string {
    return this.mapName;
  }

  debugMapPosition(): string {
    return this.hud.mapPosition;
  }

  debugMerchant(): DebugMerchant {
    return this.hud.merchant.debugState();
  }

  debugMenuRows(): DebugMenuRow[] {
    if (!this.hud.menu.isOpen()) return [];
    return this.hud.menu.visibleRows().map((r) => ({
      index: r.index,
      name: r.name,
      priceText: r.priceText,
      duraText: r.duraText,
      subMenu: r.subMenu,
      selected: r.selected,
    }));
  }

  debugGroup(): DebugGroup {
    return { allow: this.hud.group.allowGroup, members: [...this.hud.group.members] };
  }

  debugBubbles(): DebugBubble[] {
    const now = this.clockNow();
    const out: DebugBubble[] = [];
    for (const e of this.actors.values()) {
      const text = e.actor.activeSay(now);
      if (text !== null) out.push({ id: e.actor.id, name: e.actor.name, text });
    }
    return out;
  }

  debugMagics(): DebugMagic[] {
    return this.magics.map((m) => ({
      id: m.def.id,
      name: m.def.name,
      level: m.level,
      curTrain: m.curTrain,
      maxTrain: nextTrain(m.def, m.level),
      key: m.key,
      effectType: m.def.effectType,
      effect: m.def.effect,
    }));
  }

  debugSkillFlags(): DebugSkillFlags {
    return { ...this.skillFlags };
  }

  debugEffects(): DebugMagicEffect[] {
    return this.effects.debugEffects();
  }

  debugEvents(): DebugGroundEvent[] {
    return this.groundEvents.debugEvents();
  }

  debugSounds(): number[] {
    return this.sounds.recentSounds();
  }

  /** Screen rectangle of a shown control: 'bag-slot-N', 'deal-slot-N', 'deal-remote-slot-N', 'belt-N', 'state-slot-N', or control name. */
  debugUiRect(name: string): DebugRect | null {
    const slot = /^bag-slot-(\d+)$/.exec(name);
    if (slot) {
      const grid = this.hud.bag.grid;
      const n = Number(slot[1]) - 6;
      if (n < 0 || !grid.shown()) return null;
      return grid.cellRect(n % BAG_COLS, Math.floor(n / BAG_COLS));
    }
    const dealSlot = /^deal-(remote-)?slot-(\d+)$/.exec(name);
    if (dealSlot) {
      const grid = dealSlot[1] ? this.hud.deal.remoteGrid : this.hud.deal.selfGrid;
      const n = Number(dealSlot[2]);
      if (n < 0 || !grid.shown()) return null;
      return grid.cellRect(n % DEAL_COLS, Math.floor(n / DEAL_COLS));
    }
    for (const w of this.hud.ui.windows) {
      const c = w.find(name);
      if (c) return c.shown() ? c.screenRect() : null;
    }
    return null;
  }

  /** The own sex (the dress byte of the feature, PlayScn.pas:2262). */
  private sex(): number {
    const me = this.self?.actor;
    return me ? sexOfDress(dressOf(me.feature)) : 0;
  }

  private ensureMonsterLib(appr: number): void {
    const lib = monsterLibrary(appr);
    if (this.preloadedMon.has(appr)) return;
    this.preloadedMon.add(appr);
    const base = monsterOffset(appr);
    this.app.loader.preloadFrame(lib, base);
    this.app.loader.preloadFrame(lib, base + 250);
  }

  private playHumanHitSound(actor: HumanActor, action: ActorMove['action']): void {
    const weaponLook = weaponOf(actor.feature) >>> 1;
    if (isWarriorHitAction(action)) {
      this.sounds.playWarriorHit(action, weaponLook, sexOfDress(dressOf(actor.feature)));
    } else {
      this.sounds.playWeaponHit(weaponLook);
    }
  }

  private loadLayout(): number[] | null {
    try {
      const raw = localStorage.getItem(layoutKey(this.self?.actor.name ?? ''));
      const v = raw ? (JSON.parse(raw) as unknown) : null;
      return Array.isArray(v) && v.every((x) => typeof x === 'number') ? (v as number[]) : null;
    } catch {
      return null;
    }
  }

  /** Savebags (ClMain.pas:1736): keep the slot layout in localStorage after every bag change. */
  private saveLayout(): void {
    if (!this.bagLoaded || this.inv.version === this.savedVersion) return;
    this.savedVersion = this.inv.version;
    try {
      localStorage.setItem(layoutKey(this.self?.actor.name ?? ''), JSON.stringify(this.inv.layout()));
    } catch {
      // storage full or disabled: the layout is lost, as without the .itm file
    }
  }

  /** CM_TAKEONITEM / CM_TAKEOFFITEM / CM_EAT / CM_DROPITEM: Recog MakeIndex, Param slot, body the name (ClMain.pas:3605-3643). */
  private sendRequest(ident: number, r: ItemRequest | null): void {
    if (!r) return;
    this.app.send(makeMessage(ident, { recog: r.makeIndex, param: ident === CM_TAKEONITEM || ident === CM_TAKEOFFITEM ? r.where : 0 }, encodeString(r.name)));
  }

  /** DItemGridDblClick / DBelt1DblClick (FState.pas:4076-4097, 4790-4829); Ctrl moves a bag item to the belt. */
  private bagDblClick(idx: number, ctrl: boolean): void {
    if (ctrl && idx >= 6) {
      const held = this.inv.moving && this.inv.moving.index === idx ? this.inv.moving.item : null;
      const it = held ?? this.inv.bag[idx];
      if (!it) return;
      if (held) this.inv.moving = null;
      else this.inv.bag[idx] = null;
      this.inv.addItemBag(it);
      return;
    }
    const r = this.inv.dblClickBag(idx, this.clockNow());
    if (r.eat) this.sendRequest(CM_EAT, r.eat);
    if (r.takeOn) this.sendRequest(CM_TAKEONITEM, r.takeOn);
  }

  /** Keys 1-6: EatItem on the belt slot (ClMain.pas:2295-2297). */
  private eatBelt(idx: number): void {
    this.sendRequest(CM_EAT, this.inv.eat(idx, this.clockNow()));
  }

  /** DBackgroundBackgroundClick (FState.pas:1944-1970): gold asks for the amount; a bag item is dropped. */
  private async dropOnWorld(): Promise<void> {
    const mv = this.inv.moving;
    if (!mv) return;
    if (mv.index === MOVING_GOLD || mv.item.name === GOLD_NAME) {
      this.inv.moving = null;
      const text = await this.app.overlay.dialog(MSG_DROP_GOLD, true);
      const amount = text === null ? 0 : Number.parseInt(text.trim(), 10);
      if (Number.isInteger(amount) && amount > 0) this.app.send(makeMessage(CM_DROPGOLD, { recog: amount }));
      return;
    }
    this.sendRequest(CM_DROPITEM, this.inv.dropMoving());
  }

  /** AppLogout (ClMain.pas:1723-1741): confirm, CM_SOFTCLOSE, back to character select (which queries the list). */
  private async restart(): Promise<void> {
    if (this.app.overlay.hasDialog()) return;
    if ((await this.app.overlay.dialog(MSG_RESTART, false)) === null) return;
    this.saveLayout();
    this.app.send(makeMessage(CM_SOFTCLOSE), makeMessage(CM_QUERYCHR));
    await this.app.switchTo(new SelectScene(this.app, []));
  }

  private createSelf(logon: GameMessage, now: number): void {
    const body = decodeLogon(logon.body);
    this.self = this.addActor(logon.recog, logon.param, logon.tag, loByte(logon.series) & 7, body.feature, now, true);
    this.self.actor.status = body.status;
    if (this.ability) {
      this.self.actor.hp = this.ability.hp;
      this.self.actor.maxHp = this.ability.maxHp;
      this.self.actor.struckFrameMs = Math.max(80, 200 - this.ability.level * 5);
    }
  }

  private addColoredChat(text: string, colorParam: number): void {
    if (colorParam === 0) {
      this.status.addChatLine(text);
    } else {
      this.status.addChatLine(text, mirRgb(loByte(colorParam)), mirRgb(hiByte(colorParam)));
    }
  }

  private closeMerchantDialogs(): void {
    this.mdlgOrigin = null;
    this.pendingDetailItem = '';
    this.hud.merchant.close();
    this.hud.menu.close();
    this.hud.sell.close();
    this.hud.bag.setPosition(BAG_DEFAULT_POS.x, BAG_DEFAULT_POS.y);
  }

  private requestDeal(): void {
    this.app.send(makeMessage(CM_DEALTRY, {}, encodeString('')));
  }

  private toggleGuild(): void {
    if (this.hud.guild.isOpen()) {
      this.hud.guild.close();
      return;
    }
    this.app.send(makeMessage(CM_OPENGUILDDLG));
  }

  private toggleAttackMode(): void {
    this.app.send(makeMessage(CM_SAY, {}, encodeString('@AttackMode')));
  }

  /** Market 寄售: the sell box's OK asks the price (game-art box, guide price first); Cancel puts the item back. */
  private async askMarketPrice(npcId: number, item: ClientItem): Promise<void> {
    const guide = marketGuidePrice(item);
    const box = this.hud.priceBox;
    if (guide <= 0 || !box) {
      this.hud.sell.confirmFail();
      return;
    }
    const price = await box.ask(`寄售 ${item.name}\\参考价 ${guide} 金币，请输入你的价格：`, guide);
    if (price === null) {
      this.hud.sell.confirmFail();
      return;
    }
    this.app.send(makeMessage(CM_MARKET_SELL, { recog: npcId, param: loWord(item.makeIndex), tag: hiWord(item.makeIndex) }, encodeString(String(price))));
  }

  private async promptDealGold(): Promise<void> {
    if (this.app.overlay.hasDialog()) return;
    const raw = await this.app.overlay.dialog('请输入交易金币数量：', true);
    if (raw === null) return;
    const amount = Number.parseInt(raw.trim(), 10);
    if (Number.isInteger(amount) && amount > 0) this.app.send(makeMessage(CM_DEALCHGGOLD, { recog: amount }));
  }

  private async promptGuildText(kind: 'add' | 'del' | 'break' | 'war'): Promise<void> {
    if (this.app.overlay.hasDialog()) return;
    const prompt =
      kind === 'add'
        ? '请输入您想要让加入行会的玩家姓名：'
        : kind === 'del'
          ? '请输入您想从行会删除的玩家姓名：'
          : kind === 'break'
            ? '请输入您想要取消联盟的行会名称：'
            : '请输入宣战的敌对行会名称（需在国王处确认或消耗3万金币）：';
    const raw = await this.app.overlay.dialog(prompt, true);
    if (raw === null) return;
    const val = raw.trim();
    if (val === '') return;
    if (kind === 'add') this.app.send(makeMessage(CM_GUILDADDMEMBER, {}, encodeString(val)));
    else if (kind === 'del') this.app.send(makeMessage(CM_GUILDDELMEMBER, {}, encodeString(val)));
    else if (kind === 'break') this.app.send(makeMessage(CM_GUILDBREAKALLY, {}, encodeString(val)));
    else this.app.send(makeMessage(CM_SAY, {}, encodeString(`@行会战 ${val}`)));
  }

  private async promptGuildNotice(notices: readonly string[]): Promise<void> {
    if (this.app.overlay.hasDialog()) return;
    const raw = await this.app.overlay.memoDialog('[修改行会公告内容]', notices.join('\n'));
    if (raw === null) return;
    this.app.send(makeMessage(CM_GUILDUPDATENOTICE, {}, encodeString(raw.replace(/\r?\n/g, '\r'))));
  }

  private async promptGuildGrade(ranks: readonly { rankNo: number; rankName: string; members: string[] }[]): Promise<void> {
    if (this.app.overlay.hasDialog()) return;
    if (ranks.length === 0) {
      this.pendingGradeEdit = true;
      this.app.send(makeMessage(CM_GUILDMEMBERLIST));
      return;
    }
    const raw = await this.app.overlay.memoDialog('[修改行会成员的等级和职位]', encodeRankEditText(ranks).replace(/\r/g, '\n'));
    if (raw === null) return;
    this.app.send(makeMessage(CM_GUILDUPDATERANKINFO, {}, encodeString(raw.replace(/\r?\n/g, '\r'))));
  }

  private submitChat(rawText: string): void {
    if (rawText.trim() === '') return;
    this.app.send(makeMessage(CM_SAY, {}, encodeString(rawText)));
    if (rawText.startsWith('/')) {
      const match = /^\s*(\S+)(?:\s+(.*))?$/.exec(rawText.slice(1));
      if (match) {
        const targetName = match[1];
        const msg = match[2] ?? '';
        this.chatInput.recordWhisper(targetName);
        this.status.addChatLine(msg !== '' ? `=> ${targetName} ${msg}` : `=> ${targetName}`, mirRgb(180), mirRgb(255));
      }
    }
  }

  private async promptScriptInput(npcId: number, cmd: string): Promise<void> {
    if (this.app.overlay.hasDialog()) {
      this.hud.merchant.unlock();
      return;
    }
    const prompt = cmd === '@@buildguildnow' ? '创建行会，请输入行会名称。' : '请输入。';
    const raw = await this.app.overlay.dialog(prompt, true);
    if (raw === null) {
      this.hud.merchant.unlock();
      return;
    }
    this.app.send(makeMessage(CM_MERCHANTDLGSELECT, { recog: npcId }, encodeString(`${cmd}\r${raw.trim()}`)));
  }

  private async promptGroupAction(kind: 'create' | 'add' | 'del'): Promise<void> {
    if (this.app.overlay.hasDialog()) return;
    const prompt =
      kind === 'create'
        ? '请输入要组队的人物名称。'
        : kind === 'add'
          ? '请输入要添加到小组的人物名称。'
          : '请输入要从小组中删除的人物名称。';
    const raw = await this.app.overlay.dialog(prompt, true);
    if (raw === null) return;
    const who = raw.trim();
    if (who === '') return;
    const ident = kind === 'create' ? CM_CREATEGROUP : kind === 'add' ? CM_ADDGROUPMEMBER : CM_DELGROUPMEMBER;
    this.app.send(makeMessage(ident, {}, encodeString(who)));
  }

  /**
   * SM_NEWMAP + SM_LOGON while playing (the M2 respawn / SpaceMove): same map -> clear actors, ground items, events and
   * effects (ClearActors) and make the own actor again; another map -> hot-swap the map and renderer in place.
   */
  private relogon(m: GameMessage, now: number): void {
    const hadNewMap = this.pendingMap !== null;
    const map = this.pendingMap;
    this.pendingMap = null;
    if (map !== null && map !== this.mapName) {
      void this.swapMap(map, m);
      return;
    }
    if (hadNewMap) {
      this.closeMerchantDialogs();
      this.skillFlags = { pwr: false, lng: false, wid: false, fir: false };
    }
    const name = this.self?.actor.name ?? '';
    for (const id of [...this.actors.keys()]) this.removeActor(id, true);
    this.self = null;
    this.items.clear();
    this.groundEvents.clear();
    this.effects.clear();
    this.floatingText.clear();
    this.spellBuffer.clear();
    this.target = null;
    this.attackTarget = null;
    this.magicLockTarget = null;
    this.focus = null;
    this.actionLockAt = -1;
    this.createSelf(m, now);
    this.self!.actor.name = name;
  }

  /** Not Delphi: when the bot dots were last asked for (GET /api/bots/dots), and an ask is under way. */
  private botDotsAt = -Infinity;
  private botDotsBusy = false;

  /** Not Delphi: every 2 s while a minimap is open, the cells of the AI bots (white) and monsters (red) on this map. */
  private pollBotDots(): void {
    const t = performance.now();
    if (this.botDotsBusy || t - this.botDotsAt < 2000 || !this.hud.miniMap.wantsBotDots) return;
    this.botDotsAt = t;
    this.botDotsBusy = true;
    const map = this.mapName;
    void fetch(`/api/bots/dots?map=${encodeURIComponent(map)}`)
      .then(async (res) => (res.ok ? ((await res.json()) as { dots?: [number, number][]; monsters?: [number, number][]; bosses?: BossArea[] }) : null))
      .then((body) => {
        if (!body || map !== this.mapName || this.view.destroyed) return;
        this.hud.miniMap.setBotDots(body.dots ?? []);
        this.hud.miniMap.setMonsterDots(body.monsters ?? []);
        if (body.bosses) this.hud.miniMap.setBosses(body.bosses);
      })
      .catch(() => undefined)
      .finally(() => { this.botDotsBusy = false; });
  }

  /** Not Delphi: the gate cells and boss areas of `map` for the minimap (GET /api/gates). No markers when it fails. */
  private async loadGates(map: string): Promise<void> {
    try {
      const res = await fetch(`/api/gates?map=${encodeURIComponent(map)}`);
      if (!res.ok) return;
      const body = (await res.json()) as { gates?: MiniMapGate[]; bosses?: BossArea[] };
      if (map === this.mapName && !this.view.destroyed) {
        this.hud.miniMap.setGates(body.gates ?? []);
        this.hud.miniMap.setBosses(body.bosses ?? []);
      }
    } catch {
      // no server answer: the minimap has no gate markers
    }
  }

  private async swapMap(nextMap: string, logonMsg: GameMessage): Promise<void> {
    this.swappingMap = true;
    this.closeMerchantDialogs();
    this.hud.deal.completeDeal();
    this.hud.miniMap.resetForMapChange();
    const savedName = this.self?.actor.name ?? '';
    for (const id of [...this.actors.keys()]) this.removeActor(id, true);
    this.self = null;
    this.items.clear();
    this.groundEvents.clear();
    this.effects.clear();
    this.floatingText.clear();
    this.spellBuffer.clear();
    this.target = null;
    this.attackTarget = null;
    this.magicLockTarget = null;
    this.focus = null;
    this.actionLockAt = -1;
    this.skillFlags = { pwr: false, lng: false, wid: false, fir: false };
    try {
      const res = await fetch(`/assets/maps/${encodeURIComponent(nextMap)}.map`);
      if (!res.ok) throw new Error(`map ${nextMap}: HTTP ${res.status}`);
      const parsed = parseMap(new Uint8Array(await res.arrayBuffer()));
      if (this.view.destroyed) return;
      this.groundEvents.container.removeFromParent();
      this.ghosts.container.removeFromParent();
      this.effects.container.removeFromParent();
      const oldRenderer = this.renderer;
      this.view.removeChildren();
      oldRenderer.destroy();
      this.smoothCam.reset();
      this.mapName = nextMap;
      this.hud.miniMap.setGates([]);
      void this.loadGates(nextMap);
      this.grid = walkGridFromMap(parsed);
      this.renderer = new MapRenderer(this.app.loader, parsed);
      this.renderer.world.addChildAt(this.groundEvents.container, 3);
      this.renderer.world.addChild(this.ghosts.container, this.effects.container);
      this.items = new GroundItems(this.app.loader, this.renderer.objects, this.names);
      this.view.addChild(this.renderer.world);
      this.createSelf(logonMsg, this.clockNow());
      if (savedName) this.self!.actor.name = savedName;
      this.swappingMap = false;
      for (const queued of this.mapSwapQueue.splice(0)) this.handle(queued);
      this.frame(0);
    } catch (err) {
      this.swappingMap = false;
      this.mapSwapQueue.length = 0;
      throw err;
    }
  }

  private frame(deltaMs: number): void {
    const me = this.self;
    if (!me) return;
    this.pollBotDots();
    const now = this.clockNow();
    this.moveElapsed = Math.min(this.moveElapsed + deltaMs, MAX_CATCH_UP_MS);
    // Not Delphi: with a player speed (SM_SERVERCONFIG Tag), players move on their own faster tick.
    const split = moveClock.playerSpeed !== 1;
    while (this.moveElapsed >= MOVE_TICK_MS) {
      this.moveElapsed -= MOVE_TICK_MS;
      moveClock.tickAt = now - this.moveElapsed; // nominal time of this tick, for smooth movement
      this.moveTick(now, split ? (a) => !a.isPlayer : () => true);
    }
    if (split) {
      const ms = playerTickMs();
      this.playerMoveElapsed = Math.min(this.playerMoveElapsed + deltaMs, MAX_CATCH_UP_MS);
      while (this.playerMoveElapsed >= ms) {
        this.playerMoveElapsed -= ms;
        moveClock.playerTickAt = now - this.playerMoveElapsed;
        this.moveTick(now, (a) => a.isPlayer);
      }
    }
    this.mouseTimerElapsed += deltaMs;
    if (this.mouseTimerElapsed >= MOUSE_TIMER_MS) {
      this.mouseTimerElapsed = 0;
      this.mouseTimer(now);
    }
    for (const e of this.actors.values()) e.actor.update(now);
    for (const e of this.actors.values()) {
      if (e.actor instanceof HumanActor) {
        for (const fire of e.actor.consumeLaunchedSpells()) {
          this.effects.spawn(fire, now);
        }
      }
    }
    this.flushSpellBuffer(now);
    this.tryAutoMagicShield(now);
    this.processAction(now);
    if (
      this.mdlgOrigin &&
      (me.actor.death || Math.abs(me.actor.x - this.mdlgOrigin.x) >= 8 || Math.abs(me.actor.y - this.mdlgOrigin.y) >= 8)
    ) {
      this.closeMerchantDialogs();
    }
    const v = me.actor.view(now);
    const off = this.smoothCam.update(worldOffset(v), deltaMs, moveClock.smooth);
    this.renderer.world.position.set(off.x, off.y);
    this.worldOverlay.position.set(off.x, off.y);
    this.renderer.setCenter(v.rx, v.ry);
    this.renderer.tick(deltaMs);
    this.groundEvents.update(now);
    this.effects.update(now);
    this.floatingText.update(now);
    this.updateFocus(now);
    for (const e of this.actors.values()) {
      if (e.sprite instanceof MonsterSprite) {
        e.sprite.setNameVisible(e === this.focus);
        e.sprite.update(e.actor as MonsterActor, now);
      } else {
        (e.sprite as ActorSprite).update(e.actor as HumanActor, now);
      }
    }
    this.ghosts.update([me.actor, this.focus?.actor ?? null], now);
    const dead = me.actor.death;
    if (dead !== this.greyOn) {
      // PlayScn.pas:1476-1477: a dead player sees the map grey (g_DeathColorEffect = ceGrayScale).
      this.greyOn = dead;
      this.syncWorldFilters(dead);
    }
    const a = this.ability;
    const zero = { lo: 0, hi: 0 };
    const hint = { job: this.job, level: a?.level ?? 1, dc: a?.dc ?? zero, mc: a?.mc ?? zero, sc: a?.sc ?? zero };
    const miniActors = this.hud.miniMap.mode > 0 || this.hud.miniMap.fullOpen
      ? [...this.actors.values()].map((e) => ({
          x: e.actor.x,
          y: e.actor.y,
          name: e.actor.name,
          race: raceOf(e.actor.feature),
          dead: e.actor.death,
          isSelf: e === this.self,
        }))
      : [];
    this.hud.update({
      gold: this.gold, me: hint, mouse: this.mouse, magics: this.magics,
      state: { name: me.actor.name, sex: this.sex(), ability: a, sub: this.sub, me: hint, magics: this.magics },
      self: { x: me.actor.x, y: me.actor.y, name: me.actor.name },
      actors: miniActors,
      groupMembers: new Set(this.hud.group.members),
      now,
    });
    this.saveLayout();
    if (a) {
      this.status.set({
        job: this.job, level: a.level, hp: a.hp, maxHp: a.maxHp, mp: a.mp, maxMp: a.maxMp, exp: a.exp, maxExp: a.maxExp,
        weight: a.weight, maxWeight: a.maxWeight,
      });
    }
  }

  /** The move tick for the actors that `which` picks (all of them unless players have their own speed). */
  private moveTick(now: number, which: (a: Actor) => boolean): void {
    const me = this.self?.actor;
    if (me && which(me) && this.buttons !== 0 && now - this.mouseDownAt > HOLD_REPEAT_MS) this.mouseAction(now, true);
    for (const e of this.actors.values()) {
      if (!which(e.actor)) continue;
      const prevAct = e.actor === me ? e.actor.action : 'stand';
      const prevN = e.actor === me ? e.actor.n : -1;
      e.actor.moveTick(now);
      if (e.actor === me && (prevAct === 'walk' || prevAct === 'run')) {
        if (e.actor.action === prevAct && e.actor.n !== prevN) {
          if (e.actor.n === 1) this.sounds.playFootstep(prevAct === 'run', false);
          else if (e.actor.n === 4) this.sounds.playFootstep(prevAct === 'run', true);
        } else if (e.actor.action === 'stand' && this.buttons !== 0 && now - this.mouseDownAt > HOLD_REPEAT_MS) {
          // Zero-gap step chaining: immediately roll into the next held step on the exact tick the prior step ended.
          this.mouseAction(now, true);
          this.processAction(now);
        }
      }
    }
  }

  /** ClMain.pas:2960-2995 MouseTimerTimer: keep attacking g_TargetCret while it lives and is in view. */
  private mouseTimer(now: number): void {
    const t = this.attackTarget;
    if (!t) return;
    if (t.actor.death || !this.actors.has(t.actor.id)) {
      this.attackTarget = null;
      return;
    }
    if (t.actor instanceof MonsterActor || this.shift) this.doAttackTarget(t, now);
  }

  /** ClMain.pas:1852-2013 ProcessActionMessages: the target is used once and then cleared (line 1990). */
  private processAction(now: number): void {
    const target = this.target;
    this.target = null;
    const me = this.self?.actor;
    if (!target || !me || !this.canAct(now) || now < this.failLockUntil) return;
    const r = planMove(
      { x: me.x, y: me.y, dir: me.dir, targetX: target.x, targetY: target.y, mode: this.mode, canStartRun: false, runReadyCount: this.runReadyCount },
      this.dynamicGrid(),
      (x, y) => this.occupied(x, y),
    );
    this.runReadyCount = r.runReadyCount;
    if (r.move) this.startOwnMove(r.move, now);
  }

  /** CanNextAction (idle, alive) and ServerAcceptNextAction (no ActionLock, or older than 10 s). */
  private canAct(now: number): boolean {
    const me = this.self?.actor;
    return !!me && !me.death && me.isIdle() && (this.actionLockAt < 0 || now - this.actionLockAt >= ACTION_LOCK_TIMEOUT_MS);
  }

  /** ClMain.pas:3986-4003 CanNextHit: g_nHitTime - min(800, min(370, Level * 14) + hitSpeed * ItemSpeed) since the last hit. */
  private canNextHit(now: number): boolean {
    const level = this.ability?.level ?? 1;
    const fast = Math.min(800, Math.min(370, level * 14) + this.hitSpeed * ITEM_SPEED);
    const next = Math.max(0, HIT_TIME_MS - fast) / moveClock.playerSpeed;
    if (now - this.lastHitTick > next) {
      this.lastHitTick = now;
      return true;
    }
    return false;
  }

  /** Prediction: the own actor moves at once; the server answers SM_ACTION_GOOD or SM_ACTION_FAIL. */
  private startOwnMove(mv: PlannedMove, now: number): void {
    this.self!.actor.startOwn(mv, now);
    if (mv.action !== 'turn') this.lastMoveTick = now;
    const ident = mv.action === 'walk' ? CM_WALK : mv.action === 'run' ? CM_RUN : CM_TURN;
    this.app.send(actionMessage(ident, mv.x, mv.y, mv.dir));
    this.actionLockAt = now;
  }

  /** The own swing: ReadyAction plays SM_*HIT and the client sends the CM_*. */
  private startOwnHit(ident: number, dir: number, now: number): void {
    const me = this.self!.actor;
    const action = OWN_HIT_ACTION[ident] ?? 'hit';
    me.startOwn({ action, x: me.x, y: me.y, dir }, now);
    if (me instanceof HumanActor) this.playHumanHitSound(me, action);
    this.app.send(actionMessage(ident, me.x, me.y, dir));
    this.actionLockAt = now;
  }

  /** ClMain.pas:2691-2745, 2879-2890: warrior melee skill selection (Flaming Sword > Slaying > Thrusting > Half Moon > weapon). */
  private chooseHitIdent(tdir: number): number {
    const mp = this.ability?.mp ?? 0;
    if (this.skillFlags.fir && mp >= 7) {
      this.skillFlags.fir = false;
      return CM_FIREHIT;
    }
    if (this.skillFlags.pwr) {
      this.skillFlags.pwr = false;
      return CM_POWERHIT;
    }
    // ClMain.pas:2716-2722: Half Moon comes before Thrusting.
    if (this.skillFlags.wid && mp >= 3) {
      return CM_WIDEHIT;
    }
    if (this.skillFlags.lng && this.targetInSwordLongAttackRange(tdir)) {
      return CM_LONGHIT;
    }
    return this.isHeavyWeapon() ? CM_HEAVYHIT : CM_HIT;
  }

  /** ClMain.pas:2566-2579 TargetInSwordLongAttackRange: a living actor stands 2 cells ahead in `dir`. */
  private targetInSwordLongAttackRange(dir: number): boolean {
    const me = this.self?.actor;
    if (!me) return false;
    const x = me.x + DIR_DX[dir] * 2;
    const y = me.y + DIR_DY[dir] * 2;
    for (const e of this.actors.values()) {
      if (e.actor !== me && !e.actor.death && e.actor.x === x && e.actor.y === y) return true;
    }
    return false;
  }

  private isHeavyWeapon(): boolean {
    const w = this.inv.use[U_WEAPON];
    return !!w && (w.stdMode === 6 || w.shape === 19);
  }

  /** ClMain.pas:2691-2745 AttackTarget: swing when adjacent, else move closer. */
  private doAttackTarget(t: ActorEntry, now: number): void {
    const me = this.self?.actor;
    if (!me) return;
    const tx = t.actor.x;
    const ty = t.actor.y;
    const tdir = getNextDirection(me.x, me.y, tx, ty);
    // ClMain.pas:2691-2745: only an adjacent target is hit (Thrusting adds the cell behind it); else step closer.
    const adjacent = Math.abs(me.x - tx) <= 1 && Math.abs(me.y - ty) <= 1;
    if (adjacent && !t.actor.death) {
      if (this.canAct(now) && this.canNextHit(now)) {
        this.startOwnHit(this.chooseHitIdent(tdir), tdir, now);
      }
      this.lastAttackTick = now;
    } else {
      this.mode = Math.abs(me.x - tx) <= 2 && Math.abs(me.y - ty) <= 2 && !t.actor.death ? 'walk' : 'run';
      this.target = backPos(tx, ty, tdir);
    }
  }

  private canCastNow(def: ClientMagic['def'], now: number): boolean {
    if (def.effectType === 0) {
      if (def.id === SKILL_FIRESWORD) {
        return now - this.lastFireSwordTick >= (this.autoFireSword ? SPELL_TIME_MS : FIRE_SWORD_COOLDOWN_MS);
      }
      if (def.id === SKILL_MOOTEBO) return now - this.lastMotaeboTick >= MOTAEBO_COOLDOWN_MS;
      return now - this.lastSpellTick >= SPELL_TIME_MS;
    }
    return this.canAct(now) && now - this.lastSpellTick >= (SPELL_TIME_MS + this.magicDelayMs) / moveClock.playerSpeed;
  }

  private flushSpellBuffer(now: number): void {
    const me = this.self?.actor;
    if (!me || me.death) {
      this.spellBuffer.clear();
      return;
    }
    const magicId = this.spellBuffer.peek(now);
    if (magicId === null) return;
    const cm = this.magics.find((m) => m.def.id === magicId);
    if (!cm) {
      this.spellBuffer.clear();
      return;
    }
    if (!this.canCastNow(cm.def, now)) return;
    this.spellBuffer.clear();
    this.target = null;
    this.useMagic(cm, now, true);
  }

  private syncAutoShieldUi(): void {
    const hasShield = this.magics.some((m) => m.def.id === SKILL_SHIELD);
    if (this.autoShieldBtn) {
      this.autoShieldBtn.hidden = !hasShield;
      this.autoShieldBtn.textContent = this.autoMagicShield ? '自动魔法盾: 开' : '自动魔法盾: 关';
      this.autoShieldBtn.classList.toggle('on', this.autoMagicShield);
    }
    this.visualPanel?.setAutoShield(this.autoMagicShield, hasShield);
  }

  /** Tells the server the toggle (CM_SHIELD_LOCK): while on, a running shield never ends (no countdown, no hit cost). */
  private sendShieldLock(): void {
    this.app.send(makeMessage(CM_SHIELD_LOCK, { param: this.autoMagicShield ? 1 : 0 }));
  }

  /** Tells the server the 自动喝药 lines (CM_AUTO_POTION). */
  private sendAutoPotion(): void {
    this.app.send(makeMessage(CM_AUTO_POTION, { param: this.autoPotion.hp, tag: this.autoPotion.mp }));
  }

  private setAutoHunt(v: { enabled: boolean; escapeHp: number }): void {
    const changedOn = v.enabled !== this.autoHunt.enabled;
    this.autoHunt = { enabled: v.enabled, escapeHp: v.escapeHp };
    saveAutoHunt(this.storage, { escapeHp: v.escapeHp });
    this.app.send(makeMessage(CM_AUTO_HUNT, { recog: v.enabled ? 1 : 0, param: v.escapeHp }));
    this.syncAutoHuntUi();
    if (changedOn) {
      this.status?.addChatLine(v.enabled ? '开启自动挂机（当前地图全图）' : '关闭自动挂机', 0x00ff00, 0x000000);
    }
  }

  private syncAutoHuntUi(): void {
    if (this.autoHuntBtn) this.autoHuntBtn.hidden = !this.autoHunt.enabled;
    this.botPanel?.syncAutoHunt();
  }

  private toggleAutoMagicShield(): void {
    this.autoMagicShield = !this.autoMagicShield;
    saveAutoShield(this.storage, this.autoMagicShield);
    this.sendShieldLock();
    if (this.autoMagicShield) this.lastAutoShieldAt = Number.NEGATIVE_INFINITY;
    this.syncAutoShieldUi();
    this.status?.addChatLine(this.autoMagicShield ? '开启自动魔法盾' : '关闭自动魔法盾', 0x00ff00, 0x000000);
  }

  private tryAutoMagicShield(now: number): void {
    if (this.autoHunt.enabled) return;
    const me = this.self?.actor;
    if (!me) return;
    const cm = this.magics.find((m) => m.def.id === SKILL_SHIELD);
    if (!cm) return;
    if (
      !shouldAutoCastShield({
        enabled: this.autoMagicShield,
        magic: cm,
        dead: me.death,
        swappingMap: this.swappingMap,
        status: me.status,
        mp: this.ability?.mp ?? 0,
        canCastNow: this.canCastNow(cm.def, now),
        now,
        lastTryAt: this.lastAutoShieldAt,
      })
    ) {
      return;
    }
    this.useMagic(cm, now, true);
  }

  /** ClMain.pas:2362-2454 UseMagic: cast a bound warrior toggle/dash or wizard/taoist spell. */
  private useMagic(cm: ClientMagic, now: number, fromBuffer = false): void {
    const me = this.self?.actor;
    if (!me || me.death) return;
    const def = cm.def;
    if (isPassiveMagic(def.id)) return;
    if (!clientCanCast(def, this.ability?.mp ?? 0)) {
      this.spellBuffer.clear();
      this.status.addChatLine('魔法点数不够，无法使用', 0xffffff, 0xff0000); // ClMain.pas:2448
      return;
    }

    if (!this.canCastNow(def, now)) {
      if (!fromBuffer) this.spellBuffer.push(def.id, now);
      return;
    }
    this.spellBuffer.clear();

    // ClMain.pas:2373-2398: a warrior skill does not wait for CanNextAction / ServerAcceptNextAction (the check is
    // commented out there), so it works while the hero runs or swings; only its own cooldowns apply.
    if (def.effectType === 0) {
      if (def.id === SKILL_FIRESWORD) this.lastFireSwordTick = now;
      else if (def.id === SKILL_MOOTEBO) this.lastMotaeboTick = now;
      else this.lastSpellTick = now;
      this.app.send(makeMessage(CM_SPELL, { recog: makeLong(me.dir, 0), tag: def.id }));
      this.actionLockAt = now;
      return;
    }

    let tx = me.x;
    let ty = me.y;
    let targetId = 0;

    if (def.id !== SKILL_SHIELD) {
      this.updateFocus(now);
      const cell = mouseToCell(me.view(now), this.mouse.x, this.mouse.y);
      tx = cell.x;
      ty = cell.y;

      if (FRIENDLY_SPELLS.has(def.id)) {
        if (this.focus && !this.focus.actor.death && (this.focus.actor.status & CS_HIDE) === 0) {
          tx = this.focus.actor.x;
          ty = this.focus.actor.y;
          targetId = this.focus.actor.id;
        } else if (this.isMouseOverSelf(cell)) {
          tx = me.x;
          ty = me.y;
          targetId = me.id;
        }
      } else {
        const hovered = this.focus && !this.focus.actor.death && (this.focus.actor.status & CS_HIDE) === 0 ? this.focus : null;
        const locked =
          this.magicLockTarget &&
          !this.magicLockTarget.actor.death &&
          (this.magicLockTarget.actor.status & CS_HIDE) === 0 &&
          this.actors.has(this.magicLockTarget.actor.id) &&
          Math.abs(this.magicLockTarget.actor.x - me.x) <= MAGIC_ATTACK_RANGE &&
          Math.abs(this.magicLockTarget.actor.y - me.y) <= MAGIC_ATTACK_RANGE
            ? this.magicLockTarget
            : null;
        const chosen = hovered ?? locked;
        if (chosen) {
          tx = chosen.actor.x;
          ty = chosen.actor.y;
          targetId = chosen.actor.id;
        }
      }
    }

    const dir = tx === me.x && ty === me.y ? me.dir : getNextDirection(me.x, me.y, tx, ty);
    me.startOwn(
      {
        action: 'spell',
        x: tx,
        y: ty,
        dir,
        effect: def.effect,
        magicId: def.id,
        targetX: tx,
        targetY: ty,
        targetId,
      },
      now,
    );
    this.sounds.playMagicCast(def.id);
    this.app.send(
      makeMessage(CM_SPELL, {
        recog: makeLong(tx, ty),
        param: loWord(targetId),
        tag: def.id,
        series: hiWord(targetId),
      }),
    );
    this.actionLockAt = now;
    this.lastSpellTick = now;
    if (def.id === SKILL_SHIELD) this.lastAutoShieldAt = now;
    this.magicDelayMs = 200 + def.delay;
  }

  /**
   * The mouse is on the UI, not on the map: a window or the bottom bar (g_DWinMan; the bar only on its visible pixels,
   * DBottomInRealArea, so a held button keeps walking or running through its see-through top), or below the map view.
   */
  private overUi(x: number, y: number): boolean {
    return y >= MAP_VIEW_HEIGHT || this.hud.covers(x, y);
  }

  private isMouseOverSelf(cell: { x: number; y: number }): boolean {
    const self = this.self;
    if (!self || self.actor.death || this.overUi(this.mouse.x, this.mouse.y)) return false;
    if (cell.x === self.actor.x && cell.y === self.actor.y) return true;
    const p = this.renderer.world.position;
    const picked = pickActor(
      [{
        id: self.actor.id, y: self.actor.y, dead: self.actor.death, rect: self.sprite.bodyRect(),
        select: (dx, dy) => self.sprite.bodySelect(dx, dy),
      }],
      this.mouse.x - p.x,
      this.mouse.y - p.y,
      cell.y,
      true,
    );
    return picked === self.actor.id;
  }

  /** ClMain.pas:4005-4011 ActionFailed + Actor.pas:2788-2796 MoveFail (snap back). */
  private actionFailed(now: number): void {
    this.target = null;
    this.failLockUntil = now + FAIL_LOCK_MS;
    this.actionLockAt = -1;
    this.self?.actor.moveFail(now);
  }

  private dynamicGrid(): WalkGrid {
    const g = this.grid;
    return {
      width: g.width,
      height: g.height,
      isWalkable: (x: number, y: number) => this.canWalkCell(x, y),
      isValidCell: (x: number, y: number) => g.isValidCell?.(x, y) ?? g.isWalkable(x, y),
    };
  }

  private canWalkCell(x: number, y: number): boolean {
    if (!this.grid.isWalkable(x, y)) return false;
    for (const e of this.actors.values()) {
      if (!(e.actor instanceof MonsterActor)) continue;
      if (e.actor.raceImg === 99) {
        const state = e.actor.death ? 'broken' : e.actor.dir === 7 ? 'open' : 'closed';
        const dx = x - e.actor.x;
        const dy = y - e.actor.y;
        for (const [ox, oy] of castleDoorBlockedOffsets(state)) {
          if (dx === ox && dy === oy) return false;
        }
      } else if (e.actor.raceImg === 98 && !e.actor.death) {
        if (x === e.actor.x && y === e.actor.y) return false;
      }
    }
    return true;
  }

  /** PlayScn.pas:2066-2080 CrashMan: another living actor stands on the cell (open SabukDoor does not block center cell). */
  private occupied(x: number, y: number): boolean {
    for (const e of this.actors.values()) {
      if (e === this.self || e.actor.death) continue;
      if (e.actor instanceof MonsterActor && e.actor.raceImg === 99 && e.actor.dir === 7) continue;
      if (e.actor.x === x && e.actor.y === y) return true;
    }
    return false;
  }

  /**
   * ClMain.pas:2762-2775: Ctrl + right-click on a living player (more than 1 s after the last move) asks the server for
   * its equipment (CM_QUERYUSERSTATE); the answer opens DUserState1. False = not on a player; the click moves as usual.
   */
  private queryUserState(now: number): boolean {
    if (now - this.lastMoveTick <= 1000) return false;
    const t = this.pick(this.mouse.x, this.mouse.y, true, now);
    if (!t || !(t.actor instanceof HumanActor) || t.actor.death) return false;
    this.app.send(makeMessage(CM_QUERYUSERSTATE, { recog: t.actor.id, param: t.actor.x, tag: t.actor.y }));
    return true;
  }

  /** GetAttackFocusCharacter at the mouse position (game pixels); hidden non-self actors cannot be focused. */
  private pick(mx: number, my: number, liveOnly: boolean, now: number): ActorEntry | null {
    const me = this.self?.actor;
    if (!me) return null;
    const cell = mouseToCell(me.view(now), mx, my);
    const p = this.renderer.world.position;
    const list = [...this.actors.values()].filter((e) => e !== this.self && (e.actor.status & CS_HIDE) === 0);
    const id = pickActor(
      list.map((e) => ({
        id: e.actor.id, y: e.actor.y, dead: e.actor.death, rect: e.sprite.bodyRect(), select: (dx: number, dy: number) => e.sprite.bodySelect(dx, dy),
      })),
      mx - p.x, my - p.y, cell.y, liveOnly,
    );
    return id === null ? null : (this.actors.get(id) ?? null);
  }

  /** g_FocusCret (monster names / magic lock) and g_FocusItem (item names) on mouse-over. */
  private updateFocus(now: number): void {
    const me = this.self?.actor;
    if (!me || this.overUi(this.mouse.x, this.mouse.y)) {
      this.focus = null;
      return;
    }
    this.focus = this.pick(this.mouse.x, this.mouse.y, false, now);
    if (this.focus && !this.focus.actor.death && (this.focus.actor.status & CS_HIDE) === 0) {
      this.magicLockTarget = this.focus;
    }
    if (
      this.magicLockTarget &&
      (this.magicLockTarget.actor.death ||
        (this.magicLockTarget.actor.status & CS_HIDE) !== 0 ||
        !this.actors.has(this.magicLockTarget.actor.id))
    ) {
      this.magicLockTarget = null;
    }
    const cell = mouseToCell(me.view(now), this.mouse.x, this.mouse.y);
    this.items.hover(cell.x, cell.y);
  }

  /** ClMain.pas:3613-3619 SendPickup: Param x, Tag y (the own cell). */
  private pickup(now: number): void {
    const me = this.self?.actor;
    if (!me || !this.canAct(now)) return;
    this.app.send(makeMessage(CM_PICKUP, { param: me.x, tag: me.y }));
  }

  /** ClMain.pas:2760-2915 _DXDrawMouseDown. */
  private mouseAction(now: number, isHoldRepeat = false): void {
    const me = this.self?.actor;
    if (!me || this.overUi(this.mouse.x, this.mouse.y)) return;
    const cell = mouseToCell(me.view(now), this.mouse.x, this.mouse.y);
    if ((this.buttons & 2) !== 0) {
      // Right button: turn toward a target within 2 cells, else run (ClMain.pas:2786-2793).
      if (Math.abs(me.x - cell.x) <= 2 && Math.abs(me.y - cell.y) <= 2) {
        if (this.canAct(now)) this.startOwnMove({ action: 'turn', x: me.x, y: me.y, dir: getNextDirection(me.x, me.y, cell.x, cell.y) }, now);
      } else {
        this.mode = 'run';
        this.target = cell;
      }
      return;
    }
    if ((this.buttons & 1) === 0) return;
    // Left button (ClMain.pas:2801-2913).
    const t = this.pick(this.mouse.x, this.mouse.y, true, now);
    this.attackTarget = null;
    if (t || this.shift) {
      this.target = null;
      if (t) {
        if (raceOf(t.actor.feature) === RCC_MERCHANT && !this.shift) {
          if (!isHoldRepeat || now - this.lastMoveTick > 1500) {
            this.app.send(makeMessage(CM_CLICKNPC, { recog: t.actor.id }));
          }
          return;
        }
        if (!t.actor.death && (t.actor instanceof MonsterActor || this.shift)) {
          this.attackTarget = t;
          this.doAttackTarget(t, now);
        }
      } else {
        // Shift + click on nothing: swing in place toward the cell with warrior hit selection (ClMain.pas:2879-2890).
        const tdir = getNextDirection(me.x, me.y, cell.x, cell.y);
        if (this.canAct(now) && this.canNextHit(now)) {
          this.startOwnHit(this.chooseHitIdent(tdir), tdir, now);
        }
        this.lastAttackTick = now;
      }
      return;
    }
    if (cell.x === me.x && cell.y === me.y) {
      this.pickup(now);
      return;
    }
    if (
      this.isHeavyWeapon() &&
      Math.max(Math.abs(cell.x - me.x), Math.abs(cell.y - me.y)) === 1 &&
      !this.grid.isWalkable(cell.x, cell.y)
    ) {
      const tdir = getNextDirection(me.x, me.y, cell.x, cell.y);
      if (this.canAct(now) && this.canNextHit(now)) {
        this.startOwnHit(CM_HEAVYHIT, tdir, now);
      }
      this.lastAttackTick = now;
      return;
    }
    if (now - this.lastAttackTick > WALK_AFTER_ATTACK_MS / moveClock.playerSpeed) {
      // Walk; Ctrl + left: run (ClMain.pas:2905-2913).
      this.mode = this.ctrl ? 'run' : 'walk';
      this.target = cell;
    }
  }

  private bindInput(): void {
    const canvas = this.app.pixi.canvas;
    const toGame = (e: PointerEvent): { x: number; y: number } => {
      const r = canvas.getBoundingClientRect();
      return { x: ((e.clientX - r.left) * 800) / r.width, y: ((e.clientY - r.top) * 600) / r.height };
    };
    const down = (e: PointerEvent): void => {
      e.preventDefault();
      void this.sounds.unlock();
      this.mouse = toGame(e);
      this.buttons = e.buttons;
      this.ctrl = e.ctrlKey;
      this.shift = e.shiftKey;
      // ClMain.pas:2756-2760: a right click cancels the item on the cursor; the windows get the click first.
      if (e.button === 2 && this.inv.moving) {
        this.inv.cancelMoving();
        return;
      }
      if (this.hud.ui.mouseDown(this.mouse.x, this.mouse.y, e.button, e.ctrlKey, e.shiftKey)) return;
      if (this.inv.moving) {
        if (e.button === 0) void this.dropOnWorld();
        return;
      }
      if (this.overUi(this.mouse.x, this.mouse.y)) return;
      const now = this.clockNow();
      if (e.button === 2 && e.ctrlKey && this.queryUserState(now)) return;
      this.mouseDownAt = now;
      this.runReadyCount = 0; // ClMain.pas:2689 DXDrawMouseDown: run-up starts again
      this.mouseAction(now);
    };
    const move = (e: PointerEvent): void => {
      this.mouse = toGame(e);
      this.buttons = e.buttons;
      this.ctrl = e.ctrlKey;
      this.shift = e.shiftKey;
      this.hud.ui.mouseMove(this.mouse.x, this.mouse.y, e.buttons, e.ctrlKey, e.shiftKey);
    };
    const up = (e: PointerEvent): void => {
      this.buttons = e.buttons;
      const p = toGame(e);
      this.hud.ui.mouseUp(p.x, p.y, e.button, e.ctrlKey, e.shiftKey);
    };
    const dbl = (e: MouseEvent): void => {
      const r = canvas.getBoundingClientRect();
      this.hud.ui.dblClick(((e.clientX - r.left) * 800) / r.width, ((e.clientY - r.top) * 600) / r.height, e.ctrlKey, e.shiftKey);
    };
    const menu = (e: Event): void => e.preventDefault();
    // ClMain.pas:2038-2060, 2122-2235, 2295-2297: F1-F8 cast bound skill, F9 bag, F10 equipment, F11 skills, Z pickup,
    // 1-6 belt, Enter / ! @ chat box, S group, G guild, M minimap, W/T trade, Ctrl+H AttackMode, Ctrl+A pets rest/attack, Arrow/Page scroll chat.
    const key = (e: KeyboardEvent): void => {
      void this.sounds.unlock();
      this.shift = e.shiftKey;
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (this.app.overlay.hasDialog()) return;
      if (e.metaKey) return; // Cmd shortcuts belong to the browser (Mac)
      if (!e.ctrlKey && !e.altKey && this.hud.keySel.pressKey(e.key, e.code)) {
        e.preventDefault();
        return;
      }
      if ((e.key === 'h' || e.key === 'H') && e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.toggleAttackMode();
        return;
      }
      // ClMain.pas:1522-1526: Ctrl+A says @Rest (the pets rest / attack). preventDefault keeps the browser's select-all off.
      if ((e.key === 'a' || e.key === 'A') && e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.app.send(makeMessage(CM_SAY, {}, encodeString('@Rest')));
        return;
      }
      if (e.key === 'Enter' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.chatInput.open('');
        return;
      }
      if (e.key === '/' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.chatInput.open(this.chatInput.whisperPrefill());
        return;
      }
      if (e.key === '!' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.chatInput.open('!');
        return;
      }
      if (e.key === '@' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.chatInput.open('@');
        return;
      }
      if ((e.key === 's' || e.key === 'S') && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.hud.group.toggle();
        if (this.hud.group.control.visible) this.hud.ui.toFront(this.hud.group.control);
        return;
      }
      if ((e.key === 'g' || e.key === 'G') && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.toggleGuild();
        return;
      }
      if ((e.key === 'm' || e.key === 'M') && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.hud.miniMap.cycleMode();
        return;
      }
      // Not Delphi: Tab opens or closes the full region map; Escape closes it.
      if (e.key === 'Tab' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.hud.miniMap.toggleFull();
        return;
      }
      if (e.key === 'F12' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.visualPanel?.toggle();
        return;
      }
      if (e.key === 'Escape' && this.visualPanel?.isOpen) {
        e.preventDefault();
        this.visualPanel.close();
        return;
      }
      if (e.key === 'Escape' && this.hud.miniMap.fullOpen) {
        e.preventDefault();
        this.hud.miniMap.toggleFull();
        return;
      }
      if ((e.key === 'w' || e.key === 'W' || e.key === 't' || e.key === 'T') && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.requestDeal();
        return;
      }
      if (e.key === 'ArrowUp' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.status.scrollBy(-1);
        return;
      }
      if (e.key === 'ArrowDown' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.status.scrollBy(1);
        return;
      }
      if (e.key === 'PageUp' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.status.scrollBy(-8);
        return;
      }
      if (e.key === 'PageDown' && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        this.status.scrollBy(8);
        return;
      }
      // F1..F8, or a free letter bound in the key dialog (spellKeys.ts; not Delphi).
      const spellKey = e.ctrlKey || e.altKey ? null : spellKeyOf(e.key, e.code);
      if (spellKey !== null) {
        const cm = this.magics.find((m) => m.key === spellKey);
        if (cm || /^F/.test(e.key)) e.preventDefault();
        if (cm) {
          this.useMagic(cm, this.clockNow());
          return;
        }
        if (/^F/.test(e.key)) return;
      }
      if ((e.key === 'z' || e.key === 'Z') && !e.ctrlKey) this.pickup(this.clockNow());
      if (e.key === 'F9') {
        e.preventDefault();
        this.hud.bag.toggle();
        if (this.hud.bag.control.visible) this.hud.ui.toFront(this.hud.bag.control);
      } else if (e.key === 'F10') {
        e.preventDefault();
        this.hud.state.toggle(0);
        if (this.hud.state.control.visible) this.hud.ui.toFront(this.hud.state.control);
      } else if (e.key === 'F11') {
        e.preventDefault();
        this.hud.state.toggle(3);
        if (this.hud.state.control.visible) this.hud.ui.toFront(this.hud.state.control);
      } else if (e.key >= '1' && e.key <= '6' && !e.ctrlKey && !e.altKey) {
        this.eatBelt(Number(e.key) - 1);
      }
    };
    const keyUp = (e: KeyboardEvent): void => {
      this.shift = e.shiftKey;
    };
    canvas.addEventListener('pointerdown', down);
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('keydown', key);
    window.addEventListener('keyup', keyUp);
    canvas.addEventListener('contextmenu', menu);
    canvas.addEventListener('dblclick', dbl);
    this.cleanups.push(() => {
      canvas.removeEventListener('dblclick', dbl);
      canvas.removeEventListener('pointerdown', down);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('keydown', key);
      window.removeEventListener('keyup', keyUp);
      canvas.removeEventListener('contextmenu', menu);
    });
  }

  /** NewActor (PlayScn.pas:2145-2262): race 0 = human, race 50 = NPC (npc.wil), otherwise a monster by RaceImg. */
  private addActor(id: number, x: number, y: number, dir: number, feature: number, now: number, isSelf = false): ActorEntry {
    let e: ActorEntry;
    const race = raceOf(feature);
    if (race === 0) {
      const sprite = new ActorSprite(
        {
          body: { frame: (i) => this.app.loader.frameNow(BODY_LIB, i) },
          hair: { frame: (i) => this.app.loader.frameNow(HAIR_LIB, i) },
          weapon: { frame: (i) => this.app.loader.frameNow(WEAPON_LIB, i) },
          magic: this.magicLib,
          magic2: this.magic2Lib,
          other: (lib, i) => this.app.loader.frameNow(lib, i),
        },
        { overlayParent: this.actorOverlays },
      );
      e = { actor: new HumanActor(id, x, y, dir, feature, now, isSelf), sprite };
    } else {
      if (race === RCC_MERCHANT) {
        void this.app.loader.manifest(NPC_LIB).catch(() => {});
      } else {
        this.ensureMonsterLib(apprOf(feature));
      }
      const sprite = new MonsterSprite(this.app.loader, { overlayParent: this.actorOverlays });
      e = { actor: new MonsterActor(id, x, y, dir, feature, now, isSelf), sprite };
    }
    this.renderer.objects.addChild(e.sprite.root);
    this.names.addChild(e.sprite.label);
    this.actors.set(id, e);
    return e;
  }

  private removeActor(id: number, includeSelf = false): void {
    const e = this.actors.get(id);
    if (!e || (e === this.self && !includeSelf)) return;
    if (this.attackTarget === e) this.attackTarget = null;
    if (this.magicLockTarget === e) this.magicLockTarget = null;
    if (this.focus === e) this.focus = null;
    e.sprite.destroy();
    this.actors.delete(id);
  }
}
