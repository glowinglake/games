import { describe, expect, it } from 'vitest';
import { editShown, msgBoxButtons, msgBoxKey, msgBoxLines } from './msgBox';

const pos = (k: Parameters<typeof msgBoxButtons>[0]) => msgBoxButtons(k).map((b) => [b.result, b.frame, b.x, b.y, b.w, b.h]);

describe('msgBox', () => {
  it('ok alone sits at rel (324,126), screen (498,336)', () => {
    expect(pos('ok')).toEqual([['ok', 361, 498, 336, 80, 34]]);
  });
  it('yesNo: No at 324, Yes at 214 (relative)', () => {
    expect(pos('yesNo')).toEqual([['yes', 363, 388, 336, 80, 34], ['no', 367, 498, 336, 80, 34]]);
  });
  it('yesNoCancel: Cancel 324, No 214, Yes 104 (screen 498/388/278)', () => {
    expect(pos('yesNoCancel')).toEqual([
      ['yes', 363, 278, 336, 80, 34], ['no', 367, 388, 336, 80, 34], ['cancel', 365, 498, 336, 80, 34],
    ]);
  });
  it('okCancel: Cancel 324, Ok 214', () => {
    expect(pos('okCancel')).toEqual([['ok', 361, 388, 336, 80, 34], ['cancel', 365, 498, 336, 80, 34]]);
  });
  it('names are the e2e uiRect names', () => {
    expect(msgBoxButtons('yesNoCancel').map((b) => b.name)).toEqual(['msg-yes', 'msg-no', 'msg-cancel']);
    expect(msgBoxButtons('ok')[0].name).toBe('msg-ok');
  });
  it('pressed frame is frame + 1', () => {
    expect(msgBoxButtons('ok')[0].pressedFrame).toBe(362);
  });
  it('lines split on backslash and keep empty pieces', () => {
    expect(msgBoxLines('a\\\\b\\c')).toEqual(['a', '', 'b', 'c']);
    expect(msgBoxLines('one')).toEqual(['one']);
  });
  it('Enter and Escape follow facts 4.3', () => {
    expect(msgBoxKey('ok', 'Enter')).toBe('ok');
    expect(msgBoxKey('ok', 'Escape')).toBeNull();
    expect(msgBoxKey('yesNo', 'Enter')).toBeNull();
    expect(msgBoxKey('yesNo', 'Escape')).toBeNull();
    expect(msgBoxKey('yesNoCancel', 'Enter')).toBeNull();
    expect(msgBoxKey('yesNoCancel', 'Escape')).toBe('cancel');
    expect(msgBoxKey('okCancel', 'Enter')).toBeNull();
    expect(msgBoxKey('okCancel', 'Escape')).toBe('cancel');
  });
});

describe('editShown', () => {
  it('shows an edit only when its group is visible and no message box is open', () => {
    expect(editShown(true, false)).toBe(true);
    expect(editShown(true, true)).toBe(false);
    expect(editShown(false, false)).toBe(false);
  });
});
