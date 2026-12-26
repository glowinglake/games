// NPC script parser, quest flags (TQuestFlag 1..1024) and script coverage analyzer.
// Ported from M2Server/LocalDB.pas:1658-3278 LoadScriptFile and M2Server/ObjBase.pas:10012-10055 CheckQuest/SetQuest.
import { splitQuotedFields } from './mapInfo';

export const QUEST_FLAG_BYTES = 128;

export interface MerchantPermissions {
  buy: boolean;
  sell: boolean;
  storage: boolean;
  getback: boolean;
  repair: boolean;
  sRepair: boolean;
  sendmsg: boolean;
  makeDrug: boolean;
  upgradeNow: boolean;
  getBackUpgNow: boolean;
}

export interface GoodsSpec {
  itemName: string;
  count: number;
  refillMinutes: number;
}

export interface ScriptCommand {
  cmd: string;
  params: string[];
  raw: string;
  line: number;
}

export interface SayingProcedure {
  conditions: ScriptCommand[];
  actions: ScriptCommand[];
  say: string;
  elseActions: ScriptCommand[];
  elseSay: string;
}

export interface SayingRecord {
  label: string;
  extJmp: boolean;
  procedures: SayingProcedure[];
}

export interface ParsedScript {
  priceRate: number;
  itemTypes: number[];
  perms: MerchantPermissions;
  goods: GoodsSpec[];
  records: SayingRecord[];
  byLabel: Map<string, SayingRecord>;
}

/** M5 condition commands implemented in server/game/scriptRunner.ts. */
export const SUPPORTED_CONDITIONS: ReadonlySet<string> = new Set([
  'CHECK', 'RANDOM', 'GENDER', 'DAYTIME', 'CHECKLEVEL', 'CHECKLEVELEX', 'CHECKJOB', 'CHECKITEM', 'CHECKITEMW',
  'CHECKGOLD', 'CHECKPKPOINT', 'CHECKBAGGAGE', 'EQUAL', 'LARGE', 'SMALL', 'CHECKSLAVECOUNT', 'CHECKDURAEVA',
  'CHECKDURA', 'CHECKHUM', 'CHECKMONMAP', 'DAYOFWEEK', 'HOUR', 'MIN',
]);

/** M5 action commands implemented in server/game/scriptRunner.ts. */
export const SUPPORTED_ACTIONS: ReadonlySet<string> = new Set([
  'SET', 'RESET', 'GIVE', 'TAKE', 'TAKEW', 'MAPMOVE', 'MAP', 'GOTO', 'BREAK', 'CLOSE', 'MESSAGEBOX', 'SENDMSG',
  'MOV', 'MOVR', 'INC', 'DEC', 'SUM', 'ADDSKILL', 'DELSKILL', 'CHANGELEVEL', 'CHANGEEXP', 'GAMEGOLD',
  'CREDITPOINT', 'TIMERECALL', 'BREAKTIMERECALL', 'RECALLMOB', 'PARAM1', 'PARAM2', 'PARAM3', 'PARAM4',
  'MONGEN', 'MONGENEX', 'MONCLEAR', 'KILLSLAVE', 'OPENSTORAGEVIEW',
]);

/** Full Delphi condition table from M2Share.pas / LocalDB.pas (m5-delphi-facts.md section 3.1). */
export const DELPHI_CONDITIONS: ReadonlySet<string> = new Set([
  ...SUPPORTED_CONDITIONS,
  'CASTLECHANGEDAY', 'CASTLEWARAY', 'CHECKACCOUNTIPLIST', 'CHECKACCOUNTLIST', 'CHECKBAGSIZE', 'CHECKBBCOUNT',
  'CHECKBONUSPOINT', 'CHECKCASTLEDOOR', 'CHECKCASTLEGOLD', 'CHECKCONTRIBUTION', 'CHECKCREDITPOINT', 'CHECKDC',
  'CHECKEXP', 'CHECKGAMEGOLD', 'CHECKGAMEPOINT', 'CHECKGROUPCLASS', 'CHECKGROUPCOUNT', 'CHECKGUILDLIST',
  'CHECKHUM', 'CHECKINMAPRANGE', 'CHECKIPLIST', 'CHECKISMASTER', 'CHECKITEMADDVALUE', 'CHECKITEMTYPE',
  'CHECKLISTCOUNT', 'CHECKLUCKYPOINT', 'CHECKMAGICLVL', 'CHECKMAP', 'CHECKMAPHUMANCOUNT', 'CHECKMAPMONCOUNT',
  'CHECKMARRY', 'CHECKMARRYCOUNT', 'CHECKMASTER', 'CHECKMC', 'CHECKMEMBERLEVEL', 'CHECKMEMBERTYPE',
  'CHECKMONAREA', 'CHECKNAMEDATELIST', 'CHECKNAMEIPLIST', 'CHECKNAMELIST', 'CHECKNAMELISTPOSITION',
  'CHECKOFGUILD', 'CHECKOPEN', 'CHECKPAYMENT', 'CHECKPOS', 'CHECKRANGEMONCOUNT', 'CHECKRENEWLEVEL', 'CHECKSC',
  'CHECKSERVERNAME', 'CHECKSLAVELEVEL', 'CHECKSLAVENAME', 'CHECKUNIT', 'CHECKUSEITEM', 'CHECKVAR', 'HAVEGUILD',
  'HAVEMASTER', 'ISADMIN', 'ISATTACKALLYGUILD', 'ISATTACKGUILD', 'ISCASTLEGUILD', 'ISCASTLEMASTER', 'ISDEFENSEALLYGUILD',
  'ISDEFENSEGUILD', 'ISGUILDMASTER', 'ISLOCKPASSWORD', 'ISLOCKSTORAGE', 'ISNEWHUMAN', 'ISSYSOP', 'ISTAKEITEM',
  'ONLINELONGMIN', 'PASSWORDERRORCOUNT', 'POSEHAVEMASTER', 'REVIVESLAVES',
]);

/** Full Delphi action table from M2Share.pas / LocalDB.pas (m5-delphi-facts.md section 3.1). */
export const DELPHI_ACTIONS: ReadonlySet<string> = new Set([
  ...SUPPORTED_ACTIONS,
  'ADDACCOUNTLIST', 'ADDBATCH', 'ADDGUILDLIST', 'ADDIPLIST', 'ADDNAMEDATELIST', 'ADDNAMELIST', 'AUTOADDGAMEGOLD',
  'AUTOSUBGAMEGOLD', 'BATCHDELAY', 'BATCHMOVE', 'BONUSPOINT', 'CALCVAR', 'CHANGEGENDER', 'CHANGEJOB',
  'CHANGEMODE', 'CHANGENAMECOLOR', 'CHANGEPERMISSION', 'CHANGEPKPOINT', 'CHANGEXP', 'CLEARLIST', 'CLEARMAKEITEMS',
  'CLEARMAPMON', 'CLEARNAMELIST', 'CLEARNEEDITEMS', 'CLEARPASSWORD', 'CLEARSKILL', 'DELACCOUNTLIST',
  'DELGUILDLIST', 'DELIPLIST', 'DELNAMEDATELIST', 'DELNAMELIST', 'DELNOJOBSKILL', 'ENDQUEST', 'EXCHANGEMAP',
  'EXEACTION', 'GAMEPOINT', 'GMEXECUTE', 'GOQUEST', 'GROUPADDLIST', 'GROUPMOVEMAP', 'GROUPRECALL',
  'HAIRCOLOR', 'HAIRRNDCOL', 'HAIRSTYLE', 'HORSECALL', 'HUMANHP', 'HUMANMP', 'KICK', 'KILL', 'KILLHORSE',
  'KILLMONEXPRATE', 'LINEMSG', 'LOADVAR', 'MAPTING', 'MISSION', 'MOBFIREBURN', 'MOBPLACE', 'OPENITEMBOX',
  'PKPOINT', 'PKZONE', 'PLAYDICE', 'POWERRATE', 'RANDSETDAILYQUEST', 'RECALLGROUPMEMBERS', 'RECALLMAP',
  'RENEWLEVEL', 'RESETUNIT', 'RESTBONUSPOINT', 'RESTRENEWLEVEL', 'SAVESLAVES', 'SAVEVAR', 'SETAUTOGETEXP',
  'SETMEMBERLEVEL', 'SETMEMBERTYPE', 'SETMPAMODE', 'SETOPEN', 'SETRANKLEVELNAME', 'SETSCRIPTFLAG',
  'SETSENDMSGFLAG', 'SETUNIT', 'SKILLLEVEL', 'TAKECASTLEGOLD', 'TAKECHECKITEM', 'UPGRADEITEM',
  'UPGRADEITEMEX', 'VAR', 'WEARCOLOR',
]);

function defaultPermissions(): MerchantPermissions {
  return { buy: false, sell: false, storage: false, getback: false, repair: false, sRepair: false, sendmsg: false, makeDrug: false, upgradeNow: false, getBackUpgNow: false };
}

function emptyProcedure(): SayingProcedure {
  return { conditions: [], actions: [], say: '', elseActions: [], elseSay: '' };
}

function parseCommand(raw: string, line: number): ScriptCommand | null {
  const parts = splitQuotedFields(raw);
  if (parts.length === 0) return null;
  return { cmd: parts[0].toUpperCase(), params: parts.slice(1), raw, line };
}

/**
 * M2Server/ObjBase.pas:10012-10055 CheckQuest / SetQuest:
 * Flag index 1..1024 stored MSB-first in a 128-byte array (QUEST_FLAG_BYTES).
 */
export function getQuestFlag(flags: Uint8Array, n: number): 0 | 1 {
  if (n < 1 || n > flags.length * 8) return 0;
  const byteIdx = (n - 1) >> 3;
  const mask = 128 >> ((n - 1) & 7);
  return (flags[byteIdx] & mask) !== 0 ? 1 : 0;
}

export function setQuestFlag(flags: Uint8Array, n: number, v: number): void {
  if (n < 1 || n > flags.length * 8) return;
  const byteIdx = (n - 1) >> 3;
  const mask = 128 >> ((n - 1) & 7);
  if (v !== 0) flags[byteIdx] |= mask;
  else flags[byteIdx] &= ~mask;
}

/**
 * M2Server/LocalDB.pas:3094-3276 LoadScriptFile (single script without #CALL/QuestDiary).
 * - Before first `[...]`, if `isMerchant`, parses `%rate` (>=55), `+stdMode`, and `(@buy ...)` perms.
 * - `[goods]` sets state=20 (`GoodsSpec`), usable at top or bottom of merchant scripts.
 * - `[@label] [TRUE]` creates a `SayingRecord` (normalised lowercase label).
 * - `#IF` starts a new `SayingProcedure` when the current procedure already has conditions or `#SAY` text (:3195).
 */
export function parseNpcScript(text: string, isMerchant: boolean): ParsedScript {
  let priceRate = 100;
  const itemTypes: number[] = [];
  const perms = defaultPermissions();
  const goods: GoodsSpec[] = [];
  const records: SayingRecord[] = [];
  const byLabel = new Map<string, SayingRecord>();

  // State mirrors LocalDB.pas n6C: 0 header, 10 say, 11 #IF, 12 #ACT, 13 #ELSEACT, 14 #ELSESAY, 20 [goods].
  let state = 0;
  let currentRecord: SayingRecord | null = null;
  let currentProc: SayingProcedure | null = null;

  const lines = text.split('\n');
  for (let i = 0; i < lines.length; i++) {
    const s = lines[i].trim();
    if (s === '' || s.startsWith(';') || s.startsWith('/')) continue;

    if (state === 0) {
      if (isMerchant) {
        if (s.startsWith('%')) {
          const rate = Number.parseInt(s.slice(1), 10);
          if (rate >= 55) priceRate = rate;
          continue;
        }
        if (s.startsWith('+')) {
          const stdMode = Number.parseInt(s.slice(1), 10);
          if (Number.isInteger(stdMode)) itemTypes.push(stdMode);
          continue;
        }
        if (s.startsWith('(')) {
          const close = s.indexOf(')');
          const body = close >= 0 ? s.slice(1, close) : s.slice(1);
          for (const word of body.split(/[\s,\t]+/).filter(Boolean)) {
            switch (word.toLowerCase()) {
              case '@buy': perms.buy = true; break;
              case '@sell': perms.sell = true; break;
              case '@storage': perms.storage = true; break;
              case '@getback': perms.getback = true; break;
              case '@repair': perms.repair = true; break;
              case '@s_repair': perms.sRepair = true; break;
              case '@@sendmsg': perms.sendmsg = true; break;
              case '@makedrug': perms.makeDrug = true; break;
              case '@upgradenow': perms.upgradeNow = true; break;
              case '@getbackupgnow': perms.getBackUpgNow = true; break;
              default: break;
            }
          }
          continue;
        }
      }
      if (!s.startsWith('[') && !s.startsWith('{')) continue;
    }

    if (s.startsWith('[')) {
      if (s.toLowerCase() === '[goods]') {
        state = 20;
        continue;
      }
      const close = s.indexOf(']');
      if (close < 0) continue;
      state = 10;
      const label = s.slice(1, close).trim().toLowerCase();
      const rest = splitQuotedFields(s.slice(close + 1));
      const extJmp = (rest[0] ?? '').toUpperCase() === 'TRUE';
      currentProc = emptyProcedure();
      currentRecord = { label, extJmp, procedures: [currentProc] };
      records.push(currentRecord);
      if (!byLabel.has(label)) byLabel.set(label, currentRecord);
      continue;
    }

    if (state === 20 && isMerchant) {
      const cols = splitQuotedFields(s);
      if (cols.length >= 3 && cols[0] && cols[2]) {
        goods.push({
          itemName: cols[0],
          count: Math.max(0, Number.parseInt(cols[1], 10) || 0),
          refillMinutes: Math.max(1, Number.parseInt(cols[2], 10) || 1),
        });
      }
      continue;
    }

    if (currentRecord && currentProc && state >= 10 && state < 20) {
      if (s.startsWith('#')) {
        const up = s.toUpperCase();
        if (up === '#IF') {
          if (currentProc.conditions.length > 0 || currentProc.say !== '') {
            currentProc = emptyProcedure();
            currentRecord.procedures.push(currentProc);
          }
          state = 11;
          continue;
        }
        if (up === '#ACT') { state = 12; continue; }
        if (up === '#SAY') { state = 10; continue; }
        if (up === '#ELSEACT') { state = 13; continue; }
        if (up === '#ELSESAY') { state = 14; continue; }
      }

      if (state === 10) {
        currentProc.say += s;
      } else if (state === 11) {
        const c = parseCommand(s, i + 1);
        if (c) currentProc.conditions.push(c);
      } else if (state === 12) {
        const c = parseCommand(s, i + 1);
        if (c) currentProc.actions.push(c);
      } else if (state === 13) {
        const c = parseCommand(s, i + 1);
        if (c) currentProc.elseActions.push(c);
      } else if (state === 14) {
        currentProc.elseSay += s;
      }
    }
  }

  return { priceRate, itemTypes, perms, goods, records, byLabel };
}

export interface CommandCount {
  cmd: string;
  count: number;
  files: number;
  delphiKnown: boolean;
}

export interface ScriptCoverageReport {
  totalFiles: number;
  totalCommandLines: number;
  supportedLines: number;
  supportedPct: number;
  supportedCommands: CommandCount[];
  unsupportedDelphi: CommandCount[];
  unsupportedNonDelphi: CommandCount[];
}

/**
 * Measures command usage vs M5 supported commands (Spec section 8 coverage-driven rule).
 */
export function analyzeScriptCoverage(
  files: readonly { name: string; isMerchant: boolean; text: string }[],
): ScriptCoverageReport {
  let totalCommandLines = 0;
  let supportedLines = 0;
  const counts = new Map<string, { count: number; files: Set<string>; supported: boolean; delphiKnown: boolean }>();

  const record = (file: string, cmd: string, isCond: boolean): void => {
    totalCommandLines++;
    const supported = isCond ? SUPPORTED_CONDITIONS.has(cmd) : SUPPORTED_ACTIONS.has(cmd);
    const delphiKnown = isCond ? DELPHI_CONDITIONS.has(cmd) : DELPHI_ACTIONS.has(cmd);
    if (supported) supportedLines++;
    let entry = counts.get(cmd);
    if (!entry) {
      entry = { count: 0, files: new Set(), supported, delphiKnown };
      counts.set(cmd, entry);
    }
    entry.count++;
    entry.files.add(file);
  };

  for (const f of files) {
    const parsed = parseNpcScript(f.text, f.isMerchant);
    for (const r of parsed.records) {
      for (const p of r.procedures) {
        for (const c of p.conditions) record(f.name, c.cmd, true);
        for (const a of p.actions) record(f.name, a.cmd, false);
        for (const a of p.elseActions) record(f.name, a.cmd, false);
      }
    }
  }

  const sortDesc = (a: CommandCount, b: CommandCount): number => b.count - a.count || a.cmd.localeCompare(b.cmd);
  const supportedCommands: CommandCount[] = [];
  const unsupportedDelphi: CommandCount[] = [];
  const unsupportedNonDelphi: CommandCount[] = [];

  for (const [cmd, entry] of counts) {
    const item: CommandCount = { cmd, count: entry.count, files: entry.files.size, delphiKnown: entry.delphiKnown };
    if (entry.supported) supportedCommands.push(item);
    else if (entry.delphiKnown) unsupportedDelphi.push(item);
    else unsupportedNonDelphi.push(item);
  }

  supportedCommands.sort(sortDesc);
  unsupportedDelphi.sort(sortDesc);
  unsupportedNonDelphi.sort(sortDesc);

  return {
    totalFiles: files.length,
    totalCommandLines,
    supportedLines,
    supportedPct: totalCommandLines > 0 ? Math.round((supportedLines / totalCommandLines) * 1000) / 10 : 100,
    supportedCommands,
    unsupportedDelphi,
    unsupportedNonDelphi,
  };
}
