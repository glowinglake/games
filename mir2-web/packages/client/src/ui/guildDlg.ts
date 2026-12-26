// Guild management window DGuildDlg (MirClient/FState.pas:1585-1636 layout, 6436-6725 open/tabs/paint).
// Prguse[180] (628x453) at (0, 0), Home/List/Chat tabs + Chief-only management buttons + 25 visible scroll rows.
import { Container, Sprite, type Text } from 'pixi.js';
import type { GuildHomeBody, GuildRankEntry } from '@mir2/shared/protocol/bodies';
import type { LibraryLoader } from '../assets/libLoader';
import { IconSprite, setText, uiText } from './iconSprite';
import {
  GUILD_ADD_MEM, GUILD_ALLY, GUILD_BG, GUILD_BREAK_ALLY, GUILD_CHAT, GUILD_CLOSE, GUILD_DEL_MEM, GUILD_DOWN,
  GUILD_EDIT_GRADE, GUILD_EDIT_NOTICE, GUILD_HOME, GUILD_LIST, GUILD_TEXT, GUILD_TITLE_POS, GUILD_UP, GUILD_WAR,
  GUILD_WINDOW, PRGUSE,
} from './uiLayout';
import { Button, Control } from './widgets';

export type GuildTab = 'home' | 'members' | 'chat';

export interface GuildHandlers {
  onHome?: () => void;
  onMemberList?: () => void;
  onAddMember?: () => void;
  onDeleteMember?: () => void;
  onEditNotice?: (notices: readonly string[]) => void;
  onEditGrade?: (ranks: readonly GuildRankEntry[]) => void;
  onAlly?: () => void;
  onBreakAlly?: () => void;
  onWar?: () => void;
  onClose?: () => void;
}

export interface DebugGuildState {
  open: boolean;
  guildName: string;
  isMaster: boolean;
  tab: GuildTab;
  notices: string[];
  warGuilds: string[];
  allyGuilds: string[];
  ranks: GuildRankEntry[];
  lines: string[];
}

interface GuildLine {
  text: string;
  color: number;
}

interface DualButtonSprites {
  button: Button;
  up: Sprite | null;
  down: Sprite;
}

const WHITE = 0xffffff;
const SILVER = 0xc0c0c0;
const GREEN_CHAT = 0x008000;
const MAX_CHAT_LINES = 500;
const SCROLL_STEP = 3;

function formatGuildListColumns(items: readonly string[]): string[] {
  const rows: string[] = [];
  let line = '';
  for (const item of items) {
    if (line.length > 64) {
      rows.push(line);
      line = '';
    }
    line += item.padEnd(18, ' ');
  }
  if (line !== '') rows.push(line);
  return rows;
}

export class GuildDlg {
  readonly view = new Container();
  readonly control = new Control('guild', GUILD_WINDOW.x, GUILD_WINDOW.y, GUILD_WINDOW.w, GUILD_WINDOW.h);
  readonly closeButton: Button;
  readonly homeButton: Button;
  readonly listButton: Button;
  readonly chatButton: Button;
  readonly addMemberButton: Button;
  readonly delMemberButton: Button;
  readonly editNoticeButton: Button;
  readonly editGradeButton: Button;
  readonly allyButton: Button;
  readonly breakAllyButton: Button;
  readonly warButton: Button;
  readonly upButton: Button;
  readonly downButton: Button;

  guildName = '';
  isMaster = false;
  tab: GuildTab = 'home';
  notices: string[] = [];
  warGuilds: string[] = [];
  allyGuilds: string[] = [];
  ranks: GuildRankEntry[] = [];
  topLine = 0;

  private readonly chatLines: GuildLine[] = [];
  private homeLines: GuildLine[] = [];
  private memberLines: GuildLine[] = [];
  private readonly titleText: Text;
  private readonly rowTexts: Text[] = [];
  private readonly buttonSprites: DualButtonSprites[] = [];
  private readonly masterButtons: Button[] = [];

  constructor(private readonly loader: LibraryLoader, private readonly handlers: GuildHandlers = {}) {
    this.control.visible = false;
    new IconSprite(loader, this.view).show(PRGUSE, GUILD_BG, () => ({ x: 0, y: 0 }));

    this.closeButton = this.addButton('guild-close', GUILD_CLOSE, false, () => this.close());
    this.homeButton = this.addButton('guild-home', GUILD_HOME, true, () => {
      this.tab = 'home';
      this.topLine = 0;
      this.handlers.onHome?.();
    });
    this.listButton = this.addButton('guild-list', GUILD_LIST, true, () => {
      this.tab = 'members';
      this.topLine = 0;
      this.handlers.onMemberList?.();
    });
    this.chatButton = this.addButton('guild-chat', GUILD_CHAT, true, () => {
      this.tab = 'chat';
      this.topLine = Math.max(0, this.chatLines.length - GUILD_TEXT.maxRows);
    });

    this.addMemberButton = this.addMasterButton('guild-add-mem', GUILD_ADD_MEM, () => this.handlers.onAddMember?.());
    this.delMemberButton = this.addMasterButton('guild-del-mem', GUILD_DEL_MEM, () => this.handlers.onDeleteMember?.());
    this.editNoticeButton = this.addMasterButton('guild-edit-notice', GUILD_EDIT_NOTICE, () =>
      this.handlers.onEditNotice?.(this.notices),
    );
    this.editGradeButton = this.addMasterButton('guild-edit-grade', GUILD_EDIT_GRADE, () =>
      this.handlers.onEditGrade?.(this.ranks),
    );
    this.allyButton = this.addMasterButton('guild-ally', GUILD_ALLY, () => this.handlers.onAlly?.());
    this.breakAllyButton = this.addMasterButton('guild-break-ally', GUILD_BREAK_ALLY, () => this.handlers.onBreakAlly?.());
    this.warButton = this.addMasterButton('guild-war', GUILD_WAR, () => this.handlers.onWar?.());

    this.upButton = this.addButton('guild-up', GUILD_UP, false, () => this.scrollUp());
    this.downButton = this.addButton('guild-down', GUILD_DOWN, false, () => this.scrollDown());

    this.titleText = uiText(this.view, WHITE);
    for (let i = 0; i < GUILD_TEXT.maxRows; i++) {
      this.rowTexts.push(uiText(this.view, SILVER));
    }
    this.syncMasterButtons();
  }

  isOpen(): boolean {
    return this.control.visible;
  }

  close(): void {
    const wasOpen = this.control.visible;
    this.control.visible = false;
    if (wasOpen) this.handlers.onClose?.();
  }

  /** SM_OPENGUILDDLG (ClMain.pas:6372-6448). */
  openHome(body: GuildHomeBody): void {
    this.guildName = body.guildName;
    this.isMaster = body.isMaster;
    this.notices = [...body.notices];
    this.warGuilds = [...body.warGuilds];
    this.allyGuilds = [...body.allyGuilds];
    this.homeLines = this.buildHomeLines(body);
    this.tab = 'home';
    this.topLine = 0;
    this.control.visible = true;
    this.syncMasterButtons();
  }

  /** SM_SENDGUILDMEMBERLIST (ClMain.pas:6451-6490). */
  setMembers(ranks: readonly GuildRankEntry[]): void {
    this.ranks = ranks.map((r) => ({ rankNo: r.rankNo, rankName: r.rankName, members: [...r.members] }));
    const lines: GuildLine[] = [];
    for (const r of this.ranks) {
      lines.push({ text: '', color: SILVER });
      const title = this.isMaster ? `(${r.rankNo})`.padEnd(3, ' ') + `<${r.rankName}>` : `<${r.rankName}>`;
      lines.push({ text: title, color: WHITE });
      for (const row of formatGuildListColumns(r.members)) {
        lines.push({ text: row, color: SILVER });
      }
    }
    this.memberLines = lines;
    this.tab = 'members';
    this.topLine = 0;
  }

  /** SM_GUILDMESSAGE (FState.pas:6714-6725). */
  addChat(line: string): void {
    this.chatLines.push({ text: line, color: GREEN_CHAT });
    if (this.chatLines.length > MAX_CHAT_LINES) this.chatLines.splice(0, 100);
  }

  scrollUp(): void {
    this.topLine = Math.max(0, this.topLine - SCROLL_STEP);
  }

  scrollDown(): void {
    const total = this.activeLines().length;
    if (this.topLine + 12 < total) this.topLine += SCROLL_STEP;
  }

  visibleLines(): string[] {
    return this.activeLines()
      .slice(this.topLine, this.topLine + GUILD_TEXT.maxRows)
      .map((l) => l.text);
  }

  debugState(): DebugGuildState {
    return {
      open: this.control.visible,
      guildName: this.guildName,
      isMaster: this.isMaster,
      tab: this.tab,
      notices: [...this.notices],
      warGuilds: [...this.warGuilds],
      allyGuilds: [...this.allyGuilds],
      ranks: this.ranks.map((r) => ({ rankNo: r.rankNo, rankName: r.rankName, members: [...r.members] })),
      lines: this.visibleLines(),
    };
  }

  update(): void {
    this.view.visible = this.control.visible;
    if (!this.control.visible) return;
    this.view.position.set(this.control.screenX(), this.control.screenY());
    setText(this.titleText, this.guildName, GUILD_TITLE_POS.x, GUILD_TITLE_POS.y, WHITE);

    for (const s of this.buttonSprites) {
      const vis = s.button.visible;
      if (s.up) s.up.visible = vis && !s.button.downed;
      s.down.visible = vis && s.button.downed;
    }

    const lines = this.activeLines();
    for (let i = 0; i < this.rowTexts.length; i++) {
      const t = this.rowTexts[i];
      const line = lines[this.topLine + i];
      if (!line) {
        t.visible = false;
        continue;
      }
      t.visible = true;
      setText(t, line.text, GUILD_TEXT.x, GUILD_TEXT.y + i * GUILD_TEXT.lineH, line.color);
    }
  }

  private activeLines(): readonly GuildLine[] {
    if (this.tab === 'members') return this.memberLines;
    if (this.tab === 'chat') return this.chatLines;
    return this.homeLines;
  }

  private buildHomeLines(body: GuildHomeBody): GuildLine[] {
    const out: GuildLine[] = [
      { text: '公告', color: WHITE },
      { text: ' ', color: SILVER },
    ];
    for (const n of body.notices) out.push({ text: n, color: SILVER });
    out.push({ text: ' ', color: SILVER }, { text: '敌对行会', color: WHITE }, { text: ' ', color: SILVER });
    for (const row of formatGuildListColumns(body.warGuilds)) out.push({ text: row, color: SILVER });
    out.push({ text: ' ', color: SILVER }, { text: '联盟行会', color: WHITE }, { text: ' ', color: SILVER });
    for (const row of formatGuildListColumns(body.allyGuilds)) out.push({ text: row, color: SILVER });
    return out;
  }

  private syncMasterButtons(): void {
    for (const b of this.masterButtons) b.visible = this.isMaster;
  }

  private addMasterButton(name: string, r: { x: number; y: number; w: number; h: number; image: number }, click: () => void): Button {
    const b = this.addButton(name, r, true, click);
    this.masterButtons.push(b);
    return b;
  }

  private addButton(
    name: string,
    r: { x: number; y: number; w: number; h: number; image: number },
    hasUpImage: boolean,
    click: () => void,
  ): Button {
    const b = this.control.add(new Button(name, r.x, r.y, r.w, r.h));
    b.onClick = click;
    const up = hasUpImage ? new Sprite() : null;
    if (up) {
      up.position.set(r.x, r.y);
      this.view.addChild(up);
    }
    const down = new Sprite();
    down.position.set(r.x, r.y);
    down.visible = false;
    this.view.addChild(down);
    this.buttonSprites.push({ button: b, up, down });

    void this.loader.frame(PRGUSE, r.image).then((f) => {
      if (!f) return;
      if (up && !up.destroyed) up.texture = f.texture;
      if (!hasUpImage && !down.destroyed) down.texture = f.texture;
    });
    if (hasUpImage) {
      void this.loader.frame(PRGUSE, r.image + 1).then((f) => {
        if (f && !down.destroyed) down.texture = f.texture;
      });
    }
    return b;
  }
}
