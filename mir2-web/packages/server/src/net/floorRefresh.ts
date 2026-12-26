// Not Delphi: the bot window's 刷怪 tab (client ui/botPanel.ts). heroFloor: the floor a player stands on (GET
// /api/bots?by=); refreshFloor: POST /api/dungeon/refresh fills every monster line of that map at once, only on a
// dungeon floor (a map that is not an open overworld map, bots/zones.ts isOpenMap).
import { isOpenMap } from '../bots/zones';
import type { World } from '../game/world';

export interface HeroFloor {
  name: string;
  map: string;
  title: string;
  dungeon: boolean;
  /** Monsters alive on the map and the number its monster lines want. */
  alive: number;
  wanted: number;
}

/** The floor of the online human player with this name, or null (not online, or a bot). */
export function heroFloor(world: World, name: string): HeroFloor | null {
  const p = world.findPlayer(name.trim());
  if (!p || p.bot) return null;
  const map = p.envir.name;
  const c = world.spawner?.floorCounts(map) ?? { alive: 0, wanted: 0, gens: 0 };
  return { name: p.name, map, title: world.data.mapInfo.maps.get(map)?.title ?? map, dungeon: !isOpenMap(map), alive: c.alive, wanted: c.wanted };
}

export interface RefreshResult {
  ok: boolean;
  /** Monsters made. */
  made: number;
  message: string;
}

/** Fills the monster lines of the map the player `name` stands on; says why not outside a dungeon floor. */
export function refreshFloor(world: World, name: string, now: number): RefreshResult {
  const p = world.findPlayer(name.trim());
  const fail = (message: string): RefreshResult => {
    if (p && !p.bot) world.sysMessage(p, message);
    return { ok: false, made: 0, message };
  };
  if (!p || p.bot) return fail('找不到你的角色，请在游戏里打开这个窗口。');
  const map = p.envir.name;
  if (isOpenMap(map)) return fail('你不在地下城层，不能刷新怪物。');
  if (!world.spawner) return fail('服务器没有开启刷怪。');
  if (world.spawner.floorCounts(map).gens === 0) return fail('本层没有怪物刷新点。');
  const made = world.spawner.refillMap(map, now);
  const message = made > 0 ? `已刷新本层怪物：新增 ${made} 只。` : '本层怪物已经是满的，不需要刷新。';
  world.sysMessage(p, message);
  return { ok: true, made, message };
}
