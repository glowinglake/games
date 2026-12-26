// PlayScn.pas:1361-1385: after the map objects, Delphi draws the own character again with DrawChr(blend = TRUE), then
// the focused creature (g_FocusCret) and the spell target (g_MagicTarget), each unless it is invisible
// (m_nState and $00800000 = STATE_TRANSPARENT). The blended copy (DrawBlend mode 0 = Color256Mix, 50 %) lets the player
// see them behind walls, trees and roofs. Where nothing covers them, the copy lies on the normal drawing.
import { Container } from 'pixi.js';
import { CS_HIDE } from '@mir2/shared/game/magic';
import type { Actor } from './actor';
import { ActorSprite, GHOST_ALPHA, type HumanLibraries } from './actorSprite';
import { HumanActor } from './humanActor';
import type { MonsterActor } from './monsterActor';
import { MonsterSprite, type MonsterFrameLoader } from './monsterSprite';

export { GHOST_ALPHA };

type Ghost = { kind: 'human'; sprite: ActorSprite } | { kind: 'monster'; sprite: MonsterSprite };

export class GhostLayer {
  /** Goes into the map world above MapRenderer.objects. */
  readonly container = new Container();
  private readonly ghosts = new Map<number, Ghost>();

  constructor(private readonly human: HumanLibraries, private readonly monster: MonsterFrameLoader) {}

  /** `actors`: the own character, then the focused creature and the spell target (null when there is none). */
  update(actors: readonly (Actor | null)[], now: number): void {
    const want = new Map<number, Actor>();
    for (const a of actors) if (a && (a.status & CS_HIDE) === 0 && !want.has(a.id)) want.set(a.id, a);
    for (const [id, g] of this.ghosts) {
      if (!want.has(id)) {
        g.sprite.destroy();
        this.ghosts.delete(id);
      }
    }
    for (const [id, a] of want) {
      const isHuman = a instanceof HumanActor;
      let g = this.ghosts.get(id);
      if (g && (g.kind === 'human') !== isHuman) {
        g.sprite.destroy();
        g = undefined;
      }
      if (!g) {
        g = isHuman
          ? { kind: 'human', sprite: new ActorSprite(this.human, { ghost: true }) }
          : { kind: 'monster', sprite: new MonsterSprite(this.monster, { ghost: true }) };
        this.ghosts.set(id, g);
        this.container.addChild(g.sprite.root);
      }
      if (g.kind === 'human') g.sprite.update(a as HumanActor, now);
      else g.sprite.update(a as MonsterActor, now);
    }
  }

  ids(): number[] {
    return [...this.ghosts.keys()].sort((x, y) => x - y);
  }

  destroy(): void {
    for (const g of this.ghosts.values()) g.sprite.destroy();
    this.ghosts.clear();
    this.container.destroy({ children: true });
  }
}
