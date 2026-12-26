// Not Delphi: the body of SM_MARKET_LIST (market 寄售, server game/market.ts). JSON in the Mir string encoding: the
// rows carry a full ClientItem (for the item hint) plus the price and the seller, which no Delphi body has.
import type { ClientItem } from './bodies';
import { decodeString, encodeString } from './messages';

export interface MarketRow {
  price: number;
  seller: string;
  item: ClientItem;
}

export interface MarketListBody {
  /** MARKET_KIND_NAMES index, or MARKET_MINE. */
  kind: number;
  page: number;
  pages: number;
  total: number;
  rows: MarketRow[];
}

export function encodeMarketList(b: MarketListBody): Uint8Array {
  return encodeString(JSON.stringify(b));
}

export function decodeMarketList(raw: Uint8Array): MarketListBody | null {
  try {
    const b = JSON.parse(decodeString(raw)) as MarketListBody;
    return Array.isArray(b.rows) ? b : null;
  } catch {
    return null;
  }
}
