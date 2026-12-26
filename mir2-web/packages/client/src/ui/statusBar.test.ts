import { describe, expect, it } from 'vitest';
import type { LibraryLoader } from '../assets/libLoader';
import { MAX_CHAT_HISTORY, StatusBar, VIEW_CHAT_LINES, wrapChatLine } from './statusBar';

const fakeLoader: LibraryLoader = {
  manifest: async () => ({ name: 'fake', frameCount: 0, chunkSize: 100, blend: 'normal', chunks: [] }),
  frame: async () => null,
} as unknown as LibraryLoader;

describe('StatusBar chat board (DrawScrn.pas:160-206)', () => {
  it('wraps lines exceeding 372px (~56 ASCII / 28 CJK units) with a leading space', () => {
    const exactAscii = 'a'.repeat(56);
    expect(wrapChatLine(exactAscii)).toEqual([exactAscii]);

    const overAscii = 'a'.repeat(60);
    expect(wrapChatLine(overAscii)).toEqual(['a'.repeat(56), ' aaaa']);

    const exactCjk = '中'.repeat(28);
    expect(wrapChatLine(exactCjk)).toEqual([exactCjk]);

    const overCjk = '中'.repeat(30);
    expect(wrapChatLine(overCjk)).toEqual(['中'.repeat(28), ' 中中']);
  });

  it('caps history at 200 lines, auto-scrolls when at bottom, preserves position when scrolled up, and supports fg/bg colors', () => {
    const bar = new StatusBar(fakeLoader);

    for (let i = 0; i < 205; i++) {
      bar.addChatLine(`line-${i}`);
    }
    expect(bar.chatLines().length).toBe(MAX_CHAT_HISTORY);
    expect(bar.chatLines()[0]).toBe('line-5');
    expect(bar.chatLines()[199]).toBe('line-204');
    expect(bar.scrollTop).toBe(MAX_CHAT_HISTORY - VIEW_CHAT_LINES);
    expect(bar.visibleChatLines()).toEqual([
      'line-197', 'line-198', 'line-199', 'line-200', 'line-201', 'line-202', 'line-203', 'line-204',
    ]);

    // Scroll up by 5 lines; adding a new line should keep the user's viewport rather than snapping to bottom
    bar.scrollBy(-5);
    expect(bar.scrollTop).toBe(187);
    expect(bar.visibleChatLines()[0]).toBe('line-192');

    bar.addChatLine('line-205', 0x000000, 0xffffff);
    // line-5 shifted out, so line-192 shifted from index 187 to 186
    expect(bar.scrollTop).toBe(186);
    expect(bar.visibleChatLines()[0]).toBe('line-192');

    // Scroll down past max clamps cleanly at bottom and shows colored row with backdrop
    bar.scrollBy(100);
    expect(bar.scrollTop).toBe(MAX_CHAT_HISTORY - VIEW_CHAT_LINES);
    expect(bar.visibleChatLines()[7]).toBe('line-205');
    expect([bar.rowTexts[7].text, bar.rowTexts[7].style.fill, bar.rowBgs[7].visible]).toEqual([
      'line-205',
      0x000000,
      true,
    ]);

    // Default addChatLine (no fg/bg) uses white text and no backdrop strip
    bar.addChatLine('plain');
    expect([bar.rowTexts[7].text, bar.rowTexts[7].style.fill, bar.rowBgs[7].visible]).toEqual([
      'plain',
      0xffffff,
      false,
    ]);

    // Scroll above 0 clamps to 0
    bar.scrollBy(-9999);
    expect(bar.scrollTop).toBe(0);
  });
});
