// Learned skills on the server: TPlayObject.ReadBook (ObjBase.pas:23443-23477), SendAddMagic / SendUseMagic
// (23496-23505, 16963-16982), ClientChangeMagicKey (17506-17519), TrainSkill + CheckMagicLevelup (21815-21848) and the
// SM_MAGIC_LVEXP message (RM_MAGIC_LVEXP, 5829-5836).
import { checkMagicLevelUp, JOB_ANY, MAX_MAGICS, canTrain, type MagicDef, type UserMagic } from '@mir2/shared/game/magic';
import type { StdItem } from '@mir2/shared/game/items';
import { encodeClientMagic, encodeMagicList, type ClientMagic } from '@mir2/shared/protocol/bodies';
import { makeMessage, type GameMessage } from '@mir2/shared/protocol/codec';
import { SM_ADDMAGIC, SM_MAGIC_LVEXP, SM_SENDMYMAGIC } from '@mir2/shared/protocol/idents';
import { hiWord, loWord } from '@mir2/shared/util/delphi';
import type { GameContext } from './context';
import type { Player } from './player';

/** CheckMagicLevelup: SendUpdateDelayMsg(RM_MAGIC_LVEXP, ..., 800) after a level-up (ObjBase.pas:21842). */
export const LVEXP_LEVELUP_DELAY_MS = 800;
/** Magic.pas:726: SM_MAGIC_LVEXP 1000 ms after a plain train gain of a spell. */
export const LVEXP_SPELL_DELAY_MS = 1000;
/** ObjBase.pas:22301 and later: 3000 ms after a plain train gain of a warrior skill. */
export const LVEXP_MELEE_DELAY_MS = 3000;

/** TClientMagic: the hotkey, level, training points and the whole row (the client reads everything from Def). */
export function toClientMagic(def: MagicDef, m: UserMagic): ClientMagic {
  return { key: m.key, level: m.level, curTrain: m.train, def };
}

/** SM_SENDMYMAGIC at logon (RM_SENDMYMAGIC, ObjBase.pas:16573): Series = count. Sent also when empty (deviation). */
export function sendMyMagicMessage(p: Player): GameMessage {
  const list = p.magics.flatMap((m) => {
    const def = p.magicDef(m.id);
    return def ? [toClientMagic(def, m)] : [];
  });
  return makeMessage(SM_SENDMYMAGIC, { series: list.length }, encodeMagicList(list));
}

/** SM_MAGIC_LVEXP: Recog magic id, Param level, Tag/Series lo/hi of the training points (ObjBase.pas:5829-5836). */
export function magicLvExpMessage(m: UserMagic): GameMessage {
  return makeMessage(SM_MAGIC_LVEXP, { recog: m.id, param: m.level, tag: loWord(m.train), series: hiWord(m.train) });
}

/**
 * ReadBook: FindMagic(item name) (the first row with that name; the hero copies are not loaded); refused silently when
 * the skill is known, the job does not match (99 = any) or the level is below NeedL1. The new skill has level 0,
 * 0 points and no key; RecalcAbilitys, then SM_ADDMAGIC (Series 1). HOWMANYMAGICS (20) is the client list size.
 */
export function readBook(ctx: GameContext, p: Player, std: StdItem): boolean {
  const def = ctx.data.magicByName.get(std.name);
  if (!def) return false;
  if (p.getMagic(def.id)) return false;
  if (def.job !== JOB_ANY && def.job !== p.job) return false;
  if (p.level < def.needLevel[0]) return false;
  if (p.magics.length >= MAX_MAGICS) return false;
  const m: UserMagic = { id: def.id, level: 0, train: 0, key: 0 };
  p.magics.push(m);
  p.recalcAbility();
  p.send(makeMessage(SM_ADDMAGIC, { series: 1 }, encodeClientMagic(toClientMagic(def, m))));
  return true;
}

/** ClientChangeMagicKey: sets the key of the skill (the client clears the same key on other skills itself). No answer. */
export function clientChangeMagicKey(p: Player, magicId: number, key: number): void {
  const m = p.getMagic(magicId);
  if (m) m.key = key & 0xff;
}

/**
 * Training after a successful use (Magic.pas:723-729; warrior hits ObjBase.pas:22290-22390): when canTrain, add the
 * points; a level-up sends SM_MAGIC_LVEXP after 800 ms, a plain gain after `plainDelayMs`. Returns true on a level-up.
 * Delphi does not RecalcAbilitys here: a passive accuracy bonus follows at the next recalculation.
 */
export function trainMagic(ctx: GameContext, p: Player, m: UserMagic, points: number, plainDelayMs: number, now: number): boolean {
  const def = p.magicDef(m.id);
  if (!def || !canTrain(def, m, p.level)) return false;
  m.train += points;
  const up = checkMagicLevelUp(def, m);
  const msg = magicLvExpMessage(m);
  ctx.later(now + (up ? LVEXP_LEVELUP_DELAY_MS : plainDelayMs), () => {
    if (!p.ghost) p.send(msg);
  });
  return up;
}
