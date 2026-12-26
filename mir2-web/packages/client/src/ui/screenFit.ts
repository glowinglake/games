// The game is drawn at 800x600 (Delphi SCREENWIDTH x SCREENHEIGHT) and shown as large as the browser window allows,
// below the link bar, centred. Fractional scales are allowed; the canvas keeps image-rendering: pixelated.

export const GAME_WIDTH = 800;
export const GAME_HEIGHT = 600;
/** Smallest scale, so a tiny window still shows a usable game (the page scrolls then). */
export const MIN_SCALE = 0.5;
/** Cap HiDPI backing resolution so huge 5K displays do not allocate oversized framebuffers (up to 3200x2400). */
export const MAX_RENDER_RESOLUTION = 4;

/** The largest scale at which 800x600 fits a `winW` x `winH` window with `reservedTop` pixels used above it. */
export function fitScale(winW: number, winH: number, reservedTop: number): number {
  return Math.max(MIN_SCALE, Math.min(winW / GAME_WIDTH, (winH - reservedTop) / GAME_HEIGHT));
}

/**
 * Native PixiJS renderer resolution for an 800x600 logical stage shown at CSS `scale` on a `devicePixelRatio` screen.
 * Keeps backing pixels matched 1:1 to physical pixels (clamped to 1..MAX_RENDER_RESOLUTION) so sub-pixel motion and
 * text stay sharp while sprite textures keep `nearest` pixel-art sampling.
 */
export function renderResolution(scale: number, devicePixelRatio = 1): number {
  const dpr = Number.isFinite(devicePixelRatio) && devicePixelRatio > 0 ? devicePixelRatio : 1;
  return Math.min(MAX_RENDER_RESOLUTION, Math.max(1, scale * dpr));
}
