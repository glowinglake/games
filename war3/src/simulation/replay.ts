import { factionNames } from '../factions/wild/rosters.ts'
import { MAP_IDS, type MapId } from '../maps.ts'
import { Game, RULESET_VERSION, type RecordData } from '../game.ts'

export function parseRecord(raw: string): RecordData {
  const data = JSON.parse(raw)
  if (data?.version !== RULESET_VERSION) throw new Error('Incompatible simulation version')
  if (
    typeof data.faction !== 'string' ||
    !Object.hasOwn(factionNames, data.faction) ||
    (data.rival !== undefined &&
      (typeof data.rival !== 'string' || !Object.hasOwn(factionNames, data.rival))) ||
    (data.difficulty !== undefined && !['relaxed', 'normal', 'hard'].includes(data.difficulty)) ||
    (data.map !== undefined && (typeof data.map !== 'string' || !MAP_IDS.includes(data.map as MapId))) ||
    ![0, 1, 2, 3].includes(data.champion) ||
    !Number.isSafeInteger(data.length) ||
    data.length < 0 ||
    !Array.isArray(data.commands)
  )
    throw new Error('Invalid recording')
  let last = 0
  for (const entry of data.commands) {
    if (
      !Number.isSafeInteger(entry?.tick) ||
      entry.tick < last ||
      entry.tick > data.length ||
      typeof entry.action?.type !== 'string'
    )
      throw new Error('Invalid command log')
    last = entry.tick
  }
  return data
}

// Saving and spectating must apply the same orders, including the last tick.
export class Playback {
  private index = 0
  readonly record: RecordData
  constructor(record: RecordData) {
    if (record.version !== RULESET_VERSION) throw new Error('Incompatible simulation version')
    this.record = record
  }
  apply(game: Game) {
    const { commands, length } = this.record
    if (game.result && game.tick < length) throw new Error('Unexpected end at tick ' + game.tick)
    while (this.index < commands.length && commands[this.index].tick <= game.tick) {
      const { tick, action } = commands[this.index]
      let error: string
      try {
        error = tick !== game.tick ? 'late' : game.issue(action, false)
      } catch {
        error = 'invalid'
      }
      if (error) throw new Error('Rejected ' + action.type + ' at tick ' + tick + ' (' + error + ')')
      this.index++
    }
  }
}

export function restoreGame(record: RecordData) {
  const cursor = new Playback(record)
  const game = new Game(
    record.champion,
    false,
    record.faction,
    record.rival,
    record.difficulty,
    record.map ?? 'valley',
  )
  while (game.tick < record.length && !game.result) {
    cursor.apply(game)
    game.step()
  }
  cursor.apply(game)
  game.history = structuredClone(record)
  game.message = ''
  return game
}
