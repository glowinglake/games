// Grid of actors: one column per direction (0..7), one row per action.
// Each sprite is drawn at its origin + (offX, offY); a small cross marks the origin.
import { Graphics, Sprite, Text, type Application } from 'pixi.js';
import type { LibraryLoader } from '../assets/libLoader';
import { animationFrame, frameIndex, HA, HUMANFRAME, MA14, monsterLibrary, type ActionFrames } from '../actor/frames';

interface Row { label: string; lib: string; offset: number; action: ActionFrames }

// Monster appearance 20 = Skeleton, RaceImg 14 -> MA14 (GEEM2.db Monster table; Actor.pas:834).
// GetOffset(20) = race 2, pos 0 -> 0 * 360 = 0 (Actor.pas:1015-1060).
const MON_APPR = 20;
const ROWS: Row[] = [
  { label: 'hum dress 0 stand', lib: 'hum', offset: HUMANFRAME * 0, action: HA.stand },
  { label: 'hum dress 0 walk', lib: 'hum', offset: HUMANFRAME * 0, action: HA.walk },
  { label: 'hum dress 1 stand', lib: 'hum', offset: HUMANFRAME * 1, action: HA.stand },
  { label: `mon appr ${MON_APPR} stand`, lib: monsterLibrary(MON_APPR), offset: 0, action: MA14.stand },
  { label: `mon appr ${MON_APPR} walk`, lib: monsterLibrary(MON_APPR), offset: 0, action: MA14.walk },
];

const origin = (row: number, dir: number): { x: number; y: number } => ({ x: 110 + dir * 88, y: 100 + row * 110 });

export async function showActorView(app: Application, loader: LibraryLoader): Promise<void> {
  const cells: { sprite: Sprite; row: Row; r: number; dir: number }[] = [];
  const marks = new Graphics();
  ROWS.forEach((row, r) => {
    const label = new Text({ text: row.label, style: { fill: 0xffffff, fontSize: 11, fontFamily: 'monospace' } });
    label.x = 4;
    label.y = origin(r, 0).y + 6;
    app.stage.addChild(label);
    for (let dir = 0; dir < 8; dir++) {
      const sprite = new Sprite();
      app.stage.addChild(sprite);
      cells.push({ sprite, row, r, dir });
      const o = origin(r, dir);
      marks.moveTo(o.x - 3, o.y).lineTo(o.x + 3, o.y).moveTo(o.x, o.y - 3).lineTo(o.x, o.y + 3);
    }
  });
  app.stage.addChild(marks.stroke({ color: 0xff00ff, width: 1 }));

  let elapsed = 0;
  const update = (): Promise<void[]> =>
    Promise.all(cells.map(async ({ sprite, row, r, dir }) => {
      const ft = await loader.frame(row.lib, frameIndex(row.offset, row.action, dir, animationFrame(row.action, elapsed)));
      if (!ft) {
        sprite.visible = false;
        return;
      }
      const o = origin(r, dir);
      sprite.texture = ft.texture;
      sprite.x = o.x + ft.offX;
      sprite.y = o.y + ft.offY;
      sprite.visible = true;
    }));

  await update();
  app.ticker.add((ticker) => {
    elapsed += ticker.deltaMS;
    void update();
  });
}
