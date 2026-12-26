// The CharacterState of a saved character (session login and AI bots use the same load).
import type { CharacterState } from '../game/player';
import type { SavedPosition } from '../game/world';
import type { CharacterRow, Database } from './database';

export function loadCharacterState(db: Database, ch: CharacterRow): { state: CharacterState; pos: SavedPosition } {
  return {
    state: {
      name: ch.name, account: ch.account, job: ch.job, sex: ch.sex, hair: ch.hair, level: ch.level, exp: ch.exp,
      gold: ch.gold, hp: ch.hp, mp: ch.mp, incHealth: ch.incHealth, incSpell: ch.incSpell, bag: db.listBag(ch.name), useItems: db.listUseItems(ch.name),
      magics: db.listMagics(ch.name), storage: db.listStorage(ch.name), questFlags: ch.questFlags, allowGroup: ch.allowGroup,
      pkPoint: ch.pkPoint, attackMode: ch.attackMode, allowGuild: ch.allowGuild, allowDeal: ch.allowDeal, banGuildChat: ch.banGuildChat,
      ...(ch.home ? { home: ch.home } : {}),
    },
    pos: { map: ch.map, x: ch.x, y: ch.y, dir: ch.dir },
  };
}
