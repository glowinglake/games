// Message box model (FState.pas DMessageDlg 2022-2234, DMsgDlgKeyDown 2244-2264; M7 facts section 4). Pure layout and
// key rules; the scene draws panel 360 and the buttons and blocks other input while the box is open (facts 4.3).
import { MSGBOX } from './introLayout';

export type MsgButtons = 'ok' | 'yesNo' | 'yesNoCancel' | 'okCancel';
export type MsgResult = 'ok' | 'yes' | 'no' | 'cancel';
/** Screen rectangle; `name` is the e2e uiRect name (msg-ok, msg-yes, msg-no, msg-cancel); `frame` is the normal art, `pressedFrame` (= frame + 1) is drawn while the button is down. */
export interface MsgButton { name: string; result: MsgResult; frame: number; pressedFrame: number; x: number; y: number; w: number; h: number }

/** Buttons shown for each kind, in Delphi placement order (right to left): Cancel, No, Yes, Ok. */
const SETS: Record<MsgButtons, readonly MsgResult[]> = {
  ok: ['ok'],
  yesNo: ['no', 'yes'],
  yesNoCancel: ['cancel', 'no', 'yes'],
  okCancel: ['cancel', 'ok'],
};

/** Screen rectangles of the buttons, ordered left to right. Cancel at rel (324,126), then 110 px to the left each. */
export function msgBoxButtons(kind: MsgButtons): MsgButton[] {
  const { panel, button, frames, firstX, y, step } = MSGBOX;
  return SETS[kind]
    .map((result, i) => ({
      name: `msg-${result}`,
      result,
      frame: frames[result],
      pressedFrame: frames[result] + 1,
      x: panel.x + firstX - step * i,
      y: panel.y + y,
      w: button.w,
      h: button.h,
    }))
    .reverse();
}

/** Text lines: split on '\\' (facts 4.2). Empty pieces are kept: they print nothing but still advance one 14 px line. */
export function msgBoxLines(text: string): string[] {
  return text.split('\\');
}

/** Enter / Escape result (facts 4.3). Enter: only when Ok (or only Yes) is the sole button. Escape: only when Cancel is shown. */
export function msgBoxKey(kind: MsgButtons, key: 'Enter' | 'Escape'): MsgResult | null {
  const set = SETS[kind];
  if (key === 'Enter') return set.length === 1 ? set[0] : null;
  return set.includes('cancel') ? 'cancel' : null;
}

/** The Delphi edit look is CSS (`.mir-edit`); a hidden group or an open message box hides the edit (facts 4.3). */
export function editShown(groupVisible: boolean, modalOpen: boolean): boolean {
  return groupVisible && !modalOpen;
}
