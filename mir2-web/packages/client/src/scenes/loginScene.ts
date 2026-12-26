// Login scene on the canvas (IntroScn.pas, FState.pas DLogIn / DNewAccount; M7 facts sections 1 and 5): background
// ChrSel[22], panel Prguse[60], the account and password edits on the Delphi edit rects, and the new-account panel
// Prguse[63]. Normal button art is part of the panels; the button frames show while pressed.
// "Log in" sends CM_IDPASSWORD (ClMain.pas:3395-3403), "OK" on the new-account panel sends CM_ADDNEWUSER
// (ClMain.pas:3406-3413). After SM_PASSOK_SELECTSERVER the client asks for the character list (no server list).
import { isValidAccountName, isValidPassword } from '@mir2/shared/game/rules';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import {
  CM_ADDNEWUSER, CM_IDPASSWORD, CM_QUERYCHR, SM_NEWID_FAIL, SM_NEWID_SUCCESS, SM_PASSOK_SELECTSERVER, SM_PASSWD_FAIL,
  SM_QUERYCHR,
} from '@mir2/shared/protocol/idents';
import { decodeCharList, encodeCredentials } from '@mir2/shared/protocol/messages';
import type { DebugRect, GameApp, Scene } from '../game/gameApp';
import { LOGIN, NEW_ACCOUNT } from '../ui/introLayout';
import { isImeEnter, loginPasswordText, newPasswordText } from '../ui/introInput';
import { IntroUi, type IntroGroup } from '../ui/introUi';
import { SelectScene } from './selectScene';

/** ClMain.pas:4245-4260: texts for SM_PASSWD_FAIL codes. `\` starts a new line in the message box (facts 4.2). */
const PASSWD_FAIL_TEXT: Record<number, string> = {
  0: 'This account does not exist.',
  [-1]: 'The password is wrong.',
  [-2]: 'Too many wrong passwords.\\Wait one minute and try again.',
  [-3]: 'This account was in the game.\\That session is closed now. Log in again.',
};
/** IntroScn.pas:626, 703: Delphi CLIENT-only rules (the server accepts 1 to 10 characters). Delphi needs an account of 3+ and a password of 4+ characters for a new account. */
const MIN_NEW_ACCOUNT = 3;
const MIN_NEW_PASSWORD = 4;

export class LoginScene implements Scene {
  readonly name = 'login';
  private intro!: IntroUi;
  private loginGroup!: IntroGroup;
  private newGroup!: IntroGroup;
  private account!: HTMLInputElement;
  private password!: HTMLInputElement;
  private newAccount!: HTMLInputElement;
  private newPassword!: HTMLInputElement;
  private newConfirm!: HTMLInputElement;
  /** A request is out and unanswered (Delphi hides the edits after sending, IntroScn.pas:604-607). */
  private busy = false;

  constructor(private readonly app: GameApp) {}

  async enter(): Promise<void> {
    const ui = (this.intro = new IntroUi(this.app));
    ui.panel(LOGIN.background.frame, 0, 0, ui.root, LOGIN.background.lib);

    this.loginGroup = ui.group('login', LOGIN.panel);
    ui.panel(LOGIN.panel.frame, LOGIN.panel.x, LOGIN.panel.y, this.loginGroup);
    const [bNew, bOk, bChg, bClose] = LOGIN.buttons;
    ui.button(bNew, () => this.showNew(true), this.loginGroup);
    ui.button(bOk, () => this.login(), this.loginGroup);
    ui.button(bChg, () => void ui.message('Change password is not available.'), this.loginGroup);
    ui.button(bClose, () => void ui.message('Close the browser tab to quit.'), this.loginGroup);
    this.account = ui.edit(LOGIN.edits[0], this.loginGroup);
    this.password = ui.edit(LOGIN.edits[1], this.loginGroup);
    this.filter(this.password, loginPasswordText);
    this.account.addEventListener('keydown', (e) => {
      // IntroScn.pas:583-592: Enter moves to the password when the account is not empty.
      if (e.key === 'Enter' && !isImeEnter(e) && this.account.value !== '') {
        e.preventDefault();
        this.password.focus();
      }
    });
    this.password.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !isImeEnter(e)) {
        e.preventDefault();
        this.login();
      }
    });

    this.newGroup = ui.group('newacc', NEW_ACCOUNT.panel);
    ui.panel(NEW_ACCOUNT.panel.frame, NEW_ACCOUNT.panel.x, NEW_ACCOUNT.panel.y, this.newGroup);
    const [nOk, nCancel, nClose] = NEW_ACCOUNT.buttons;
    ui.button(nOk, () => this.createAccount(), this.newGroup);
    ui.button(nCancel, () => this.showNew(false), this.newGroup);
    ui.button(nClose, () => this.showNew(false), this.newGroup);
    this.newAccount = ui.edit(NEW_ACCOUNT.edits[0], this.newGroup);
    this.newPassword = ui.edit(NEW_ACCOUNT.edits[1], this.newGroup);
    this.newConfirm = ui.edit(NEW_ACCOUNT.edits[2], this.newGroup);
    this.filter(this.newPassword, newPasswordText);
    // IntroScn.pas:743-745: Enter goes account -> password -> confirm; Enter in the last box is OK.
    this.enterTo(this.newAccount, () => this.newPassword.focus());
    this.enterTo(this.newPassword, () => this.newConfirm.focus());
    this.enterTo(this.newConfirm, () => this.createAccount());
    this.newGroup.visible = false;

    ui.bindInput();
    await ui.ready();
    this.account.focus();
  }

  leave(): void {
    this.intro.destroy();
  }

  debugUiRect(name: string): DebugRect | null {
    return this.intro.rect(name);
  }

  debugMsgBox(): string | null {
    return this.intro.messageText();
  }

  handle(m: GameMessage): void {
    switch (m.ident) {
      case SM_NEWID_SUCCESS: {
        this.busy = false;
        const name = this.newAccount.value.trim().toLowerCase();
        this.newPassword.value = '';
        this.newConfirm.value = '';
        this.showNew(false);
        this.account.value = name;
        this.password.value = '';
        void this.intro.message('Account created. Log in now.').then(() => this.password.focus());
        return;
      }
      case SM_NEWID_FAIL:
        this.busy = false;
        void this.intro
          .message(m.recog === 0 ? 'This account name is already used.' : 'The account name or password is not valid.')
          .then(() => this.newAccount.focus());
        return;
      case SM_PASSWD_FAIL:
        this.busy = false;
        // IntroScn.pas:613-619: after a wrong password the boxes come back and the account box has the focus.
        void this.intro.message(PASSWD_FAIL_TEXT[m.recog] ?? `Cannot log in (code ${m.recog}).`).then(() => this.account.focus());
        return;
      case SM_PASSOK_SELECTSERVER:
        this.app.send(makeMessage(CM_QUERYCHR));
        return;
      case SM_QUERYCHR:
        void this.app.switchTo(new SelectScene(this.app, decodeCharList(m.body)));
        return;
      default:
        return;
    }
  }

  private showNew(show: boolean): void {
    this.newGroup.visible = show;
    this.loginGroup.visible = !show;
    (show ? this.newAccount : this.account).focus();
  }

  /** Rewrites the box text through `fn` on every input (login: IntroScn.pas:596; new account: 694-695). */
  private filter(el: HTMLInputElement, fn: (s: string) => string): void {
    el.addEventListener('input', () => {
      const v = fn(el.value);
      if (v !== el.value) el.value = v;
    });
  }

  private enterTo(el: HTMLInputElement, next: () => void): void {
    el.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' || isImeEnter(e)) return;
      e.preventDefault();
      next();
    });
  }

  private login(): void {
    if (this.busy) return;
    const account = this.account.value.trim().toLowerCase(); // IntroScn.pas:586
    const password = this.password.value;
    if (!isValidAccountName(account)) {
      void this.intro.message('Account: 1 to 10 letters or digits.').then(() => this.account.focus());
      return;
    }
    if (!isValidPassword(password)) {
      void this.intro.message('Password: 1 to 10 characters, no spaces.').then(() => this.password.focus());
      return;
    }
    this.app.send(makeMessage(CM_IDPASSWORD, {}, encodeCredentials({ account, password })));
    this.busy = true;
  }

  private createAccount(): void {
    if (this.busy) return;
    const account = this.newAccount.value.trim().toLowerCase(); // IntroScn.pas:1111
    const password = this.newPassword.value;
    if (!isValidAccountName(account) || account.length < MIN_NEW_ACCOUNT) {
      void this.intro.message(`Account: ${MIN_NEW_ACCOUNT} to 10 letters or digits.`).then(() => this.newAccount.focus());
      return;
    }
    if (!isValidPassword(password) || password.length < MIN_NEW_PASSWORD) {
      void this.intro.message(`Password: ${MIN_NEW_PASSWORD} to 10 characters, no spaces.`).then(() => this.newPassword.focus());
      return;
    }
    if (this.newConfirm.value !== password) {
      void this.intro.message('The two passwords are not the same.').then(() => this.newConfirm.focus());
      return;
    }
    this.app.send(makeMessage(CM_ADDNEWUSER, {}, encodeCredentials({ account, password })));
    this.busy = true;
  }
}
