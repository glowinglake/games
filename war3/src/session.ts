import type { AbilityId } from './factions/abilities.ts'
import { Game, type RecordData } from './game.ts'
import type { Playback } from './simulation/replay.ts'
import type { Point } from './navigation.ts'
import type { View } from './view.ts'
import type { LivePortrait } from './scene/portrait.ts'
import { options } from './preferences.ts'

export type TargetMode =
  | ''
  | 'build'
  | 'strike'
  | 'walk'
  | 'march'
  | 'patrol'
  | 'repair'
  | 'gather'
  | 'rally'
  | { type: 'ability'; ability: AbilityId }
  | { type: 'heroSpell'; heroId: number; slot: 0 | 1 | 2 | 3 }

// Mutable browser state belongs to one game window. The simulation never imports it.
export function createSession(view: View, livePortrait: LivePortrait) {
  return {
    view,
    livePortrait,
    game: new Game(options.champion, true, options.faction),
    replay: undefined as RecordData | undefined,
    cursorLog: undefined as Playback | undefined,
    speed: 1,
    mode: '' as TargetMode,
    cardMenu: 'main' as 'main' | 'build' | 'skills',
    tutorial: 0,
    tutorialEnd: 0,
    menuTime: 0,
    acc: 0,
    targetZoom: 1,
    pointer: { x: -1, y: -1 },
    pointerInside: false,
    pointerOverControl: false,
    pan: undefined as Point | undefined,
    drag: undefined as Point | undefined,
    battleLog: [] as string[],
    hudKey: '',
    bindings: {} as Record<string, () => void>,
    groups: {} as Record<string, number[]>,
    held: new Set<string>(),
  }
}
export type Session = ReturnType<typeof createSession>
