import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import { nakedHumanFeature } from '@mir2/shared/game/feature';
import { CS_HIDE } from '@mir2/shared/game/magic';
import { makeMonsterFeature } from '@mir2/shared/game/monsters';
import type { FrameTexture } from '../assets/libLoader';
import { ActorSprite } from './actorSprite';
import { GHOST_ALPHA, GhostLayer } from './ghostLayer';
import { HumanActor } from './humanActor';
import { MonsterActor } from './monsterActor';
import { MonsterSprite } from './monsterSprite';

const tex = (): FrameTexture => ({ texture: Texture.EMPTY, width: 48, height: 64, offX: 2, offY: -45 });
const loader = { frame: () => tex() };
const libs = { body: loader, hair: loader, weapon: loader };

describe('ghost sprites (PlayScn.pas:1361-1385 DrawChr with blend = TRUE)', () => {
  it('a ghost ActorSprite draws only the character at 50 % (Color256Mix), no name, HP bar or overlays', () => {
    const g = new ActorSprite(libs, { ghost: true });
    const me = new HumanActor(1, 10, 10, 4, nakedHumanFeature(0, 0), 0, true);
    g.update(me, 0);
    expect(g.root.alpha).toBe(GHOST_ALPHA);
    expect(g.root.children).toHaveLength(1);
    expect(g.bodyRect()).not.toBeNull();
  });

  it('a ghost MonsterSprite draws only the body at 50 %', () => {
    const g = new MonsterSprite(loader, { ghost: true });
    g.update(new MonsterActor(2, 10, 10, 0, makeMonsterFeature(11, 0, 160), 0), 0);
    expect(g.root.alpha).toBe(GHOST_ALPHA);
    expect(g.root.children).toHaveLength(1);
  });
});

describe('GhostLayer: own character and the focused creature over the map objects', () => {
  const make = () => new GhostLayer(libs, loader);
  const me = () => new HumanActor(1, 10, 10, 4, nakedHumanFeature(0, 0), 0, true);
  const hen = () => new MonsterActor(2, 12, 10, 0, makeMonsterFeature(11, 0, 160), 0);

  it('draws ghosts for self and focus', () => {
    const layer = make();
    layer.update([me(), hen()], 0);
    expect(layer.ids()).toEqual([1, 2]);
    expect(layer.container.children).toHaveLength(2);
  });

  it('skips an invisible (STATE_TRANSPARENT) actor and a focus that is self', () => {
    const layer = make();
    const self = me();
    self.status = CS_HIDE;
    layer.update([self, null], 0);
    expect(layer.ids()).toEqual([]);
    const self2 = me();
    layer.update([self2, self2], 0);
    expect(layer.ids()).toEqual([1]);
  });

  it('removes a ghost when its actor is no longer self or focus', () => {
    const layer = make();
    layer.update([me(), hen()], 0);
    layer.update([me(), null], 0);
    expect(layer.ids()).toEqual([1]);
    expect(layer.container.children).toHaveLength(1);
  });
});
