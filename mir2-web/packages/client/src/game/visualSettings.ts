// Client visual smoothing settings (not Delphi). Saved in localStorage and toggled live in-game (F12 / 画质 button).
import { SMOOTH_KEY } from './settings';

export type UpscaleFilter = 'xbrz' | 'cas' | 'sharp' | 'nearest';

export interface VisualSettings {
  /** World upscaling filter: 'xbrz', 'cas' (linear + CAS), 'sharp' (sharp-bilinear), or 'nearest' (original). */
  filter: UpscaleFilter;
  /** Additive spell frame cross-fade, subtle bloom glow, and projectile spark trails. */
  spellSmooth: boolean;
  /** Smooth HP bar drain trail, floating damage/heal numbers, and brief hit-flash on struck actors. */
  combatFx: boolean;
  /** Sub-pixel smooth movement (synced with moveClock.smooth / SMOOTH_KEY). */
  smoothMove: boolean;
  /** 技能补帧: in-between spell frames (magic_mid, npm run mid-frames) in the second half of each frame. */
  midFrames: boolean;
  /** 人物补帧: in-between body, hair and weapon frames (hum_mid, hair2_mid, weapon_mid). */
  midBody: boolean;
}

export const VISUAL_SETTINGS_KEY = 'mir2.visualSettings';

export const DEFAULT_VISUAL_SETTINGS: VisualSettings = {
  filter: 'xbrz',
  spellSmooth: true,
  combatFx: true,
  smoothMove: true,
  midFrames: true,
  midBody: true,
};

/** Runtime flags read inside hot sprite/HP-bar update loops without threading props everywhere. */
export const visualFx = {
  combatFx: false,
};

function isFilter(v: unknown): v is UpscaleFilter {
  return v === 'xbrz' || v === 'cas' || v === 'sharp' || v === 'nearest';
}

export function loadVisualSettings(
  search: string,
  storage: Pick<Storage, 'getItem' | 'setItem'> | null,
): VisualSettings {
  const out: VisualSettings = { ...DEFAULT_VISUAL_SETTINGS };
  try {
    const raw = storage?.getItem(VISUAL_SETTINGS_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<VisualSettings>;
      if (isFilter(parsed.filter)) out.filter = parsed.filter;
      if (typeof parsed.spellSmooth === 'boolean') out.spellSmooth = parsed.spellSmooth;
      if (typeof parsed.combatFx === 'boolean') out.combatFx = parsed.combatFx;
      if (typeof parsed.smoothMove === 'boolean') out.smoothMove = parsed.smoothMove;
      if (typeof parsed.midFrames === 'boolean') out.midFrames = parsed.midFrames;
      if (typeof parsed.midBody === 'boolean') out.midBody = parsed.midBody;
    } else {
      const legacySmooth = storage?.getItem(SMOOTH_KEY);
      if (legacySmooth === '0') out.smoothMove = false;
    }
  } catch {
    // Ignore corrupt or disabled storage.
  }

  const params = new URLSearchParams(search);
  const fParam = params.get('filter');
  if (isFilter(fParam)) out.filter = fParam;
  else if (fParam === 'off') out.filter = 'nearest';

  const sParam = params.get('smooth');
  if (sParam === '0' || sParam === '1') out.smoothMove = sParam === '1';
  const mParam = params.get('mid');
  if (mParam === '0' || mParam === '1') out.midFrames = out.midBody = mParam === '1';

  return out;
}

export function saveVisualSettings(
  storage: Pick<Storage, 'setItem'> | null,
  settings: VisualSettings,
): void {
  try {
    storage?.setItem(VISUAL_SETTINGS_KEY, JSON.stringify(settings));
    storage?.setItem(SMOOTH_KEY, settings.smoothMove ? '1' : '0');
  } catch {
    // Storage disabled or full.
  }
}
