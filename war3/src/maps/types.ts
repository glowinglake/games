export type MapId = 'valley' | 'lost_temple' | 'turtle_rock' | 'echo_isles' | 'twisted_meadows'

export const MAP_IDS: readonly MapId[] = [
  'valley',
  'lost_temple',
  'turtle_rock',
  'echo_isles',
  'twisted_meadows',
]

export interface MapBridge {
  cx: number
  cy: number
  width: number
  length: number
  orientation: 'h' | 'v'
}

export interface MapCamp {
  x: number
  y: number
  tier: 'green' | 'orange' | 'red'
}

export interface MapLandmark {
  kind: 'temple' | 'turtle_rock' | 'tavern' | 'merchant'
  x: number
  y: number
  r: number
}

export type Pt = { x: number; y: number }

export interface MapSpec {
  id: MapId
  zh: string
  en: string
  players: '2P' | '4P'
  wc3Size: '3:2' | '96×96' | '128×128'
  w: number
  h: number
  theme: 'valley' | 'ruins' | 'summer' | 'coastal' | 'meadow'
  sandShore: boolean
  playerBase: Pt
  rivalBase: Pt
  extraBases: Pt[]
  mines: Pt[]
  groves: Pt[]
  camps: MapCamp[]
  bridges: MapBridge[]
  roads: { from: Pt; to: Pt }[]
  landmarks: MapLandmark[]
  waterDepth(p: Pt): number
  isBridge(p: Pt): boolean
  elevation(p: Pt): number
  isCliffBlocked(p: Pt): boolean
  borderDist(p: Pt): number
  land(p: Pt): boolean
  canBuild(p: Pt, r: number): boolean
  forestDensity(p: Pt): number
}
