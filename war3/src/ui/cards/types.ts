import type { Faction, FactionDescriptor } from '../../factions/index.ts'
import type { Entity, HeroClass, Kind, UpgradeId } from '../../game.ts'
import type { createOrders } from '../../input/targeting.ts'
import type { Session } from '../../session.ts'
import type { CommandSign } from '../commandSigns.ts'

export type AutoCastAbility = 'heal' | 'slow' | 'inner_fire'

export type PlaceFn = (
  slot: number,
  classicKey: string,
  titleBase: string,
  costLine: string,
  body: string,
  icon: string | number | { sign: CommandSign },
  fn: () => void,
  extraClass?: string,
) => HTMLButtonElement

export type PlaceUpgradeFn = (slot: number, upId: UpgradeId, bld: Entity) => void

export interface CardContext {
  app: Session
  side: Faction
  faction: FactionDescriptor
  u?: Entity
  place: PlaceFn
  placeUpgrade: PlaceUpgradeFn
  kindName: (k: Kind, tier?: number, heroClass?: HeroClass) => string
  notice: (msg: string) => void
  aim: ReturnType<typeof createOrders>['aim']
  issue: ReturnType<typeof createOrders>['issue']
  refresh: () => void
}
