// Floating damage and heal numbers in world coordinates (rendered in the unfiltered HiDPI world overlay).
import { Container, Text } from 'pixi.js';

export const FLOAT_LIFETIME_MS = 780;
export const FLOAT_RISE_PX = 30;
const MAX_FLOATING = 48;

export type FloatingKind = 'hit' | 'selfHit' | 'heal';

interface FloatingEntry {
  text: Text;
  startX: number;
  startY: number;
  driftX: number;
  startAt: number;
  lifetimeMs: number;
}

const COLORS: Record<FloatingKind, number> = {
  hit: 0xffe46b,
  selfHit: 0xff4d4d,
  heal: 0x5eff7a,
};

export class FloatingTextLayer {
  readonly container = new Container();
  private readonly entries: FloatingEntry[] = [];
  private seq = 0;

  spawn(amount: number, worldX: number, worldY: number, kind: FloatingKind, now: number): void {
    if (amount <= 0) return;
    while (this.entries.length >= MAX_FLOATING) {
      const oldest = this.entries.shift()!;
      oldest.text.destroy();
    }
    const label = kind === 'heal' ? `+${amount}` : `-${amount}`;
    const text = new Text({
      text: label,
      style: {
        fontFamily: 'SimSun, monospace',
        fontSize: kind === 'hit' ? 13 : 12,
        fontWeight: 'bold',
        fill: COLORS[kind],
        stroke: { color: 0x000000, width: 2.5 },
      },
    });
    text.anchor.set(0.5, 1);
    // Slight alternating horizontal spread so rapid multi-hits stay readable.
    const spread = ((this.seq++ % 5) - 2) * 5;
    const entry: FloatingEntry = {
      text,
      startX: worldX + 24 + spread,
      startY: worldY - 46,
      driftX: spread * 0.4,
      startAt: now,
      lifetimeMs: FLOAT_LIFETIME_MS,
    };
    text.position.set(entry.startX, entry.startY);
    this.container.addChild(text);
    this.entries.push(entry);
  }

  update(now: number): void {
    for (let i = this.entries.length - 1; i >= 0; i--) {
      const e = this.entries[i];
      const t = (now - e.startAt) / e.lifetimeMs;
      if (t >= 1) {
        e.text.destroy();
        this.entries.splice(i, 1);
        continue;
      }
      const clamped = Math.max(0, t);
      // Ease-out upward float + subtle initial pop scale + smooth fade on the last 40%.
      const easeOut = 1 - (1 - clamped) * (1 - clamped);
      e.text.position.set(e.startX + e.driftX * easeOut, e.startY - FLOAT_RISE_PX * easeOut);
      const pop = clamped < 0.14 ? 1 + (0.14 - clamped) * 2.0 : 1;
      e.text.scale.set(pop);
      e.text.alpha = clamped > 0.6 ? Math.max(0, 1 - (clamped - 0.6) / 0.4) : 1;
    }
  }

  get count(): number {
    return this.entries.length;
  }

  clear(): void {
    for (const e of this.entries) e.text.destroy();
    this.entries.length = 0;
  }
}
