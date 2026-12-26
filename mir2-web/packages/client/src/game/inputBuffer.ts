// Short input buffer for spell hotkeys (not Delphi): when a player presses a skill key slightly before the current
// move or spell cooldown finishes, keep the last pressed skill for a short window and cast it on the first ready frame.
export const SPELL_BUFFER_MS = 180;

export class SpellInputBuffer {
  private pendingId: number | null = null;
  private expiresAt = 0;

  constructor(private readonly windowMs = SPELL_BUFFER_MS) {}

  /** Records `magicId` until `now + windowMs`, replacing any older buffered skill. */
  push(magicId: number, now: number): void {
    this.pendingId = magicId;
    this.expiresAt = now + this.windowMs;
  }

  /** Returns the buffered skill id if still within the window; clears and returns null once expired. */
  peek(now: number): number | null {
    if (this.pendingId === null) return null;
    if (now > this.expiresAt) {
      this.pendingId = null;
      return null;
    }
    return this.pendingId;
  }

  clear(): void {
    this.pendingId = null;
    this.expiresAt = 0;
  }
}
