import { describe, expect, it } from 'vitest';
import { apprOf, makeMonsterFeature } from '@mir2/shared/game/monsters';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { parseNpcScript } from '@mir2/shared/game/npcScript';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { RCC_MERCHANT, SM_HIT, SM_TURN } from '@mir2/shared/protocol/idents';
import type { Rng } from '@mir2/shared/util/rng';
import { fakeContext } from '../testing/fakeContext';
import type { Creature } from './creature';
import { Envir } from './envir';
import { createNpcSessionState, ensureNpcSession, extractJumpLabels, Npc } from './npc';

function scriptedRng(values: number[]): Rng {
  let idx = 0;
  return {
    next: () => 0,
    random: (n: number) => (n <= 0 ? 0 : (values[idx++] ?? 1) % n),
  };
}

describe('Npc (TNormNpc)', () => {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const script = parseNpcScript('[@main]\n你好\\<传送/@go>\\', false);

  it('reports RCC_MERCHANT feature with appr and non-player / non-undead flags', () => {
    const npc = new Npc(77, '传送员', envir, 10, 12, 2, 15, script, false);
    expect(npc.name).toBe('传送员');
    expect(npc.isPlayer).toBe(false);
    expect(npc.undead).toBe(false);
    expect(npc.isMerchant).toBe(false);
    expect(npc.feature()).toBe(makeMonsterFeature(RCC_MERCHANT, 0, 15));
    expect(apprOf(npc.feature())).toBe(15);
  });

  it('runs idle turn (SM_TURN) and swing (SM_HIT) at 250 ms cadence (ObjNpc.pas:1633-1639)', () => {
    // 1st run at 250ms: random(50)=0 -> turn to dir 5
    // 2nd run at 500ms: random(50)=1 (no turn), random(50)=0 -> swing SM_HIT
    const ctx = fakeContext(scriptedRng([0, 5, 1, 0]));
    const npc = new Npc(78, '商店', envir, 10, 12, 2, 1, script, true);

    npc.runIdle(ctx, 100); // < 250 ms -> skipped
    expect(ctx.refs).toHaveLength(0);

    npc.runIdle(ctx, 250);
    expect(ctx.refs).toHaveLength(1);
    expect(ctx.refs[0].m.ident).toBe(SM_TURN);
    expect(npc.dir).toBe(5);

    npc.runIdle(ctx, 400); // < 250 ms since 250 -> skipped
    expect(ctx.refs).toHaveLength(1);

    npc.runIdle(ctx, 500);
    expect(ctx.refs).toHaveLength(2);
    expect(ctx.refs[1].m.ident).toBe(SM_HIT);
    expect(ctx.refs[1].m.series).toBe(5);
  });

  it('resets P-vars when switching NPCs and extracts clickable labels', () => {
    const state = createNpcSessionState();
    ensureNpcSession(state, 10);
    state.pVars[3] = 42;
    state.nVars.set(1, 99);
    state.sVars.set(2, 'hello');

    // Same NPC keeps pVars
    ensureNpcSession(state, 10);
    expect(state.pVars[3]).toBe(42);

    // Different NPC resets pVars while keeping dynamic nVars/sVars
    ensureNpcSession(state, 11);
    expect(state.npcId).toBe(11);
    expect(state.pVars.every((v) => v === 0)).toBe(true);
    expect(state.nVars.get(1)).toBe(99);
    expect(state.sVars.get(2)).toBe('hello');

    const labels = extractJumpLabels('<C>欢迎</C>\\<买/@Buy> <离开/@EXIT>\\<无标签>');
    expect([...labels]).toEqual(['@buy', '@exit']);
  });
});
