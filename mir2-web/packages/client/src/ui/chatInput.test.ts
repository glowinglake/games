import { describe, expect, it } from 'vitest';
import { CHAT_INPUT_RECT, ChatInput } from './chatInput';
import type { Overlay } from './overlay';

interface FakeInputElement {
  id: string;
  x: number;
  y: number;
  w: number;
  maxLength?: number;
  value: string;
  style: Record<string, string>;
  focused: boolean;
  selection: [number, number] | null;
  listeners: Map<string, ((e: Partial<KeyboardEvent>) => void)[]>;
  focus(): void;
  blur(): void;
  setSelectionRange(start: number, end: number): void;
  addEventListener(type: string, fn: (e: Partial<KeyboardEvent>) => void): void;
  dispatchKey(event: Partial<KeyboardEvent>): { prevented: boolean; stopped: boolean };
  remove(): void;
}

function makeFakeOverlay() {
  const created: FakeInputElement[] = [];
  const overlay = {
    input(id: string, x: number, y: number, w: number, opts: { maxLength?: number } = {}) {
      const listeners = new Map<string, ((e: Partial<KeyboardEvent>) => void)[]>();
      const el: FakeInputElement = {
        id,
        x,
        y,
        w,
        maxLength: opts.maxLength,
        value: '',
        style: {},
        focused: false,
        selection: null,
        listeners,
        focus() {
          el.focused = true;
        },
        blur() {
          el.focused = false;
        },
        setSelectionRange(start: number, end: number) {
          el.selection = [start, end];
        },
        addEventListener(type: string, fn: (e: Partial<KeyboardEvent>) => void) {
          const list = listeners.get(type) ?? [];
          list.push(fn);
          listeners.set(type, list);
        },
        dispatchKey(event: Partial<KeyboardEvent>) {
          let prevented = false;
          let stopped = false;
          const payload: Partial<KeyboardEvent> = {
            ...event,
            preventDefault: () => {
              prevented = true;
            },
            stopPropagation: () => {
              stopped = true;
            },
          };
          for (const fn of listeners.get('keydown') ?? []) fn(payload);
          return { prevented, stopped };
        },
        remove() {},
      };
      created.push(el);
      return el as unknown as HTMLInputElement;
    },
  } as unknown as Overlay;
  return { overlay, created };
}

describe('ChatInput (PlayScn.pas:268-281, 431-444)', () => {
  it('opens in Overlay at (210, 576, 380) with maxLength 80, submits on Enter, and cancels on Escape', () => {
    const { overlay, created } = makeFakeOverlay();
    const submitted: string[] = [];
    const chat = new ChatInput(overlay, (val) => submitted.push(val));

    expect(chat.isOpen()).toBe(false);
    expect(created.length).toBe(0);

    chat.open('@');
    expect(chat.isOpen()).toBe(true);
    expect(created.length).toBe(1);
    const el = created[0];
    expect([el.id, el.x, el.y, el.w, el.maxLength, el.value, el.style.display, el.focused]).toEqual([
      'chat-input',
      CHAT_INPUT_RECT.x,
      CHAT_INPUT_RECT.y,
      CHAT_INPUT_RECT.w,
      80,
      '@',
      'block',
      true,
    ]);
    expect(el.selection).toEqual([1, 1]);

    // IME composing Enter does not submit
    el.value = 'nihao';
    el.dispatchKey({ key: 'Enter', isComposing: true });
    expect([chat.isOpen(), submitted]).toEqual([true, []]);

    // Real Enter submits and hides input
    el.value = '!你好世界';
    const enterRes = el.dispatchKey({ key: 'Enter', isComposing: false });
    expect(enterRes).toEqual({ prevented: true, stopped: true });
    expect([chat.isOpen(), el.style.display, el.value, submitted]).toEqual([false, 'none', '', ['!你好世界']]);

    // Re-open reuses the same input element; Escape closes without submitting
    chat.open('draft');
    expect(created.length).toBe(1);
    const escRes = el.dispatchKey({ key: 'Escape' });
    expect(escRes).toEqual({ prevented: true, stopped: true });
    expect([chat.isOpen(), el.style.display, el.value, submitted.length]).toEqual([false, 'none', '', 1]);
  });

  it('tracks whisper target and works cleanly in headless mode without DOM', () => {
    const chat = new ChatInput(null);
    expect(chat.whisperPrefill()).toBe('/');
    chat.recordWhisper('  张三  ');
    expect(chat.whisperPrefill()).toBe('/张三 ');
    chat.recordWhisper('   '); // blank ignored
    expect(chat.whisperPrefill()).toBe('/张三 ');

    chat.open('/');
    expect(chat.isOpen()).toBe(true);
    chat.close();
    expect(chat.isOpen()).toBe(false);
  });
});
