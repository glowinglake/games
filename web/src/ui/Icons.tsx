/**
 * Crisp inline SVG classical icons for equipment slots, weapons, weather, and HUD controls.
 */
import type { ReactNode } from 'react';

interface IconProps {
  size?: number;
  className?: string;
}

export function ItemKindIcon({
  kind,
  weaponType,
  size = 15,
}: {
  kind: string;
  weaponType?: string;
  size?: number;
}): ReactNode {
  if (kind === 'weapon') {
    if (weaponType === 'bow') {
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M5 19C13 17 17 13 19 5" />
          <path d="M5 19L19 5" strokeOpacity="0.45" />
          <path d="M9 15L19 5M15 5h4v4" />
        </svg>
      );
    }
    if (weaponType === 'fan') {
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M12 20L4 9a11 11 0 0 1 16 0l-8 11z" />
          <path d="M12 20V7" strokeOpacity="0.6" />
        </svg>
      );
    }
    if (weaponType === 'spear') {
      return (
        <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
          <path d="M4 20L17 7" />
          <path d="M15 5l5-1-1 5-4-4z" fill="currentColor" fillOpacity="0.3" />
        </svg>
      );
    }
    return (
      <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <path d="M19 4L9 14" />
        <path d="M6 12l6 6" />
        <path d="M5 19l3-3" />
        <path d="M19 4l-3 1-7 7 2 2 7-7 1-3z" fill="currentColor" fillOpacity="0.22" />
      </svg>
    );
  }
  if (kind === 'armor') {
    return (
      <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <path d="M12 3l7 3v5c0 4.6-3 8.3-7 10-4-1.7-7-5.4-7-10V6l7-3z" fill="currentColor" fillOpacity="0.16" />
      </svg>
    );
  }
  if (kind === 'accessory') {
    return (
      <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <polygon points="12 3 19 9 12 21 5 9 12 3" fill="currentColor" fillOpacity="0.18" />
      </svg>
    );
  }
  if (kind === 'promotion') {
    return (
      <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
        <rect x="6" y="12" width="12" height="8" rx="1" fill="currentColor" fillOpacity="0.2" />
        <path d="M9 12V8a3 3 0 0 1 6 0v4" />
      </svg>
    );
  }
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M9 3h6v4l3 5v7a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2v-7l3-5V3z" fill="currentColor" fillOpacity="0.16" />
    </svg>
  );
}

export function VolumeIcon({ muted, size = 14, className }: IconProps & { muted: boolean }): ReactNode {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className={className} aria-hidden="true">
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
