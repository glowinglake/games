// Not Delphi: the market 寄售 (user request 2026-12-05). One list for the whole world, open at every warehouse keeper
// (scriptFixes.ts addMarketLinks). A seller lists a weapon, armour, helmet or jewelry item from the bag at any price;
// a buyer pays that price; the seller gets all of it (no fee). Sellers may be offline: their gold is then added to
// their database row in the same transaction that removes the listing, so no gold is lost and none is made twice.
// Every change is written at once: the listing table and the players' rows move together in one transaction.
import { MAX_BAG_ITEMS, type StdItem } from '@mir2/shared/game/items';
import { MARKET_MAX_LISTINGS, MARKET_MINE, MARKET_PAGE_SIZE, marketKind } from '@mir2/shared/game/marketPrices';
import type { UserItem } from '@mir2/shared/game/spawns';
import { makeMessage } from '@mir2/shared/protocol/codec';
import { SM_GOLDCHANGED } from '@mir2/shared/protocol/idents';
import type { MarketListBody, MarketRow } from '@mir2/shared/protocol/market';
import type { Database } from '../db/database';
import { HUMAN_MAX_GOLD, sysMessage, toClientItem } from './drops';
import { addItemMessage, weightChanged } from './equipment';
import type { Player } from './player';

export interface MarketListing {
  item: UserItem;
  seller: string;
  price: number;
  /** Wall-clock ms. */
  listedAt: number;
  /** Wall-clock ms of the last price change. */
  pricedAt: number;
}

export interface MarketSale {
  at: number;
  name: string;
  price: number;
  seller: string;
  buyer: string;
  sellerBot: boolean;
  buyerBot: boolean;
}

export interface MarketHost {
  std(index: number): StdItem | undefined;
  /** The player in the world with this name (null = offline). */
  findPlayer(name: string): Player | null;
  /** Writes an online player's row (bag, gold, ...) now; throws on a database error. */
  savePlayer(p: Player): void;
  /** Absent in tests without a database: the market then lives in memory only. */
  db?: Database | null;
  wallNow(): number;
}

/** null = done; else the reason, for the player. */
export type MarketResult = string | null;

/** Sales kept for the bot panel. */
const SALE_LOG = 200;

export class Market {
  private readonly listings = new Map<number, MarketListing>();
  readonly sales: MarketSale[] = [];
  /** Bumped on every change (cheapestByStd cache). */
  private version = 0;
  private cheap: { version: number; map: Map<number, MarketListing> } | null = null;

  constructor(private readonly host: MarketHost) {
    for (const r of host.db?.listMarket() ?? []) {
      this.listings.set(r.item.makeIndex, { item: { ...r.item }, seller: r.seller, price: r.price, listedAt: r.listedAt, pricedAt: r.pricedAt });
    }
  }

  /** The market's wall clock (listing and price times use it). */
  now(): number {
    return this.host.wallNow();
  }

  get size(): number {
    return this.listings.size;
  }

  all(): IterableIterator<MarketListing> {
    return this.listings.values();
  }

  get(makeIndex: number): MarketListing | undefined {
    return this.listings.get(makeIndex);
  }

  /** The cheapest listing of each item (StdItems index); cached until the market changes. Bots shop from this. */
  cheapestByStd(): ReadonlyMap<number, MarketListing> {
    if (this.cheap?.version === this.version) return this.cheap.map;
    const map = new Map<number, MarketListing>();
    for (const l of this.listings.values()) {
      const old = map.get(l.item.index);
      if (!old || l.price < old.price) map.set(l.item.index, l);
    }
    this.cheap = { version: this.version, map };
    return map;
  }

  countOf(seller: string): number {
    const s = seller.toLowerCase();
    let n = 0;
    for (const l of this.listings.values()) if (l.seller.toLowerCase() === s) n++;
    return n;
  }

  /** The listings of a group (dearest first, user decision 2026-12-07) or of `p` (MARKET_MINE, newest first). */
  select(p: Player, kind: number): MarketListing[] {
    const me = p.name.toLowerCase();
    const out: MarketListing[] = [];
    for (const l of this.listings.values()) {
      if (kind === MARKET_MINE) {
        if (l.seller.toLowerCase() === me) out.push(l);
        continue;
      }
      const std = this.host.std(l.item.index);
      if (std && (kind === 0 || marketKind(std) === kind)) out.push(l);
    }
    return kind === MARKET_MINE
      ? out.sort((a, b) => b.listedAt - a.listedAt)
      : out.sort((a, b) => b.price - a.price || a.listedAt - b.listedAt);
  }

  /** One page of a list for the client (SM_MARKET_LIST body). */
  page(p: Player, kind: number, page: number): MarketListBody {
    const list = this.select(p, kind);
    const pages = Math.max(1, Math.ceil(list.length / MARKET_PAGE_SIZE));
    const at = Math.min(Math.max(0, Math.floor(page)), pages - 1);
    const rows: MarketRow[] = [];
    for (const l of list.slice(at * MARKET_PAGE_SIZE, (at + 1) * MARKET_PAGE_SIZE)) {
      const std = this.host.std(l.item.index);
      if (std) rows.push({ price: l.price, seller: l.seller, item: toClientItem(std, l.item) });
    }
    return { kind, page: at, pages, total: list.length, rows };
  }

  /** Lists an item of p's bag at `price`. */
  list(p: Player, makeIndex: number, price: number): MarketResult {
    const at = p.bag.findIndex((it) => it.makeIndex === makeIndex);
    if (at < 0) return '包裹里没有这件物品。';
    const item = p.bag[at];
    const std = this.host.std(item.index);
    if (!std || marketKind(std) === 0) return '寄售只收武器、衣服、头盔和首饰。';
    if (!Number.isInteger(price) || price < 1 || price > HUMAN_MAX_GOLD) return `价格要在 1 到 ${HUMAN_MAX_GOLD} 金币之间。`;
    if (this.countOf(p.name) >= MARKET_MAX_LISTINGS) return `每人最多寄售 ${MARKET_MAX_LISTINGS} 件物品。`;
    const now = this.host.wallNow();
    const l: MarketListing = { item, seller: p.name, price, listedAt: now, pricedAt: now };
    p.bag.splice(at, 1);
    try {
      this.write(() => {
        this.host.db?.insertListing({ item: { ...item }, seller: p.name, price, listedAt: now, pricedAt: now });
        this.host.savePlayer(p);
      });
    } catch {
      p.bag.splice(at, 0, item);
      return '寄售失败，请稍后再试。';
    }
    this.listings.set(makeIndex, l);
    this.version++;
    weightChanged(p);
    return null;
  }

  /** p buys a listing; `seen` = the price p saw (a changed price is refused). */
  buy(p: Player, makeIndex: number, seen: number): MarketResult {
    const l = this.listings.get(makeIndex);
    if (!l) return '这件物品已经卖出或取回了。';
    if (l.price !== seen) return `价格已改为 ${l.price} 金币，请重新确认。`;
    if (l.seller.toLowerCase() === p.name.toLowerCase()) return '这是你自己寄售的物品，请在“我的寄售”取回。';
    const std = this.host.std(l.item.index);
    if (!std) return '这件物品不能购买。';
    if (p.gold < l.price) return '你的金币不够。';
    if (p.bag.length >= MAX_BAG_ITEMS || p.weight + std.weight > p.maxWeight) return '你的包裹放不下了。';
    const seller = this.host.findPlayer(l.seller);
    if (seller) {
      if (seller.gold + l.price > HUMAN_MAX_GOLD) return '卖家的金币已满，暂时不能购买。';
    } else {
      const g = this.host.db?.characterGold(l.seller);
      if (g !== undefined && g + l.price > HUMAN_MAX_GOLD) return '卖家的金币已满，暂时不能购买。';
    }
    // Memory first, then one transaction for the listing, the buyer, and the seller (online row or offline gold).
    p.gold -= l.price;
    p.bag.push(l.item);
    if (seller) seller.gold += l.price;
    try {
      this.write(() => {
        const db = this.host.db;
        if (db && !db.deleteListing(makeIndex)) throw new Error('listing gone');
        if (!seller && db && db.characterGold(l.seller) !== undefined && !db.addGoldOffline(l.seller, l.price, HUMAN_MAX_GOLD)) {
          throw new Error('seller gold');
        }
        this.host.savePlayer(p);
        if (seller) this.host.savePlayer(seller);
      });
    } catch {
      p.gold += l.price;
      p.bag.pop();
      if (seller) seller.gold -= l.price;
      return '购买失败，请稍后再试。';
    }
    this.listings.delete(makeIndex);
    this.version++;
    const add = addItemMessage(p, l.item);
    if (add) p.send(add);
    weightChanged(p);
    p.send(makeMessage(SM_GOLDCHANGED, { recog: p.gold }));
    if (seller) {
      seller.send(makeMessage(SM_GOLDCHANGED, { recog: seller.gold }));
      sysMessage(seller, `你寄售的 ${std.name} 已被 ${p.name} 买走，获得 ${l.price} 金币。`);
    }
    this.sales.push({
      at: this.host.wallNow(), name: std.name, price: l.price, seller: l.seller, buyer: p.name,
      sellerBot: seller ? seller.bot : false, buyerBot: p.bot,
    });
    if (this.sales.length > SALE_LOG) this.sales.splice(0, this.sales.length - SALE_LOG);
    return null;
  }

  /** p takes its own listing back into the bag. */
  takeBack(p: Player, makeIndex: number): MarketResult {
    const l = this.listings.get(makeIndex);
    if (!l || l.seller.toLowerCase() !== p.name.toLowerCase()) return '没有这件寄售物品。';
    const std = this.host.std(l.item.index);
    if (!std) return '这件物品不能取回。';
    if (p.bag.length >= MAX_BAG_ITEMS || p.weight + std.weight > p.maxWeight) return '你的包裹放不下了。';
    p.bag.push(l.item);
    try {
      this.write(() => {
        if (this.host.db && !this.host.db.deleteListing(makeIndex)) throw new Error('listing gone');
        this.host.savePlayer(p);
      });
    } catch {
      p.bag.pop();
      return '取回失败，请稍后再试。';
    }
    this.listings.delete(makeIndex);
    this.version++;
    const add = addItemMessage(p, l.item);
    if (add) p.send(add);
    weightChanged(p);
    return null;
  }

  /** A new price for a listing (bots lower a price that does not sell). */
  setPrice(makeIndex: number, price: number): void {
    const l = this.listings.get(makeIndex);
    if (!l || !Number.isInteger(price) || price < 1 || price > HUMAN_MAX_GOLD) return;
    const now = this.host.wallNow();
    this.host.db?.setListingPrice(makeIndex, price, now);
    l.price = price;
    l.pricedAt = now;
    this.version++;
  }

  private write(fn: () => void): void {
    const db = this.host.db;
    if (db) db.transaction(fn);
    else fn();
  }
}
