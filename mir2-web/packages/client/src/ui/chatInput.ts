// Bottom-bar chat input box TPlayScene.EdChat (MirClient/PlayScn.pas:268-281, 431-444; ClMain.pas:2302-2344):
// HTML <input id="chat-input"> over the 800x600 Overlay at (210, 576, w: 380, maxLength: 80) so IME works cleanly.
import type { Overlay } from './overlay';

export const CHAT_INPUT_RECT = { x: 210, y: 576, w: 380, maxLength: 80 } as const;

export interface ChatInputOptions {
  onSubmit?: (text: string) => void;
}

export class ChatInput {
  private readonly onSubmit?: (text: string) => void;
  private el: HTMLInputElement | null = null;
  private opened = false;
  private lastWhisper = '';

  constructor(
    private readonly overlay: Overlay | null,
    onSubmitOrOpts?: ((text: string) => void) | ChatInputOptions,
  ) {
    this.onSubmit = typeof onSubmitOrOpts === 'function' ? onSubmitOrOpts : onSubmitOrOpts?.onSubmit;
  }

  /** Opens and focuses the chat input, optionally prefilled (e.g. '', '@', '!', or whisperPrefill()). */
  open(prefill = ''): void {
    this.opened = true;
    if (!this.overlay) return;
    if (!this.el || (this.el as { isConnected?: boolean }).isConnected === false) {
      this.el = this.createInput(this.overlay);
    }
    this.el.style.display = 'block';
    this.el.value = prefill;
    this.el.focus?.();
    this.el.setSelectionRange?.(prefill.length, prefill.length);
  }

  /** Hides and clears the chat input without submitting. */
  close(): void {
    this.opened = false;
    if (!this.el) return;
    this.el.value = '';
    this.el.style.display = 'none';
    this.el.blur?.();
  }

  isOpen(): boolean {
    return this.opened;
  }

  /** Remembers the latest whisper target for '/' prefill (ClMain.pas:2333-2336). */
  recordWhisper(name: string): void {
    const trimmed = name.trim();
    if (trimmed !== '') this.lastWhisper = trimmed;
  }

  /** Prefill string when pressing '/' outside the input: '/<name> ' if a whisper target is remembered, else '/'. */
  whisperPrefill(): string {
    return this.lastWhisper !== '' ? `/${this.lastWhisper} ` : '/';
  }

  dispose(): void {
    this.close();
    this.el?.remove?.();
    this.el = null;
  }

  private createInput(overlay: Overlay): HTMLInputElement {
    const el = overlay.input('chat-input', CHAT_INPUT_RECT.x, CHAT_INPUT_RECT.y, CHAT_INPUT_RECT.w, {
      maxLength: CHAT_INPUT_RECT.maxLength,
    });
    Object.assign(el.style, {
      height: '16px',
      padding: '0 4px',
      fontSize: '12px',
      fontFamily: 'SimSun, monospace',
      color: '#fff',
      background: 'rgba(0, 0, 0, 0.8)',
      border: '1px solid #8a7350',
      outline: 'none',
      boxSizing: 'border-box',
    });
    el.addEventListener('keydown', (e: KeyboardEvent) => {
      if (e.isComposing || e.keyCode === 229) return;
      if (e.key === 'Enter') {
        e.preventDefault();
        e.stopPropagation();
        const value = el.value;
        this.close();
        this.onSubmit?.(value);
      } else if (e.key === 'Escape') {
        e.preventDefault();
        e.stopPropagation();
        this.close();
      }
    });
    return el;
  }
}
