import { echoIsles } from './echoIsles.ts'
import { lostTemple } from './lostTemple.ts'
import { twistedMeadows } from './twistedMeadows.ts'
import { turtleRock } from './turtleRock.ts'
import type { MapId, MapSpec } from './types.ts'
import { valley } from './valley.ts'

export * from './types.ts'

export const MAPS: Record<MapId, MapSpec> = {
  valley,
  lost_temple: lostTemple,
  turtle_rock: turtleRock,
  echo_isles: echoIsles,
  twisted_meadows: twistedMeadows,
}

export function getMap(id?: string): MapSpec {
  if (id && Object.prototype.hasOwnProperty.call(MAPS, id)) return MAPS[id as MapId]
  return MAPS.valley
}
