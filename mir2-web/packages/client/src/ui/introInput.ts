// Pure input rules of the intro edit boxes (IntroScn.pas), kept free of Pixi so vitest can test them.

/** Login password box: `~` and `'` become `_` (IntroScn.pas:596). */
export function loginPasswordText(s: string): string {
  return s.replace(/[~']/g, '_');
}

/** New-account password box: space, `~` and `'` are dropped (Key := #0, IntroScn.pas:694-695). The confirm box is not filtered. */
export function newPasswordText(s: string): string {
  return s.replace(/[ ~']/g, '');
}

/** Enter during IME composition confirms the candidate and must not act as Enter (as chatInput.ts does). */
export function isImeEnter(e: { isComposing?: boolean; keyCode?: number }): boolean {
  return e.isComposing === true || e.keyCode === 229;
}
