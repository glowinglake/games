// Library browser: pick a library and a frame. Draws the frame at (400,300) + (offX,offY)
// with a magenta cross at (400,300), or at (0,0) when "top-left" is on (UI frames).
// URL: ?view=lib&lib=prguse&frame=1&anchor=tl
import { Container, Graphics, Sprite, type Application } from 'pixi.js';
import { CLIENT_LIBRARIES } from '@mir2/shared/assets/clientLibraries';
import type { LibraryLoader } from '../assets/libLoader';

export async function showLibBrowser(
  app: Application, loader: LibraryLoader, controls: HTMLElement, params: URLSearchParams,
): Promise<void> {
  const state = {
    lib: params.get('lib') ?? 'prguse',
    frame: Number(params.get('frame') ?? 0),
    topLeft: params.get('anchor') === 'tl',
  };
  controls.innerHTML = `
    <select id="lib">${CLIENT_LIBRARIES.map((l) => `<option${l === state.lib ? ' selected' : ''}>${l}</option>`).join('')}</select>
    <button data-step="-100">-100</button><button data-step="-10">-10</button><button data-step="-1">-1</button>
    <input id="frame" type="number" min="0" style="width:6em" value="${state.frame}">
    <button data-step="1">+1</button><button data-step="10">+10</button><button data-step="100">+100</button>
    <label><input id="tl" type="checkbox"${state.topLeft ? ' checked' : ''}> top-left</label>
    <span id="info"></span>`;
  const libSelect = controls.querySelector<HTMLSelectElement>('#lib')!;
  const frameInput = controls.querySelector<HTMLInputElement>('#frame')!;
  const topLeftBox = controls.querySelector<HTMLInputElement>('#tl')!;
  const info = controls.querySelector<HTMLSpanElement>('#info')!;

  const layer = new Container();
  app.stage.addChild(layer);
  let seq = 0;

  const render = async (): Promise<void> => {
    const mine = ++seq;
    const m = await loader.manifest(state.lib);
    state.frame = Math.min(Math.max(0, Math.trunc(state.frame) || 0), m.frameCount - 1);
    const ft = await loader.frame(state.lib, state.frame);
    if (mine !== seq) return; // a newer request is running
    frameInput.value = String(state.frame);
    for (const child of layer.removeChildren()) child.destroy();
    if (ft) {
      const s = new Sprite(ft.texture);
      s.x = state.topLeft ? 0 : 400 + ft.offX;
      s.y = state.topLeft ? 0 : 300 + ft.offY;
      layer.addChild(s);
    }
    if (!state.topLeft) {
      layer.addChild(new Graphics().moveTo(390, 300).lineTo(410, 300).moveTo(400, 290).lineTo(400, 310).stroke({ color: 0xff00ff, width: 1 }));
    }
    info.textContent = `${state.lib} #${state.frame}/${m.frameCount - 1}  ` +
      (ft ? `${ft.width}x${ft.height} off(${ft.offX},${ft.offY})` : 'empty');
    history.replaceState(null, '', `?view=lib&lib=${state.lib}&frame=${state.frame}${state.topLeft ? '&anchor=tl' : ''}`);
  };

  libSelect.addEventListener('change', () => { state.lib = libSelect.value; state.frame = 0; void render(); });
  frameInput.addEventListener('change', () => { state.frame = Number(frameInput.value); void render(); });
  topLeftBox.addEventListener('change', () => { state.topLeft = topLeftBox.checked; void render(); });
  for (const b of controls.querySelectorAll<HTMLButtonElement>('button[data-step]')) {
    b.addEventListener('click', () => { state.frame += Number(b.dataset.step); void render(); });
  }
  window.addEventListener('keydown', (e) => {
    if (e.target instanceof HTMLInputElement) return;
    if (e.key === 'ArrowRight') { state.frame += 1; void render(); }
    if (e.key === 'ArrowLeft') { state.frame -= 1; void render(); }
  });

  await render();
}
