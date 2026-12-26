// Entry. Default route (/): the game (login -> select -> play). M0 test views: ?view=lib|map|actor.
// The game view is 800x600; the canvas fills the browser window below the link bar (ui/screenFit.ts), centred, with
// pixelated CSS, and follows window resizes.
import { Application } from 'pixi.js';
import { LibraryLoader } from './assets/libLoader';
import { GameApp } from './game/gameApp';
import { LoginScene } from './scenes/loginScene';
import { Overlay } from './ui/overlay';
import { fitScale, renderResolution } from './ui/screenFit';
import { showActorView } from './viewer/actorView';
import { showLibBrowser } from './viewer/libBrowser';
import { showMapView } from './viewer/mapView';

export const SCREEN_WIDTH = 800;
export const SCREEN_HEIGHT = 600;

/** Playwright (M0 views) waits for this flag. */
function markReady(): void {
  (window as unknown as { __m0Ready: boolean }).__m0Ready = true;
}

async function main(): Promise<void> {
  const params = new URLSearchParams(location.search);
  const view = params.get('view');
  const bar = document.getElementById('bar')!;
  bar.innerHTML = '<a href="/">game</a> | <a href="?view=lib">library</a> | <a href="?view=map">map</a> | <a href="?view=actor">actor</a> &nbsp; <span id="controls"></span>';
  const controls = document.getElementById('controls')!;

  const computeFit = (): { scale: number; cssW: number; cssH: number; res: number } => {
    const scale = fitScale(window.innerWidth, window.innerHeight, bar.offsetHeight);
    // Whole CSS pixels, so a fractional scale never adds a 1 px scrollbar.
    const cssW = Math.floor(SCREEN_WIDTH * scale);
    const cssH = Math.floor(SCREEN_HEIGHT * scale);
    const res = renderResolution(cssW / SCREEN_WIDTH, window.devicePixelRatio || 1);
    return { scale, cssW, cssH, res };
  };

  const initial = computeFit();
  const app = new Application();
  await app.init({
    preference: 'webgl',
    width: SCREEN_WIDTH,
    height: SCREEN_HEIGHT,
    background: view === 'lib' ? '#303030' : '#000000',
    antialias: false,
    resolution: initial.res,
    roundPixels: false,
  });
  const stage = document.getElementById('stage')!;
  stage.appendChild(app.canvas);
  const overlay = view === null ? new Overlay(stage, 1) : null;
  const fit = (): void => {
    const { scale, cssW, cssH, res } = computeFit();
    if (Math.abs(res - app.renderer.resolution) > 1e-3) {
      app.renderer.resize(SCREEN_WIDTH, SCREEN_HEIGHT, res);
    }
    app.canvas.style.width = `${cssW}px`;
    app.canvas.style.height = `${cssH}px`;
    overlay?.setScale(scale);
  };
  fit();
  window.addEventListener('resize', fit);

  const loader = new LibraryLoader();
  if (overlay) {
    await new GameApp(app, loader, overlay).start((g) => new LoginScene(g));
  } else if (view === 'map') {
    const x = Number(params.get('x') ?? 289);
    const y = Number(params.get('y') ?? 618);
    controls.textContent = `map 0, centre (${x},${y}). Try ?view=map&x=327&y=272 for objects4.`;
    await showMapView(app, loader, { mapUrl: '/assets/maps/0.map', centerX: x, centerY: y });
  } else if (view === 'actor') {
    await showActorView(app, loader);
  } else {
    await showLibBrowser(app, loader, controls, params);
  }
  markReady();
}

main().catch((err: unknown) => {
  console.error(err);
  const pre = document.createElement('pre');
  pre.style.color = '#f66';
  pre.textContent = String(err);
  document.body.appendChild(pre);
});
