// One client connection: Login -> Select -> Game (spec section 5). Messages that do not belong to the
// current stage are ignored. A malformed batch or body closes the connection and is logged (spec section 6).
// Messages are handled one after another (a promise chain), because login awaits scrypt.
import { CREATE_HAIR_STYLES } from '@mir2/shared/game/feature';
import { isValidAccountName, isValidCharName, isValidPassword, MAX_CHARACTERS_PER_ACCOUNT } from '@mir2/shared/game/rules';
import { decodeBatch, encodeBatch, makeMessage, ProtocolError, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_MARKET_BUY, CM_MARKET_LIST, CM_MARKET_SELL, CM_MARKET_TAKEBACK, CM_SHIELD_LOCK, CM_AUTO_POTION, CM_AUTO_HUNT, CM_ADDGROUPMEMBER, CM_ADDNEWUSER, CM_CLICKNPC, CM_CREATEGROUP, CM_DEALADDITEM, CM_DEALCANCEL, CM_DEALCHGGOLD,
  CM_DEALDELITEM, CM_DEALEND, CM_DEALTRY, CM_DELCHR, CM_DELGROUPMEMBER, CM_DROPGOLD, CM_DROPITEM, CM_EAT,
  CM_GROUPMODE, CM_GUILDADDMEMBER, CM_GUILDALLY, CM_GUILDBREAKALLY, CM_GUILDDELMEMBER, CM_GUILDHOME,
  CM_GUILDMEMBERLIST, CM_GUILDUPDATENOTICE, CM_GUILDUPDATERANKINFO, CM_IDPASSWORD, CM_MAGICKEYCHANGE,
  CM_MERCHANTDLGSELECT, CM_MERCHANTQUERYREPAIRCOST, CM_MERCHANTQUERYSELLPRICE, CM_NEWCHR, CM_OPENGUILDDLG, CM_PICKUP,
  CM_QUERYCHR, CM_RUN, CM_SAY, CM_SELCHR, CM_SOFTCLOSE, CM_SPELL, CM_TAKEOFFITEM, CM_TAKEONITEM, CM_TURN,
  CM_USERBUYITEM, CM_USERGETDETAILITEM, CM_USERMAKEDRUGITEM, CM_USERREPAIRITEM, CM_USERSELLITEM, CM_USERSTORAGEITEM,
  CM_USERTAKEBACKSTORAGEITEM, CM_WALK, CM_QUERYUSERSTATE, CM_WANTMINIMAP, SM_DELCHR_FAIL, SM_DELCHR_SUCCESS, SM_NEWCHR_FAIL, SM_NEWCHR_SUCCESS,
  SM_NEWID_FAIL, SM_NEWID_SUCCESS, SM_PASSOK_SELECTSERVER, SM_PASSWD_FAIL, SM_QUERYCHR, SM_STARTFAIL, SM_STARTPLAY,
} from '@mir2/shared/protocol/idents';
import {
  decodeCredentials, decodeEmpty, decodeNewChar, decodeString, encodeCharList, encodeString, readAction,
} from '@mir2/shared/protocol/messages';
import { makeLong } from '@mir2/shared/util/delphi';
import { hashPassword, verifyPassword } from '../auth/password';
import { LOGIN_LOCK_ERRORS, LOGIN_LOCK_MS } from '../config';
import { loadCharacterState } from '../db/characterState';
import type { Database } from '../db/database';
import { HIT_IDENTS } from '../game/actions';
import { clientUseItems } from '../game/consume';
import { clientDropGold, clientDropItem } from '../game/drops';
import { clientTakeOffItems, clientTakeOnItems } from '../game/equipment';
import type { Player } from '../game/player';
import { clientChangeMagicKey } from '../game/skills';
import type { World } from '../game/world';
import { sendAutoHuntState, stopAutoHunt } from '../game/autoHunt';

export interface Transport {
  send(bytes: Uint8Array): void;
  close(): void;
}

export type Stage = 'login' | 'select' | 'game' | 'closed';

/** Game-stage idents that carry MakeLong(x, y) in Recog and the direction in Tag (ClMain.pas:3575-3583). */
const ACTION_IDENTS: readonly number[] = [CM_TURN, CM_WALK, CM_RUN, ...HIT_IDENTS];

export interface SessionDeps {
  db: Database;
  world: World;
  transport: Transport;
  /** Logged-in account -> its session (one session per account). */
  registry: Map<string, Session>;
  /** Game clock in ms (the clock of World.tick). */
  now(): number;
  /** Wall clock in ms (stored login error ticks). */
  wallClock(): number;
  log(line: string): void;
  serverName: string;
}

export class Session {
  stage: Stage = 'login';
  account = '';
  player: Player | null = null;
  private outbox: GameMessage[] = [];
  private chain: Promise<void> = Promise.resolve();

  constructor(private readonly d: SessionDeps) {}

  receive(bytes: Uint8Array): void {
    if (this.stage === 'closed') return;
    let msgs: GameMessage[];
    try {
      msgs = decodeBatch(bytes);
    } catch (e) {
      this.fail(e);
      return;
    }
    for (const m of msgs) {
      this.chain = this.chain.then(() => this.handle(m)).catch((e: unknown) => {
        try {
          this.fail(e);
        } catch (e2) {
          this.d.log(`session fail handler error: ${e2 instanceof Error ? (e2.stack ?? e2.message) : String(e2)}`);
        }
      });
    }
  }

  /** Resolves when all received messages are handled. */
  idle(): Promise<void> {
    return this.chain;
  }

  queue(m: GameMessage): void {
    if (this.stage !== 'closed') this.outbox.push(m);
  }

  /** Sends the queued messages as one batch. The server loop calls this after every tick. */
  flush(): void {
    if (this.outbox.length === 0) return;
    const batch = encodeBatch(this.outbox);
    this.outbox = [];
    this.d.transport.send(batch);
  }

  close(reason: string): void {
    if (this.stage === 'closed') return;
    this.stage = 'closed';
    this.leaveGame();
    if (this.account && this.d.registry.get(this.account) === this) this.d.registry.delete(this.account);
    this.outbox = [];
    this.d.log(`session ${this.account || '-'} closed: ${reason}`);
    this.d.transport.close();
  }

  /** The player leaves the world and is saved (UsrEngn.pas:978-991). */
  private leaveGame(): void {
    if (!this.player) return;
    const player = this.player;
    this.player = null;
    try {
      this.d.db.saveCharacter(player.name, this.d.world.leave(player));
    } catch (e) {
      this.d.log(`save of ${player.name}: ${e instanceof Error ? (e.stack ?? e.message) : String(e)}`);
    }
  }

  private fail(e: unknown): void {
    const malformed = e instanceof ProtocolError;
    const text = e instanceof Error ? (malformed ? e.message : (e.stack ?? e.message)) : String(e);
    this.d.log(`${malformed ? 'malformed message' : 'error'} from ${this.account || '-'}: ${text}`);
    this.close(malformed ? 'malformed message' : 'internal error');
  }

  private async handle(m: GameMessage): Promise<void> {
    switch (this.stage) {
      case 'login':
        if (m.ident === CM_IDPASSWORD) return this.login(m);
        if (m.ident === CM_ADDNEWUSER) return this.addNewUser(m);
        return;
      case 'select':
        if (m.ident === CM_QUERYCHR) {
          decodeEmpty(m.body);
          return this.queryChr();
        }
        if (m.ident === CM_NEWCHR) return this.newChr(m);
        if (m.ident === CM_DELCHR) return this.delChr(m);
        if (m.ident === CM_SELCHR) return this.selChr(m);
        return;
      case 'game': {
        const p = this.player;
        const now = this.d.now();
        switch (m.ident) {
          // ClMain.pas:3605-3643: Recog = MakeIndex, Param = slot, body = the item name.
          case CM_TAKEONITEM: {
            const name = decodeString(m.body);
            if (p) clientTakeOnItems(this.d.world, p, m.param, m.recog, name);
            return;
          }
          case CM_TAKEOFFITEM: {
            const name = decodeString(m.body);
            if (p) clientTakeOffItems(this.d.world, p, m.param, m.recog, name);
            return;
          }
          case CM_EAT:
            decodeString(m.body);
            if (p) clientUseItems(this.d.world, p, m.recog, now);
            return;
          case CM_DROPITEM: {
            const name = decodeString(m.body);
            if (p) clientDropItem(this.d.world, p, m.recog, name, now);
            return;
          }
          case CM_DROPGOLD:
            // ClMain.pas SendDropGold: Recog = amount.
            decodeEmpty(m.body);
            if (p) clientDropGold(this.d.world, p, m.recog, now);
            return;
          case CM_MAGICKEYCHANGE:
            // ClMain.pas:3657 SendMagicKeyChange: Recog = magic id, Param = key char code (0 clears); ObjBase.pas:4747.
            decodeEmpty(m.body);
            if (p) clientChangeMagicKey(p, m.recog, m.param);
            return;
          // M5 NPC & Merchant RPCs (ObjBase.pas:4756-4845, 9833, 16058-16170, 24618-24842).
          case CM_CLICKNPC:
            decodeEmpty(m.body);
            if (p) this.d.world.clickNpc(p, m.recog, now);
            return;
          case CM_MERCHANTDLGSELECT: {
            const raw = decodeString(m.body);
            if (p) this.d.world.merchantDlgSelect(p, m.recog, raw, now);
            return;
          }
          case CM_MERCHANTQUERYSELLPRICE: {
            const name = decodeString(m.body);
            if (p) this.d.world.querySellPrice(p, m.recog, makeLong(m.param, m.tag) >>> 0, name);
            return;
          }
          case CM_USERSELLITEM: {
            const name = decodeString(m.body);
            if (p) this.d.world.sellItem(p, m.recog, makeLong(m.param, m.tag) >>> 0, name);
            return;
          }
          case CM_USERBUYITEM: {
            const name = decodeString(m.body);
            if (p) this.d.world.buyItem(p, m.recog, makeLong(m.param, m.tag) >>> 0, name);
            return;
          }
          case CM_USERMAKEDRUGITEM: {
            const name = decodeString(m.body);
            if (p) this.d.world.makeDrugItem(p, m.recog, name);
            return;
          }
          case CM_USERGETDETAILITEM: {
            const name = decodeString(m.body);
            if (p) this.d.world.getDetailItem(p, m.recog, m.param, name);
            return;
          }
          case CM_MERCHANTQUERYREPAIRCOST: {
            const name = decodeString(m.body);
            if (p) this.d.world.queryRepairCost(p, m.recog, makeLong(m.param, m.tag) >>> 0, name);
            return;
          }
          case CM_USERREPAIRITEM: {
            const name = decodeString(m.body);
            if (p) this.d.world.repairItem(p, m.recog, makeLong(m.param, m.tag) >>> 0, name, now);
            return;
          }
          case CM_USERSTORAGEITEM: {
            const name = decodeString(m.body);
            if (p) this.d.world.storageItem(p, m.recog, makeLong(m.param, m.tag) >>> 0, name);
            return;
          }
          case CM_USERTAKEBACKSTORAGEITEM: {
            const name = decodeString(m.body);
            if (p) this.d.world.takeBackStorageItem(p, m.recog, makeLong(m.param, m.tag) >>> 0, name);
            return;
          }
          // Not Delphi: the market 寄售 (game/market.ts).
          case CM_MARKET_LIST:
            decodeEmpty(m.body);
            if (p) this.d.world.marketList(p, m.recog, m.param, m.tag);
            return;
          case CM_MARKET_BUY: {
            // body "seenPrice/kind/page": the price the buyer saw, and the list to send back.
            const [seen, kind, page] = decodeString(m.body).split('/').map((v) => Number(v));
            if (p) this.d.world.marketBuy(p, m.recog, makeLong(m.param, m.tag) >>> 0, seen, kind ?? 0, page ?? 0);
            return;
          }
          case CM_MARKET_SELL: {
            const price = Number(decodeString(m.body));
            if (p) this.d.world.marketSell(p, m.recog, makeLong(m.param, m.tag) >>> 0, price);
            return;
          }
          // Not Delphi: the client's 自动魔法盾 toggle; while on, a running Magic Shield does not end (status.ts).
          case CM_SHIELD_LOCK:
            decodeEmpty(m.body);
            if (p) p.bubbleLock = m.param === 1;
            return;
          // Not Delphi: the two auto potion lines of the 刷怪 tab (autoPotion.ts).
          case CM_AUTO_POTION:
            decodeEmpty(m.body);
            if (p) p.autoPotion = { hp: Math.min(99, m.param), mp: Math.min(99, m.tag) };
            return;
          // Not Delphi: auto-hunt (自动挂机) of the 刷怪 tab (autoHunt.ts).
          case CM_AUTO_HUNT:
            decodeEmpty(m.body);
            if (p) {
              const on = (m.recog & 1) !== 0;
              const escapeHp = Math.min(99, m.param);
              p.autoHunt.escapeHp = escapeHp;
              if (on) {
                if (!p.autoHunt.enabled) p.autoHuntPauseUntil = Number.NEGATIVE_INFINITY;
                p.autoHunt.enabled = true;
                sendAutoHuntState(p);
              } else {
                const wasOn = p.autoHunt.enabled;
                stopAutoHunt(p);
                if (!wasOn) sendAutoHuntState(p);
              }
            }
            return;
          case CM_MARKET_TAKEBACK:
            decodeEmpty(m.body);
            if (p) this.d.world.marketTakeBack(p, m.recog, makeLong(m.param, m.tag) >>> 0);
            return;
          // M5 Chat & Group (ObjBase.pas:4777-4784, 5280-5287, 17542-17645).
          case CM_SAY: {
            const text = decodeString(m.body);
            if (p) this.d.world.say(p, text, now);
            return;
          }
          case CM_GROUPMODE:
            decodeEmpty(m.body);
            if (p) this.d.world.groupMode(p, m.param !== 0);
            return;
          case CM_CREATEGROUP: {
            const target = decodeString(m.body);
            if (p) this.d.world.createGroup(p, target);
            return;
          }
          case CM_ADDGROUPMEMBER: {
            const target = decodeString(m.body);
            if (p) this.d.world.addGroupMember(p, target);
            return;
          }
          case CM_DELGROUPMEMBER: {
            const target = decodeString(m.body);
            if (p) this.d.world.delGroupMember(p, target);
            return;
          }
          // M6 Trade & Guilds (ObjBase.pas:4800-4860).
          case CM_DEALTRY: {
            const target = decodeString(m.body);
            if (p) this.d.world.dealTry(p, target, now);
            return;
          }
          case CM_DEALADDITEM: {
            const itemName = decodeString(m.body);
            if (p) this.d.world.dealAddItem(p, m.recog, itemName, now);
            return;
          }
          case CM_DEALDELITEM:
            decodeString(m.body);
            if (p) this.d.world.dealDelItem(p);
            return;
          case CM_DEALCANCEL:
            decodeEmpty(m.body);
            if (p) this.d.world.dealCancel(p);
            return;
          case CM_DEALCHGGOLD:
            decodeEmpty(m.body);
            if (p) this.d.world.dealChangeGold(p, m.recog, now);
            return;
          case CM_DEALEND:
            decodeEmpty(m.body);
            if (p) this.d.world.dealEnd(p, now);
            return;
          case CM_OPENGUILDDLG:
          case CM_GUILDHOME:
            decodeEmpty(m.body);
            if (p) this.d.world.openGuildDlg(p);
            return;
          case CM_GUILDMEMBERLIST:
            decodeEmpty(m.body);
            if (p) this.d.world.guildMemberList(p);
            return;
          case CM_GUILDADDMEMBER: {
            const who = decodeString(m.body);
            if (p) this.d.world.guildAddMember(p, who);
            return;
          }
          case CM_GUILDDELMEMBER: {
            const who = decodeString(m.body);
            if (p) this.d.world.guildDelMember(p, who);
            return;
          }
          case CM_GUILDUPDATENOTICE: {
            const notices = decodeString(m.body);
            if (p) this.d.world.guildUpdateNotice(p, notices);
            return;
          }
          case CM_GUILDUPDATERANKINFO: {
            const rankText = decodeString(m.body);
            if (p) this.d.world.guildUpdateRankInfo(p, rankText);
            return;
          }
          case CM_GUILDALLY:
            decodeEmpty(m.body);
            if (p) this.d.world.guildMakeAlly(p);
            return;
          case CM_GUILDBREAKALLY: {
            const target = decodeString(m.body);
            if (p) this.d.world.guildBreakAlly(p, target);
            return;
          }
          // ClMain.pas:2762-2775: Ctrl + right-click on a living player; Recog = its id, Param/Tag = its cell.
          case CM_QUERYUSERSTATE:
            decodeEmpty(m.body);
            if (p) this.d.world.queryUserState(p, m.recog, m.param, m.tag);
            return;
          case CM_WANTMINIMAP:
            decodeEmpty(m.body);
            if (p) this.d.world.wantMiniMap(p);
            return;
          case CM_SOFTCLOSE:
            // ObjBase.pas:4751-4755 + UsrEngn.pas:978-991: save, leave the world; the client goes back to character select.
            decodeEmpty(m.body);
            this.leaveGame();
            this.stage = 'select';
            return;
          default:
            break;
        }
        if (m.ident === CM_SPELL) {
          // ClMain.pas:3586-3595 SendSpellMsg: Recog = MakeLong(x, y) (warrior skills: x = direction), Param = LoWord(target),
          // Tag = magic id, Series = HiWord(target); UsrEngn.pas:1647-1665.
          decodeEmpty(m.body);
          const a = readAction(m);
          this.player?.enqueue(CM_SPELL, a.x, a.y, 0, this.d.now(), { magicId: m.tag, targetId: makeLong(m.param, m.series) });
          return;
        }
        if (m.ident === CM_PICKUP) {
          // ClMain.pas:3613-3619 SendPickup: Param = x, Tag = y.
          decodeEmpty(m.body);
          this.player?.enqueue(CM_PICKUP, m.param, m.tag, 0, this.d.now());
          return;
        }
        if (!ACTION_IDENTS.includes(m.ident)) return;
        decodeEmpty(m.body);
        const a = readAction(m);
        if (a.dir > 7) throw new ProtocolError(`direction ${a.dir} is not 0..7`);
        this.player?.enqueue(m.ident, a.x, a.y, a.dir, this.d.now()); // a full queue drops the message
        return;
      }
      default:
        return;
    }
  }

  /** LoginSrv/LMain.pas:1019-1075 AccountCreate: -1 invalid name, 0 taken. */
  private async addNewUser(m: GameMessage): Promise<void> {
    const c = decodeCredentials(m.body);
    if (!isValidAccountName(c.account) || !isValidPassword(c.password)) {
      this.queue(makeMessage(SM_NEWID_FAIL, { recog: -1 }));
      return;
    }
    if (this.d.db.getAccount(c.account)) {
      this.queue(makeMessage(SM_NEWID_FAIL, { recog: 0 }));
      return;
    }
    const { salt, hash } = await hashPassword(c.password);
    if (this.stage !== 'login') return;
    if (this.d.db.getAccount(c.account)) {
      this.queue(makeMessage(SM_NEWID_FAIL, { recog: 0 }));
      return;
    }
    this.d.db.createAccount(c.account, salt, hash, this.d.wallClock());
    this.queue(makeMessage(SM_NEWID_SUCCESS));
  }

  /** LoginSrv/LMain.pas:1190-1300 LoginUser. Codes: 0 no account, -1 wrong password, -2 locked, -3 already in. */
  private async login(m: GameMessage): Promise<void> {
    const c = decodeCredentials(m.body);
    const acc = this.d.db.getAccount(c.account);
    let code = 0;
    if (acc) {
      const now = this.d.wallClock();
      if (acc.errorCount < LOGIN_LOCK_ERRORS || now - acc.errorTick > LOGIN_LOCK_MS) {
        const ok = await verifyPassword(c.password, acc.salt, acc.hash);
        if (ok) {
          this.d.db.setLoginErrors(acc.account, 0, acc.errorTick);
          code = 1;
        } else {
          this.d.db.setLoginErrors(acc.account, acc.errorCount + 1, now);
          code = -1;
        }
      } else {
        this.d.db.setLoginErrors(acc.account, acc.errorCount, now);
        code = -2;
      }
    }
    if (this.stage !== 'login') return;
    if (code === 1 && acc) {
      const old = this.d.registry.get(acc.account);
      if (old) {
        old.close('kicked by a new login');
        code = -3;
      }
    }
    if (code !== 1 || !acc) {
      this.queue(makeMessage(SM_PASSWD_FAIL, { recog: code }));
      return;
    }
    this.account = acc.account;
    this.d.registry.set(acc.account, this);
    this.stage = 'select';
    this.queue(makeMessage(SM_PASSOK_SELECTSERVER, { series: 1 }, encodeString(this.d.serverName)));
  }

  /** DBServer/UsrSoc.pas:606-668: up to 2 characters; 'selected' marks the last one used. */
  private queryChr(): void {
    const list = this.d.db.listCharacters(this.account);
    const latest = list.reduce((best, c) => Math.max(best, c.lastSelected), 0);
    const summaries = list.map((c) => ({
      name: c.name, job: c.job, hair: c.hair, level: c.level, sex: c.sex, selected: latest > 0 && c.lastSelected === latest,
    }));
    this.queue(makeMessage(SM_QUERYCHR, { recog: summaries.length, tag: 1 }, encodeCharList(summaries)));
  }

  /** DBServer/UsrSoc.pas:758-850: 0 bad name or fields, 2 name taken, 3 two characters already, 4 internal error. */
  private newChr(m: GameMessage): void {
    const req = decodeNewChar(m.body);
    const name = req.name.trim();
    const fail = (code: number): void => this.queue(makeMessage(SM_NEWCHR_FAIL, { recog: code }));
    if (!isValidCharName(name) || req.job > 2 || req.sex > 1 || !CREATE_HAIR_STYLES.includes(req.hair)) return fail(0);
    if (this.d.db.characterExists(name)) return fail(2);
    if (this.d.db.countCharacters(this.account) >= MAX_CHARACTERS_PER_ACCOUNT) return fail(3);
    try {
      // The starter items (ObjBase.pas:16400-16427) are made with the character, in the same transaction.
      this.d.db.createCharacter(
        { name, account: this.account, job: req.job, sex: req.sex, hair: req.hair }, this.d.wallClock(), this.d.world.starterItems(req.sex),
      );
    } catch (e) {
      this.d.log(`create character ${name}: ${(e as Error).message}`);
      return fail(4);
    }
    this.queue(makeMessage(SM_NEWCHR_SUCCESS));
  }

  /** DBServer/UsrSoc.pas:690-718 (Delphi marks the row deleted; we delete it). */
  private delChr(m: GameMessage): void {
    const name = decodeString(m.body);
    const ok = this.d.db.deleteCharacter(this.account, name);
    this.queue(makeMessage(ok ? SM_DELCHR_SUCCESS : SM_DELCHR_FAIL));
  }

  /** DBServer/UsrSoc.pas:722-815 + the run-gate login, merged: SM_STARTPLAY, then the world sends the enter messages. */
  private selChr(m: GameMessage): void {
    const name = decodeString(m.body);
    const ch = this.d.db.getCharacter(this.account, name);
    if (!ch) {
      this.queue(makeMessage(SM_STARTFAIL));
      return;
    }
    this.d.db.markSelected(this.account, ch.name, this.d.wallClock());
    this.queue(makeMessage(SM_STARTPLAY));
    const { state, pos } = loadCharacterState(this.d.db, ch);
    this.player = this.d.world.enter(state, pos, (msg) => this.queue(msg), this.d.now());
    this.stage = 'game';
  }
}
