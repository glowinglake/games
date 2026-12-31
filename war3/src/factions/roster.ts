import { humanUnits } from './human/units.ts'
import { undeadUnits } from './undead/units.ts'
import { stats, unitMeta, type Kind } from './shared.ts'
import { producer, speeds, type UnitType } from './roles.ts'

import { orcUnits, elfUnits } from './wild/rosters.ts'
import type { Faction } from './types.ts'
type Specs = typeof humanUnits | typeof undeadUnits | typeof orcUnits | typeof elfUnits
type UnitId = Specs[Kind]['id']
export type { UnitId }

// Role keys remain stable in saved commands, models and shared production rules.
// Each faction owns its unit identities and can override any inherited attribute.
function define(kind: Kind, spec: UnitType & { id: UnitId }) {
  const [hp, damage, reach, radius] = stats[kind]
  const meta = unitMeta[kind]
  return {
    kind,
    hp,
    damage,
    reach,
    radius,
    flying: !!meta.flying,
    hitsAir: !!meta.hitsAir,
    mobile: Object.hasOwn(producer, kind) || kind === 'militia' || kind === 'elemental' || kind === 'phoenix',
    spellImmune: kind === 'tank' || kind === 'breaker',
    summoned: kind === 'elemental' || kind === 'phoenix',
    splash: kind === 'mortar' || kind === 'cannon_tower' || kind === 'phoenix',
    speed: speeds[kind],
    drain: 0,
    frost: 0,
    sanctuary: 0,
    ...spec,
  }
}
type Definition = ReturnType<typeof define>
function makeRoster(specs: Specs) {
  const roster = {} as Record<Kind, Definition>
  for (const k of Object.keys(specs) as Kind[]) roster[k] = define(k, specs[k])
  return roster
}
export const humanRoster = makeRoster(humanUnits)
export const undeadRoster = makeRoster(undeadUnits)
export const rosters = {
  human: humanRoster,
  undead: undeadRoster,
  orc: makeRoster(orcUnits),
  nightelf: makeRoster(elfUnits),
}
export const unitsById = Object.fromEntries(
  Object.values(rosters)
    .flatMap((r) => Object.values(r))
    .map((def) => [def.id, def]),
) as Record<UnitId, Definition>
export const definition = (kind: Kind, faction: Faction) => rosters[faction][kind]
export function changeRole(unit: { kind: Kind; unitId: UnitId; faction: Faction }, kind: Kind) {
  unit.kind = kind
  unit.unitId = definition(kind, unit.faction).id
}
