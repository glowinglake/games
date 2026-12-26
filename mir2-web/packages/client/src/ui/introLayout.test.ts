import { describe, expect, it } from 'vitest';
import { type IntroButton, CREATE, LOGIN, MSGBOX, NEW_ACCOUNT, SELECT, createNameEditRect, screenRect } from './introLayout';

const btn = (list: readonly IntroButton[], n: string) => list.find((b) => b.name === n)!;

describe('introLayout', () => {
  it('login panel, buttons and edits match facts section 1', () => {
    expect(LOGIN.panel).toEqual({ frame: 60, x: 252, y: 173, w: 296, h: 254 });
    expect(LOGIN.buttons.map((b) => [b.name, b.frame, b.x, b.y, b.w, b.h])).toEqual([
      ['login-new', 61, 25, 207, 100, 32],
      ['login-ok', 62, 169, 163, 76, 33],
      ['login-chgpw', 53, 130, 207, 128, 33],
      ['login-close', 64, 252, 28, 16, 23],
    ]);
    expect(LOGIN.edits.map((e) => [e.name, e.x, e.y, e.w, e.h, e.maxLength, !!e.password])).toEqual([
      ['login-account', 350, 258, 112, 16, 14, false],
      ['login-password', 350, 290, 112, 16, 10, true],
    ]);
    expect(LOGIN.background).toEqual({ lib: 'chrsel', frame: 22 });
  });
  it('screenRect adds the panel position (facts 1.2 screen column)', () => {
    expect(screenRect(LOGIN.panel, btn(LOGIN.buttons, 'login-new'))).toMatchObject({ x: 277, y: 380 });
    expect(screenRect(LOGIN.panel, btn(LOGIN.buttons, 'login-close'))).toMatchObject({ x: 504, y: 201 });
  });
  it('new account matches facts 1.5', () => {
    expect(NEW_ACCOUNT.panel).toEqual({ frame: 63, x: 80, y: 63, w: 640, h: 473 });
    const ok = screenRect(NEW_ACCOUNT.panel, btn(NEW_ACCOUNT.buttons, 'newacc-ok'));
    expect([ok.x, ok.y]).toEqual([238, 479]);
    const cancel = screenRect(NEW_ACCOUNT.panel, btn(NEW_ACCOUNT.buttons, 'newacc-cancel'));
    expect([cancel.x, cancel.y]).toEqual([526, 482]);
    expect(btn(NEW_ACCOUNT.buttons, 'newacc-cancel')).toMatchObject({ frame: 52, w: 96, h: 33 });
    expect(NEW_ACCOUNT.edits.map((e) => [e.name, e.x, e.y, e.w, e.h, e.maxLength, !!e.password])).toEqual([
      ['newacc-account', 241, 180, 116, 16, 10, false],
      ['newacc-password', 241, 201, 116, 16, 10, true],
      ['newacc-confirm', 242, 222, 116, 16, 10, true],
    ]);
  });
  it('select buttons match facts 2.2 (panel at 0,0 so panel-relative == screen)', () => {
    expect(SELECT.panel).toEqual({ frame: 65, x: 0, y: 0, w: 800, h: 600 });
    const b = Object.fromEntries(SELECT.buttons.map((x) => [x.name, [x.frame, x.x, x.y, x.w, x.h]]));
    expect(b['chr-select-0']).toEqual([66, 133, 453, 76, 33]);
    expect(b['chr-select-1']).toEqual([67, 685, 454, 76, 33]);
    expect(b['chr-start']).toEqual([68, 385, 456, 44, 21]);
    expect(b['chr-new']).toEqual([69, 348, 486, 120, 21]);
    expect(b['chr-delete']).toEqual([70, 347, 506, 120, 21]);
    expect(b['chr-exit']).toEqual([72, 379, 547, 56, 20]);
  });
  it('select text positions match facts 2.5', () => {
    expect(SELECT.text.name).toEqual([{ x: 117, y: 493 }, { x: 671, y: 495 }]);
    expect(SELECT.text.level).toEqual([{ x: 117, y: 522 }, { x: 671, y: 524 }]);
    expect(SELECT.text.job).toEqual([{ x: 117, y: 552 }, { x: 671, y: 554 }]);
    expect(SELECT.text.server).toEqual({ centerX: 400, y: 7 });
    expect(SELECT.text.jobNames).toEqual(['战士', '魔法师', '道士']);
  });
  it('create panel moves with the slot (facts 3.1)', () => {
    expect(CREATE.panel).toMatchObject({ frame: 73, w: 300, h: 417 });
    expect(CREATE.panelPos).toEqual([{ x: 420, y: 15 }, { x: 70, y: 15 }]);
  });
  it('create buttons match facts 3.2', () => {
    const b = Object.fromEntries(CREATE.buttons.map((x) => [x.name, x]));
    expect(b['chr-job-0']).toMatchObject({ frame: 74, selectedFrame: 55, x: 48, y: 157, w: 44, h: 36 });
    expect(b['chr-job-1']).toMatchObject({ frame: 75, selectedFrame: 56, x: 93, y: 157 });
    expect(b['chr-job-2']).toMatchObject({ frame: 76, selectedFrame: 57, x: 138, y: 157 });
    expect(b['chr-sex-0']).toMatchObject({ frame: 77, selectedFrame: 58, x: 93, y: 231, w: 44, h: 35 });
    expect(b['chr-sex-1']).toMatchObject({ frame: 78, selectedFrame: 59, x: 138, y: 231 });
    expect(b['chr-create-ok']).toMatchObject({ frame: 62, x: 101, y: 359, w: 76, h: 33 });
    expect(b['chr-create-close']).toMatchObject({ frame: 64, x: 247, y: 30, w: 16, h: 23 });
    const slot0 = screenRect(CREATE.panelPos[0], b['chr-job-0']);
    const slot1 = screenRect(CREATE.panelPos[1], b['chr-create-close']);
    expect([slot0.x, slot0.y]).toEqual([468, 172]);
    expect([slot1.x, slot1.y]).toEqual([317, 45]);
  });
  it('create name edit (facts 3.3)', () => {
    expect(createNameEditRect(0)).toEqual({ x: 491, y: 122, w: 137, h: 16 });
    expect(createNameEditRect(1)).toEqual({ x: 141, y: 122, w: 137, h: 16 });
    expect(CREATE.nameEdit).toMatchObject({ name: 'chr-name', maxLength: 14 });
  });
  it('message box panel and buttons (facts 4.2)', () => {
    expect(MSGBOX.panel).toEqual({ frame: 360, x: 174, y: 210, w: 452, h: 179 });
    expect(MSGBOX.button).toEqual({ w: 80, h: 34 });
    expect(MSGBOX.frames).toEqual({ ok: 361, yes: 363, cancel: 365, no: 367 });
    expect(MSGBOX.text).toEqual({ x: 39, y: 38, pitch: 14 });
    expect([MSGBOX.firstX, MSGBOX.y, MSGBOX.step]).toEqual([324, 126, 110]);
  });
});
