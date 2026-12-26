import { Texture } from 'pixi.js';
import { describe, expect, it } from 'vitest';
import type { LibraryLoader } from '../assets/libLoader';
import { GuildDlg } from './guildDlg';
import { GUILD_WINDOW } from './uiLayout';
import { type Control, UiManager } from './widgets';

function click(ui: UiManager, c: Control): void {
  const r = c.screenRect();
  const cx = r.x + Math.floor(r.w / 2);
  const cy = r.y + Math.floor(r.h / 2);
  expect(ui.mouseDown(cx, cy, 0)).toBe(true);
  expect(ui.mouseUp(cx, cy, 0)).toBe(true);
}

describe('GuildDlg (FState.pas:1585-1636, 6436-6725)', () => {
  it('switches home/members/chat tabs and toggles chief-only management buttons', () => {
    const loader: LibraryLoader = {
      manifest: async () => ({ name: 'prguse', frameCount: 500, chunkSize: 100, blend: 'normal', chunks: [] }),
      frame: async () => ({ texture: Texture.EMPTY, width: 64, height: 16, offX: 0, offY: 0 }),
    } as unknown as LibraryLoader;

    const calls: string[] = [];
    const dlg = new GuildDlg(loader, {
      onHome: () => calls.push('home'),
      onMemberList: () => calls.push('list'),
      onAddMember: () => calls.push('add'),
      onDeleteMember: () => calls.push('del'),
      onEditNotice: () => calls.push('notice'),
      onEditGrade: () => calls.push('grade'),
      onAlly: () => calls.push('ally'),
      onBreakAlly: () => calls.push('break'),
      onWar: () => calls.push('war'),
      onClose: () => calls.push('close'),
    });

    const ui = new UiManager();
    ui.add(dlg.control);
    expect(dlg.control.screenRect()).toEqual(GUILD_WINDOW);

    // Normal member hides chief buttons
    dlg.openHome({
      guildName: '沙城霸主',
      isMaster: false,
      notices: ['第一条公告'],
      warGuilds: ['敌对帮'],
      allyGuilds: ['盟友帮'],
    });
    expect(dlg.isOpen()).toBe(true);
    expect(dlg.addMemberButton.visible).toBe(false);
    expect(dlg.editNoticeButton.visible).toBe(false);
    expect(dlg.debugState().lines).toContain('第一条公告');
    expect(dlg.debugState().lines.some((l) => l.includes('敌对帮'))).toBe(true);

    // Master reveals all chief buttons
    dlg.openHome({
      guildName: '沙城霸主',
      isMaster: true,
      notices: ['第一条公告'],
      warGuilds: [],
      allyGuilds: [],
    });
    expect(dlg.addMemberButton.visible).toBe(true);
    expect(dlg.editGradeButton.visible).toBe(true);
    expect(dlg.warButton.visible).toBe(true);

    click(ui, dlg.listButton);
    dlg.setMembers([
      { rankNo: 1, rankName: '行会掌门人', members: ['Chief'] },
      { rankNo: 99, rankName: '行会成员', members: ['Trader'] },
    ]);
    expect(dlg.tab).toBe('members');
    expect(dlg.visibleLines().some((l) => l.includes('(1)<行会掌门人>'))).toBe(true);

    dlg.addChat('Chief: 兄弟们集合');
    click(ui, dlg.chatButton);
    expect(dlg.tab).toBe('chat');
    expect(dlg.visibleLines()).toEqual(['Chief: 兄弟们集合']);

    click(ui, dlg.addMemberButton);
    click(ui, dlg.editNoticeButton);
    click(ui, dlg.editGradeButton);
    click(ui, dlg.closeButton);
    expect(calls).toEqual(['list', 'add', 'notice', 'grade', 'close']);
    expect(dlg.isOpen()).toBe(false);
  });
});
