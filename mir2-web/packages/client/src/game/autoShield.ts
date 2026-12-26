// Client-side Auto Magic Shield (自动魔法盾, not Delphi): when toggled on, automatically casts 魔法盾 whenever the shield
// is off, the hero is alive and able to cast, and enough MP is available. The toggle also goes to the server
// (CM_SHIELD_LOCK): while on, a running shield never ends, so it is cast once (and again only after death).
import { clientCanCast, CS_BUBBLE, CS_STONE, spellPoint } from '@mir2/shared/game/magic';
import type { ClientMagic } from '@mir2/shared/protocol/bodies';

export const AUTO_SHIELD_KEY = 'mir2.autoMagicShield';
/** Minimum gap between automatic cast attempts while waiting for SM_CHARSTATUSCHANGED from the server. */
export const AUTO_SHIELD_RETRY_MS = 1500;

export function loadAutoShield(storage: Pick<Storage, 'getItem'> | null): boolean {
  try {
    return storage?.getItem(AUTO_SHIELD_KEY) === '1';
  } catch {
    return false;
  }
}

export function saveAutoShield(storage: Pick<Storage, 'setItem'> | null, enabled: boolean): void {
  try {
    storage?.setItem(AUTO_SHIELD_KEY, enabled ? '1' : '0');
  } catch {
    // Storage disabled or full.
  }
}

export interface AutoShieldCheck {
  enabled: boolean;
  magic: ClientMagic | undefined;
  dead: boolean;
  swappingMap: boolean;
  status: number;
  mp: number;
  canCastNow: boolean;
  now: number;
  lastTryAt: number;
}

/** True when the client should automatically cast 魔法盾 on this frame. */
export function shouldAutoCastShield(s: AutoShieldCheck): boolean {
  if (!s.enabled || !s.magic || s.dead || s.swappingMap || !s.canCastNow) return false;
  if ((s.status & CS_BUBBLE) !== 0 || (s.status & CS_STONE) !== 0) return false;
  if (s.now - s.lastTryAt < AUTO_SHIELD_RETRY_MS) return false;
  const cost = spellPoint(s.magic.def, s.magic.level);
  return clientCanCast(s.magic.def, s.mp) && s.mp >= cost;
}
