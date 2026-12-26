// One library frame drawn at a position computed from its size (item icons, doll layers, window art). The frame
// loads on the first request; a newer request wins over an older one that loads later.
import { Container, Sprite, Text, type TextStyleOptions } from 'pixi.js';
import type { FrameTexture, LibraryLoader } from '../assets/libLoader';

export type Placement = (f: FrameTexture) => { x: number; y: number };

export class IconSprite {
  readonly sprite = new Sprite();
  private key = '';
  private seq = 0;

  constructor(private readonly loader: LibraryLoader, parent: Container) {
    this.sprite.visible = false;
    parent.addChild(this.sprite);
  }

  /** Shows frame `index` of `lib` (null hides). `place` gets the frame and returns the top-left. */
  show(lib: string, index: number | null, place: Placement, placeKey = ''): void {
    const key = index === null ? '' : `${lib}#${index}#${placeKey}`;
    if (key === this.key) return;
    this.key = key;
    const mine = ++this.seq;
    if (index === null) {
      this.sprite.visible = false;
      return;
    }
    void this.loader.frame(lib, index).then((f) => {
      if (mine !== this.seq || this.sprite.destroyed) return;
      if (!f) {
        this.sprite.visible = false;
        return;
      }
      const p = place(f);
      this.sprite.texture = f.texture;
      this.sprite.position.set(p.x, p.y);
      this.sprite.visible = true;
    }, () => {});
  }
}

/** Canvas text like the Delphi TextOut (Font 9 pt, transparent background). */
export const UI_FONT: TextStyleOptions = { fontFamily: 'SimSun, monospace', fontSize: 12, fill: 0xffffff };

export function uiText(parent: Container, color = 0xffffff, size = 12): Text {
  const t = new Text({ text: '', style: { ...UI_FONT, fontSize: size, fill: color } });
  parent.addChild(t);
  return t;
}

export function setText(t: Text, text: string, x: number, y: number, color?: number): void {
  if (t.text !== text) t.text = text;
  t.position.set(x, y);
  if (color !== undefined && t.style.fill !== color) t.style.fill = color;
}
