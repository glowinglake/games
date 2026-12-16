/**
 * Painted Three Kingdoms icons (from public/assets/icons/) plus crisp HUD audio icons.
 */
import type { ReactNode } from 'react';
import type { TacticCategory } from '../core/types';

function iconPath(name: string): string {
  const base = (import.meta as unknown as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? './';
  return `${base}assets/icons/${name}.jpg`;
}

export function ItemKindIcon({
  kind,
  weaponType,
  isFruit,
  isTreasure,
  size = 20,
}: {
  kind: string;
  weaponType?: string;
  isFruit?: boolean;
  isTreasure?: boolean;
  size?: number;
}): ReactNode {
  let file = 'consumable';
  if (isFruit) file = 'fruit';
  else if (kind === 'promotion') file = 'seal';
  else if (kind === 'weapon') {
    if (weaponType === 'spear') file = 'spear';
    else if (weaponType === 'bow') file = 'bow';
    else if (weaponType === 'fan') file = 'fan';
    else file = 'sword';
  } else if (kind === 'armor') {
    file = isTreasure ? 'robe' : 'armor';
  } else if (kind === 'accessory') {
    file = isTreasure ? 'scroll' : 'accessory';
  } else if (isTreasure) {
    file = 'treasure';
  }
  return (
    <img
      src={iconPath(file)}
      alt=""
      width={size}
      height={size}
      className="painted-icon"
      aria-hidden="true"
    />
  );
}

export function TacticIcon({
  category,
  size = 20,
}: {
  category: TacticCategory;
  size?: number;
}): ReactNode {
  const file =
    category === 'fire' || category === 'summon'
      ? 'fire'
      : category === 'water'
        ? 'water'
        : category === 'wind' || category === 'earth' || category === 'weather'
          ? 'wind'
          : category === 'heal' || category === 'buff'
            ? 'heal'
            : 'scroll';
  return (
    <img
      src={iconPath(file)}
      alt=""
      width={size}
      height={size}
      className="painted-icon"
      aria-hidden="true"
    />
  );
}

export function VolumeIcon({ muted, size = 14 }: { muted: boolean; size?: number }): ReactNode {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" fill="currentColor" fillOpacity="0.25" />
      {muted ? (
        <path d="M22 9l-6 6M16 9l6 6" />
      ) : (
        <>
          <path d="M15.5 8.5a5 5 0 0 1 0 7" />
          <path d="M18.5 5.5a9 9 0 0 1 0 13" />
        </>
      )}
    </svg>
  );
}
