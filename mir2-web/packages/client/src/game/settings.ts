// Client settings that are not in the Delphi client. Set them with a URL parameter; the browser remembers them.

/** localStorage key of the minimap mode ('0' hidden, '1' see-through, '2' solid). */
export const MINIMAP_KEY = 'mir2.miniMapMode';

/** The saved minimap mode (Delphi starts hidden each login; this client keeps the player's choice). */
export function savedMiniMapMode(storage: Pick<Storage, 'getItem'> | null): 0 | 1 | 2 {
  let saved: string | null = null;
  try {
    saved = storage?.getItem(MINIMAP_KEY) ?? null;
  } catch {
    saved = null;
  }
  return saved === '1' ? 1 : saved === '2' ? 2 : 0;
}

export function saveMiniMapMode(storage: Pick<Storage, 'setItem'> | null, mode: 0 | 1 | 2): void {
  try {
    storage?.setItem(MINIMAP_KEY, String(mode));
  } catch {
    // storage full or disabled: the mode lasts for this page only
  }
}

/** localStorage key of the smooth movement setting ('1' on, '0' off). */
export const SMOOTH_KEY = 'mir2.smoothMovement';

/**
 * Smooth movement (actor.ts moveClock): units and the camera glide between the Delphi 8 px move steps. On by default.
 * `?smooth=0` turns it off and `?smooth=1` on; the choice is kept in localStorage.
 */
export function smoothMovementSetting(search: string, storage: Pick<Storage, 'getItem' | 'setItem'> | null): boolean {
  const param = new URLSearchParams(search).get('smooth');
  if (param === '0' || param === '1') {
    try {
      storage?.setItem(SMOOTH_KEY, param);
    } catch {
      // storage full or disabled: the setting lasts for this page only
    }
    return param === '1';
  }
  let saved: string | null = null;
  try {
    saved = storage?.getItem(SMOOTH_KEY) ?? null;
  } catch {
    saved = null;
  }
  return saved !== '0';
}

/** localStorage key of the auto potion lines. */
export const AUTO_POTION_KEY = 'mir2.autoPotion';

/** 自动喝药: the server drinks below this share of HP / MP, in percent (0 = off). One setting for every hero. */
export interface AutoPotionSetting {
  hp: number;
  mp: number;
}

export function savedAutoPotion(storage: Pick<Storage, 'getItem'> | null): AutoPotionSetting {
  const share = (v: unknown): number => (typeof v === 'number' && v >= 0 && v <= 99 ? Math.floor(v) : 0);
  try {
    const saved = JSON.parse(storage?.getItem(AUTO_POTION_KEY) ?? '{}') as Partial<AutoPotionSetting> | null;
    return { hp: share(saved?.hp), mp: share(saved?.mp) };
  } catch {
    return { hp: 0, mp: 0 };
  }
}

export function saveAutoPotion(storage: Pick<Storage, 'setItem'> | null, v: AutoPotionSetting): void {
  try {
    storage?.setItem(AUTO_POTION_KEY, JSON.stringify(v));
  } catch {
    // storage full or disabled: the setting lasts for this page only
  }
}

/** localStorage key of the auto-hunt settings (only escapeHp persists; enabled always starts off on login). */
export const AUTO_HUNT_KEY = 'mir2.autoHunt';

export interface AutoHuntSetting {
  escapeHp: number;
}

export function savedAutoHunt(storage: Pick<Storage, 'getItem'> | null): AutoHuntSetting {
  const share = (v: unknown): number => (typeof v === 'number' && v >= 0 && v <= 99 ? Math.floor(v) : 0);
  try {
    const saved = JSON.parse(storage?.getItem(AUTO_HUNT_KEY) ?? '{}') as Partial<AutoHuntSetting> | null;
    return { escapeHp: share(saved?.escapeHp) };
  } catch {
    return { escapeHp: 0 };
  }
}

export function saveAutoHunt(storage: Pick<Storage, 'setItem'> | null, v: AutoHuntSetting): void {
  try {
    storage?.setItem(AUTO_HUNT_KEY, JSON.stringify({ escapeHp: v.escapeHp }));
  } catch {
    // storage full or disabled
  }
}
