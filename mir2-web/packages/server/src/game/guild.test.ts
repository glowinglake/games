import { describe, expect, it } from 'vitest';
import {
  BUILD_GUILD_GOLD, GUILD_WAR_GOLD, GUILD_WAR_MS, WOMA_HORN_NAME,
} from '@mir2/shared/game/social';
import { walkGridFromMap } from '@mir2/shared/game/movement';
import { buildMapBytes } from '@mir2/shared/map/buildMap';
import { parseMap } from '@mir2/shared/map/mapFile';
import { decodeGuildHome, decodeGuildMemberList } from '@mir2/shared/protocol/bodies';
import type { GameMessage } from '@mir2/shared/protocol/codec';
import {
  SM_BUILDGUILD_FAIL, SM_BUILDGUILD_OK, SM_CHANGEGUILDNAME, SM_GUILDADDMEMBER_FAIL, SM_GUILDADDMEMBER_OK,
  SM_GUILDBREAKALLY_OK, SM_GUILDDELMEMBER_OK, SM_GUILDMAKEALLY_OK, SM_GUILDMESSAGE, SM_GUILDRANKUPDATE_FAIL,
  SM_OPENGUILDDLG, SM_SENDGUILDMEMBERLIST,
} from '@mir2/shared/protocol/idents';
import { decodeString } from '@mir2/shared/protocol/messages';
import { createRng } from '@mir2/shared/util/rng';
import { makeGameData } from '../data/gameData';
import { Database } from '../db/database';
import { TEST_EXP } from '../testing/fakeContext';
import { stdRow } from '../testing/monsterDefs';
import type { Creature } from './creature';
import { Envir } from './envir';
import { GuildManager } from './guild';
import { Player } from './player';

const STD_HORN = stdRow({ index: 66, name: WOMA_HORN_NAME, stdMode: 44, shape: 0, duraMax: 1, price: 1000 });
const guildData = makeGameData({ monsters: [], stdItems: [STD_HORN], exp: TEST_EXP });

function mkGuildSetup(db?: Database) {
  const envir = new Envir<Creature>('0', walkGridFromMap(parseMap(buildMapBytes(40, 40))));
  const sent = new Map<string, GameMessage[]>();
  const players: Player[] = [];
  const notify: string[] = [];
  const spawn = (name: string, x: number, y: number, dir: number, gold = BUILD_GUILD_GOLD, withHorn = true) => {
    const msgs: GameMessage[] = [];
    sent.set(name, msgs);
    const p = new Player(
      players.length + 1,
      {
        name, account: name, job: 0, sex: 0, hair: 3, level: 20, gold,
        bag: withHorn ? [{ makeIndex: players.length + 100, index: STD_HORN.index, dura: 1, duraMax: 1 }] : [],
      },
      envir, x, y, dir, (m) => msgs.push(m), 0, (i) => guildData.stdByIndex.get(i),
    );
    envir.add(p);
    players.push(p);
    return p;
  };
  const scans = { n: 0 };
  const mgr = new GuildManager({
    // Counts full scans of the online players (onlineMembers must not need one).
    players: { [Symbol.iterator]: () => { scans.n++; return players[Symbol.iterator](); } },
    findPlayer: (name) => players.find((p) => p.name.toLowerCase() === name.toLowerCase()) ?? null,
    notifyMemberUpdate: (p) => notify.push(p.name),
    castleOwnerGuild: () => '龙魂殿',
    castleName: () => '沙巴克',
    db,
  });
  return { envir, mgr, spawn, sent, notify, players, scans };
}

describe('GuildManager (Guild.pas, ObjBase.pas:18012-18300)', () => {
  it('creates guilds with 1M gold + 沃玛号角, manages members/notices/ranks, and routes !~ guild chat', () => {
    const { mgr, spawn, sent, notify } = mkGuildSetup();
    const founder = spawn('Lead', 10, 10, 2, BUILD_GUILD_GOLD + 50_000, true);
    const mem = spawn('Mem', 11, 10, 6, 0, false);

    // Invalid name fails
    expect(mgr.buildGuild(founder, 'bad guild', 100)).toEqual({ ok: false, code: -1 });
    expect(sent.get('Lead')!.at(-1)!.ident).toBe(SM_BUILDGUILD_FAIL);

    // Success builds guild, consumes 1M + horn
    const res = mgr.buildGuild(founder, '龙魂殿', 200);
    expect(res.ok).toBe(true);
    expect([founder.gold, founder.bag.length]).toEqual([50_000, 0]);
    expect(sent.get('Lead')!.some((m) => m.ident === SM_BUILDGUILD_OK)).toBe(true);
    expect(decodeString(sent.get('Lead')!.find((m) => m.ident === SM_CHANGEGUILDNAME)!.body)).toBe('龙魂殿/行会掌门人');
    expect(mgr.showInfo(founder)).toEqual({ guildName: '龙魂殿', rankName: '行会掌门人', castleName: '沙巴克', isCastleOwner: true });

    // Invite requires target allowGuild = true
    mgr.addMember(founder, 'Mem');
    expect(sent.get('Lead')!.at(-1)).toMatchObject({ ident: SM_GUILDADDMEMBER_FAIL, recog: 5 });

    mem.allowGuild = true;
    mgr.addMember(founder, 'Mem');
    expect(sent.get('Lead')!.at(-1)!.ident).toBe(SM_GUILDADDMEMBER_OK);
    expect(notify).toContain('Mem');

    // Update notices & open dialog
    mgr.updateNotice(founder, '第一条\n第二条');
    const dlg = sent.get('Lead')!.filter((m) => m.ident === SM_OPENGUILDDLG).at(-1)!;
    expect(decodeGuildHome(dlg.body)).toMatchObject({
      guildName: '龙魂殿',
      isMaster: true,
      notices: ['第一条', '第二条'],
    });

    // Rank update error -6 on missing member, and valid promote on Mem
    mgr.updateRankInfo(founder, '#1 <掌门>\rLead');
    expect(sent.get('Lead')!.at(-1)).toMatchObject({ ident: SM_GUILDRANKUPDATE_FAIL, recog: -6 });
    mgr.updateRankInfo(founder, '#1 <掌门>\rLead\r#2 <长老>\rMem');
    const ml = sent.get('Lead')!.filter((m) => m.ident === SM_SENDGUILDMEMBERLIST).at(-1)!;
    expect(decodeGuildMemberList(ml.body)).toEqual([
      { rankNo: 1, rankName: '掌门', members: ['Lead'] },
      { rankNo: 2, rankName: '长老', members: ['Mem'] },
    ]);

    // !~ guild chat honors banGuildChat toggle
    mgr.chat(founder, '集合!');
    expect(decodeString(sent.get('Mem')!.at(-1)!.body)).toBe('Lead: 集合!');
    expect(sent.get('Mem')!.at(-1)!.ident).toBe(SM_GUILDMESSAGE);
    mem.banGuildChat = false;
    const before = sent.get('Mem')!.length;
    mgr.chat(founder, '看不到');
    expect(sent.get('Mem')!.length).toBe(before);

    // Kick member
    mgr.delMember(founder, 'Mem');
    expect(sent.get('Lead')!.at(-1)!.ident).toBe(SM_GUILDDELMEMBER_OK);
    expect(mgr.guildOfPlayer('Mem')).toBeUndefined();
  });

  it('supports alliances, breaks, 3h guild wars, and persists war remainingMs across restart (Decision D2)', () => {
    const db = new Database(':memory:');
    const s1 = mkGuildSetup(db);
    const c1 = s1.spawn('ChiefA', 10, 10, 2, BUILD_GUILD_GOLD + GUILD_WAR_GOLD, true);
    const c2 = s1.spawn('ChiefB', 11, 10, 6, BUILD_GUILD_GOLD, true);
    s1.mgr.buildGuild(c1, '甲盟', 100);
    s1.mgr.buildGuild(c2, '乙阁', 200);

    // Ally requires enableAuthAlly on target chief
    expect(s1.mgr.makeAlly(c1)).toEqual({ ok: false, code: -4 });
    s1.mgr.toggleAuthAlly(c2);
    expect(s1.mgr.makeAlly(c1)).toEqual({ ok: true, code: 0 });
    expect(s1.sent.get('ChiefA')!.some((m) => m.ident === SM_GUILDMAKEALLY_OK)).toBe(true);
    expect(s1.mgr.relation(c1, c2)).toBe(3);

    // Cannot declare war on ally; break ally first then declare war for 30,000 gold
    expect(s1.mgr.declareWar(c1, '乙阁').ok).toBe(false);
    expect(s1.mgr.breakAlly(c1, '乙阁')).toBe(true);
    expect(s1.sent.get('ChiefA')!.some((m) => m.ident === SM_GUILDBREAKALLY_OK)).toBe(true);

    expect(s1.mgr.declareWar(c1, '乙阁')).toEqual({ ok: true });
    expect([c1.gold, s1.mgr.relation(c1, c2)]).toEqual([0, 2]);

    // Tick 1 hour forward, persist via 60s sync tick, reload fresh GuildManager from DB
    s1.mgr.tick(60 * 60 * 1000);
    const s2 = mkGuildSetup(db);
    expect(s2.mgr.getGuild('甲盟')!.wars.get('乙阁')).toBe(GUILD_WAR_MS - 60 * 60 * 1000);

    // Remaining 2 hours expire war cleanly
    s2.mgr.tick(2 * 60 * 60 * 1000);
    expect(s2.mgr.getGuild('甲盟')!.wars.size).toBe(0);
    db.close();
    void createRng;
  });
  it('onlineMembers lists the online, non-ghost members and needs no scan of all players; relation and isChief agree', () => {
    const { mgr, spawn, players, scans } = mkGuildSetup();
    const lead = spawn('Lead', 10, 10, 2, BUILD_GUILD_GOLD, true);
    const a = spawn('A', 11, 10, 6, 0, false);
    const b = spawn('B', 10, 11, 0, 0, false);
    const c = spawn('C', 11, 11, 7, 0, false);
    const other = spawn('Other', 20, 20, 0, 0, false);
    mgr.buildGuild(lead, '龙魂殿', 100);
    for (const m of [a, b, c]) {
      m.allowGuild = true;
      mgr.addMember(lead, m.name);
    }
    players.splice(players.indexOf(c), 1); // C logged out
    b.ghost = true;
    scans.n = 0;
    expect(mgr.onlineMembers(mgr.getGuild('龙魂殿')!).map((p) => p.name).sort()).toEqual(['A', 'Lead']);
    expect(scans.n).toBe(0);
    expect([mgr.relation(lead, a), mgr.relation(lead, other), mgr.relation(other, a)]).toEqual([1, 0, 0]);
    expect([mgr.isChief(lead), mgr.isChief(a), mgr.isChief(other)]).toEqual([true, false, false]);
  });
});
