// Item hint texts: TFrmDlg.GetMouseItemInfo (MirClient/FState.pas:4106-4620) and GetGoldStr (MirClient/ClFunc.pas:99-115).
// The Need codes 4-82 (rebirth, credit, guild, castle, member) need M5/M6 systems; their hint lines are not shown.
import type { Range } from '@mir2/shared/game/combat';
import type { ClientItem } from '@mir2/shared/protocol/bodies';
import { bankersRound } from '@mir2/shared/util/delphi';

export interface ItemHint {
  /** Yellow name. */
  name: string;
  /** White, after the name on the same row. */
  line1: string;
  line2: string;
  /** Red when not useable. */
  line3: string;
  useable: boolean;
}

/** What the hint reads from the player (g_MySelf). */
export interface HintSelf {
  job: number;
  level: number;
  dc: Range;
  mc: Range;
  sc: Range;
}

/** GetDuraStr: Round(dura / 1000) '/' Round(duraMax / 1000) (Delphi Round = banker's rounding). */
export function duraStr(dura: number, duraMax: number, unit = 1000): string {
  return `${bankersRound(dura / unit)}/${bankersRound(duraMax / unit)}`;
}

/** ClFunc.pas:99-115 GetGoldStr: thousands separators. */
export function goldStr(gold: number): string {
  return String(gold).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

const nonZero = (r: Range): boolean => r.lo > 0 || r.hi > 0;
const pair = (r: Range): string => `${r.lo}-${r.hi}`;

/** The Need part of line 3 and the useable flag (Need 0-3; FState.pas:4255-4280). */
function need(it: ClientItem, me: HintSelf): { text: string; ok: boolean } {
  switch (it.need) {
    case 0:
      return { text: `需要等级${it.needLevel}`, ok: me.level >= it.needLevel };
    case 1:
      return { text: `需要攻击力${it.needLevel}`, ok: me.dc.hi >= it.needLevel };
    case 2:
      return { text: `需要魔法力${it.needLevel}`, ok: me.mc.hi >= it.needLevel };
    case 3:
      return { text: `需要精神力${it.needLevel}`, ok: me.sc.hi >= it.needLevel };
    default:
      return { text: '', ok: true };
  }
}

/** GetMouseItemInfo for one item. */
export function itemHint(it: ClientItem, me: HintSelf): ItemHint {
  const w = ` 重量${it.weight}`;
  const h: ItemHint = { name: it.name, line1: '', line2: '', line3: '', useable: true };
  const dura = ` 持久${duraStr(it.dura, it.duraMax)}`;
  const m = it.stdMode;
  if (m === 0) {
    h.line1 = w;
    const ac = it.ac.lo;
    const mac = it.mac.lo;
    const pct = it.shape === 3 ? '%' : '';
    const pre = it.shape === 0 ? '恢复 ' : '立即恢复 ';
    if (it.shape === 0 || it.shape === 1 || it.shape === 3) {
      if (ac > 0 && mac === 0) h.line2 = `${pre}${ac}${pct}生命值`;
      else if (mac > 0 && ac === 0) h.line2 = `${it.shape === 1 ? '立即恢复' : pre}${mac}${pct}魔法值`;
      else if (ac > 0 && mac > 0) h.line2 = `${pre}${ac}${pct}生命值 和 ${mac}${pct}魔法值`;
    }
  } else if (m >= 1 && m <= 3) {
    h.line1 = `重量${it.weight}`;
    if (it.shape === 13 && m === 3) h.line2 = `授予用户 ${it.duraMax} 点经验值`;
  } else if (m === 4) {
    h.line1 = w;
    h.line3 = `需要等级${it.duraMax}`;
    const book = ['武士秘籍', '法师秘籍', '道士秘籍'][it.shape];
    h.useable = false;
    if (book) {
      h.line2 = book;
      h.useable = me.job === it.shape && me.level >= it.duraMax;
    }
  } else if (m === 5 || m === 6) {
    if ((it.reserved & 1) !== 0) h.name = `(*)${it.name}`;
    h.line1 = w + dura;
    if (nonZero(it.dc)) h.line2 += `攻击${pair(it.dc)} `;
    if (nonZero(it.mc)) h.line2 += `魔法${pair(it.mc)} `;
    if (nonZero(it.sc)) h.line2 += `道术${pair(it.sc)} `;
    if (it.source <= -1 && it.source >= -50) h.line2 += `强度+${-it.source} `;
    if (it.source <= -51 && it.source >= -100) h.line2 += `神圣-${-it.source - 50} `;
    if (it.ac.hi > 0) h.line3 += `准确+${it.ac.hi} `;
    if (it.mac.hi > 0) h.line3 += it.mac.hi > 10 ? `攻击速度+${it.mac.hi - 10} ` : `攻击速度-${it.mac.hi} `;
    if (it.ac.lo > 0) h.line3 += `幸运+${it.ac.lo} `;
    if (it.mac.lo > 0) h.line3 += `诅咒+${it.mac.lo} `;
    const n = need(it, me);
    h.line3 += n.text;
    h.useable = n.ok;
  } else if (m === 10 || m === 11) {
    h.line1 = w + dura;
    if (nonZero(it.ac)) h.line2 = `防御${pair(it.ac)} `;
    if (nonZero(it.mac)) h.line2 += `魔御${pair(it.mac)} `;
    if (nonZero(it.dc)) h.line2 += `攻击${pair(it.dc)} `;
    if (nonZero(it.mc)) h.line2 += `魔法${pair(it.mc)} `;
    if (nonZero(it.sc)) h.line2 += `道术${pair(it.sc)}`;
    if ((it.source & 0xff) > 0) h.line3 += `幸运+${it.source & 0xff} `;
    if (((it.source >> 8) & 0xff) > 0) h.line3 += `诅咒+${(it.source >> 8) & 0xff} `;
    const n = need(it, me);
    h.line3 += n.text;
    h.useable = n.ok;
  } else if ([15, 19, 20, 21, 22, 23, 24, 26, 51, 52, 53, 54, 62, 63, 64].includes(m)) {
    h.line1 = w + dura;
    if (m === 19 || m === 53) {
      if (nonZero(it.ac)) h.line2 += `魔法躲避+${it.ac.hi}0% `;
      if (it.mac.lo > 0) h.line2 += `诅咒+${it.mac.lo} `;
      if (it.mac.hi > 0) h.line2 += `幸运+${it.mac.hi} `;
    } else if (m === 20 || m === 24 || m === 52) {
      if (nonZero(it.ac)) h.line2 += `准确+${it.ac.hi} `;
      if (nonZero(it.mac)) h.line2 += `敏捷+${it.mac.hi} `;
    } else if (m === 21 || m === 54) {
      if (it.ac.hi > 0) h.line2 += `体力恢复+${it.ac.hi}0% `;
      if (it.mac.hi > 0) h.line2 += `魔法恢复+${it.mac.hi}0% `;
      if (it.ac.lo > 0) h.line2 += `攻击速度+${it.ac.lo} `;
      if (it.mac.lo > 0) h.line2 += `攻击速度-${it.mac.lo} `;
    } else if (m === 23) {
      if (it.ac.hi > 0) h.line2 += `毒物躲避+${it.ac.hi}0% `;
      if (it.mac.hi > 0) h.line2 += `中毒恢复+${it.mac.hi}0% `;
      if (it.ac.lo > 0) h.line2 += `攻击速度+${it.ac.lo} `;
      if (it.mac.lo > 0) h.line2 += `攻击速度-${it.mac.lo} `;
    } else if (m === 62) {
      if (it.ac.hi > 0) h.line2 += `手执负重+${it.ac.hi} `;
      if (it.mac.hi > 0) h.line2 += `装备负重+${it.mac.hi} `;
      if (it.mac.lo > 0) h.line2 += `背包负重+${it.mac.lo} `;
    } else if (m === 63) {
      if (it.ac.lo > 0) h.line2 += `体力恢复+${it.ac.lo} `;
      if (it.ac.hi > 0) h.line2 += `魔法恢复+${it.ac.hi} `;
      if (it.mac.lo > 0) h.line2 += `诅咒+${it.mac.lo} `;
      if (it.mac.hi > 0) h.line2 += `运气+${it.mac.hi} `;
    } else {
      if (nonZero(it.ac)) h.line2 += `防御${pair(it.ac)} `;
      if (nonZero(it.mac)) h.line2 += `魔御${pair(it.mac)} `;
    }
    if (nonZero(it.dc)) h.line2 += `攻击${pair(it.dc)} `;
    if (nonZero(it.mc)) h.line2 += `魔法${pair(it.mc)} `;
    if (nonZero(it.sc)) h.line2 += `道术${pair(it.sc)} `;
    if (it.source <= -1 && it.source >= -50) h.line2 += `幸运+${-it.source}`;
    if (it.source <= -51 && it.source >= -100) h.line2 += `诅咒-${-it.source - 50}`;
    const n = need(it, me);
    h.line3 += n.text;
    h.useable = n.ok;
  } else if (m === 25) {
    h.line1 = w;
    h.line2 = `数量${duraStr(it.dura, it.duraMax, 100)}`;
  } else if (m === 30) {
    h.line1 = w + dura;
  } else if (m === 40) {
    h.line1 = `${w} 品质${duraStr(it.dura, it.duraMax)}`;
  } else if (m === 42) {
    h.line1 = `${w} 合成物品`;
  } else if (m === 43) {
    h.line1 = `${w} 纯度${bankersRound(it.dura / 1000)}`;
  } else {
    h.line1 = w;
  }
  return h;
}
