import { describe, expect, it } from 'vitest';
import { CS_BUBBLE, CS_STONE, SKILL_SHIELD } from '@mir2/shared/game/magic';
import type { ClientMagic } from '@mir2/shared/protocol/bodies';
import { AUTO_SHIELD_RETRY_MS, loadAutoShield, saveAutoShield, shouldAutoCastShield, type AutoShieldCheck } from './autoShield';

const SHIELD_MAGIC: ClientMagic = {
  key: 0x44,
  level: 3,
  curTrain: 0,
  def: {
    id: SKILL_SHIELD,
    name: '魔法盾',
    effectType: 4,
    effect: 29,
    spell: 20,
    power: 0,
    maxPower: 0,
    defSpell: 30,
    defPower: 0,
    defMaxPower: 0,
    job: 1,
    needLevel: [31, 34, 38],
    maxTrain: [300, 700, 1000],
    delay: 0,
  },
};

function base(patch: Partial<AutoShieldCheck> = {}): AutoShieldCheck {
  return {
    enabled: true,
    magic: SHIELD_MAGIC,
    dead: false,
    swappingMap: false,
    status: 0,
    mp: 100,
    canCastNow: true,
    now: 5000,
    lastTryAt: Number.NEGATIVE_INFINITY,
    ...patch,
  };
}

describe('autoShield (自动魔法盾)', () => {
  it('persists on/off state in storage and defaults to off', () => {
    const map = new Map<string, string>();
    const store = {
      getItem: (k: string) => map.get(k) ?? null,
      setItem: (k: string, v: string) => { map.set(k, v); },
    };
    expect(loadAutoShield(store)).toBe(false);
    saveAutoShield(store, true);
    expect(loadAutoShield(store)).toBe(true);
    saveAutoShield(store, false);
    expect(loadAutoShield(store)).toBe(false);
  });

  it('fires when enabled, learned, alive, unshielded, ready, and MP is sufficient', () => {
    expect(shouldAutoCastShield(base())).toBe(true);
    expect(shouldAutoCastShield(base({ enabled: false }))).toBe(false);
    expect(shouldAutoCastShield(base({ magic: undefined }))).toBe(false);
    expect(shouldAutoCastShield(base({ dead: true }))).toBe(false);
    expect(shouldAutoCastShield(base({ swappingMap: true }))).toBe(false);
    expect(shouldAutoCastShield(base({ canCastNow: false }))).toBe(false);
  });

  it('does not cast while shield is already active, while paralysed, with low MP, or inside retry window', () => {
    expect(shouldAutoCastShield(base({ status: CS_BUBBLE }))).toBe(false);
    expect(shouldAutoCastShield(base({ status: CS_STONE }))).toBe(false);
    // spell + defSpell = 20 + 30 = 50 MP
    expect(shouldAutoCastShield(base({ mp: 49 }))).toBe(false);
    expect(shouldAutoCastShield(base({ mp: 50 }))).toBe(true);
    expect(shouldAutoCastShield(base({ now: 5000, lastTryAt: 5000 - AUTO_SHIELD_RETRY_MS + 1 }))).toBe(false);
    expect(shouldAutoCastShield(base({ now: 5000, lastTryAt: 5000 - AUTO_SHIELD_RETRY_MS }))).toBe(true);
  });
});
