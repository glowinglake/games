import { describe, expect, it } from 'vitest';
import { isImeEnter, loginPasswordText, newPasswordText } from './introInput';

describe('intro input rules', () => {
  it('login password: ~ and quote become underscores', () => {
    expect(loginPasswordText("a~b'c d")).toBe('a_b_c d');
  });
  it('new-account password: ~, quote and space are dropped', () => {
    expect(newPasswordText("a~b'c d")).toBe('abcd');
  });
  it('detects IME Enter', () => {
    expect(isImeEnter({ isComposing: true })).toBe(true);
    expect(isImeEnter({ keyCode: 229 })).toBe(true);
    expect(isImeEnter({ isComposing: false, keyCode: 13 })).toBe(false);
  });
});
