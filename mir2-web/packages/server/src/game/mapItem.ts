// An item or a gold pile on the ground (TMapItem, Common/Grobal2.pas:1340-1349).
import type { UserItem } from '@mir2/shared/game/spawns';

export interface MapItem {
  /** Unique id sent as SM_ITEMSHOW Recog (Delphi sends the pointer). */
  id: number;
  name: string;
  /** DnItems index. */
  looks: number;
  /** Gold amount (gold piles only). */
  count: number;
  /** The bag item; null for gold. */
  item: UserItem | null;
  x: number;
  y: number;
  /** OfBaseObject: only this object may pick it up until FloorItemCanPickUpTime passes (null = anyone). */
  owner: object | null;
  /** DropBaseObject. */
  dropper: object | null;
  /** dwCanPickUpTick: drop time. */
  dropTick: number;
  /** OSObject.dwAddTime: for ClearDropOnFloorItemTime. */
  addTime: number;
}
