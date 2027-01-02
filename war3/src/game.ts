// Public entry point for browser code, tools and recorded simulation tests.
export { Game } from './simulation/game.ts'
export * from './simulation/entity.ts'
export * from './factions/shared.ts'
export {
  MAPS,
  MAP_IDS,
  getMap,
  type MapId,
  type MapSpec,
} from './maps.ts'
export {
  HERO_CLASSES,
  HERO_DEFS,
  ITEM_DEFS,
  ITEM_SHOP_ORDER,
  UPGRADE_DEFS,
  type AttackType,
  type ArmorType,
  type HeroClass,
  type ItemId,
  type ItemSlot,
  type UpgradeId,
} from './factions/index.ts'
