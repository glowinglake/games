// Not Delphi: extracts player-reachable NPC/merchant MAPMOVE teleports from loaded GameData scripts so AI bots can
// travel via city teleporters (传送员), veterans (老兵), 苍月岛水手, 幻境使者, 幻境向导, etc.
import { parseNpcScript, type ParsedScript } from '@mir2/shared/game/npcScript';
import type { GameData } from '../data/gameData';
import { DEFAULT_SAFE_ZONES } from '../game/pk';
import type { RouteEdge } from './path';

const ALLOWED_CONDS = new Set(['CHECKGOLD', 'CHECKLEVEL', 'CHECKLEVELEX']);

/** Default landing cell for single-argument `MAP <dst>` script commands (town safe zones only, skipping indoor shops/quests). */
const MAP_LANDINGS: ReadonlyMap<string, { x: number; y: number }> = (() => {
  const m = new Map<string, { x: number; y: number }>();
  for (const z of DEFAULT_SAFE_ZONES) if (!m.has(z.map)) m.set(z.map, { x: z.x, y: z.y });
  return m;
})();

/** Labels reachable from [@main] via GOTO (in actions/elseActions) and <caption/@label> links (in say/elseSay). */
function reachableLabels(parsed: ParsedScript): Set<string> {
  const seen = new Set<string>();
  const q: string[] = [];
  const push = (lbl: string): void => {
    const k = lbl.toLowerCase();
    if (!seen.has(k) && parsed.byLabel.has(k)) {
      seen.add(k);
      q.push(k);
    }
  };
  push('@main');
  for (let qi = 0; qi < q.length; qi++) {
    const rec = parsed.byLabel.get(q[qi]);
    if (!rec) continue;
    for (const proc of rec.procedures) {
      for (const act of proc.actions) {
        if (act.cmd.toUpperCase() === 'GOTO' && act.params[0]) push(act.params[0]);
      }
      for (const act of proc.elseActions) {
        if (act.cmd.toUpperCase() === 'GOTO' && act.params[0]) push(act.params[0]);
      }
      for (const m of proc.say.matchAll(/\/(@[^>\s\\]+)/g)) push(m[1]);
      for (const m of proc.elseSay.matchAll(/\/(@[^>\s\\]+)/g)) push(m[1]);
    }
  }
  return seen;
}

/**
 * Scans all loaded NPCs and merchants for player-reachable `MAPMOVE dst x y` transitions whose conditions only check
 * gold or level (skipping item/quest/instance-gated teleports).
 */
export function collectNpcTeleports(
  data: Pick<GameData, 'mapInfo' | 'npcs' | 'npcScripts' | 'merchants' | 'marketScripts'>,
): RouteEdge[] {
  const best = new Map<string, RouteEdge>();
  const scan = (srcMap: string, sx: number, sy: number, raw: string | undefined, isMerchant: boolean): void => {
    if (!raw) return;
    const parsed = parseNpcScript(raw, isMerchant);
    const reach = reachableLabels(parsed);
    for (const rec of parsed.records) {
      if (!reach.has(rec.label.toLowerCase())) continue;
      for (const proc of rec.procedures) {
        if (proc.conditions.some((c) => !ALLOWED_CONDS.has(c.cmd.toUpperCase()))) continue;
        let minLevel = 0;
        let goldCost = 0;
        let condOk = true;
        for (const c of proc.conditions) {
          const cmd = c.cmd.toUpperCase();
          if (cmd === 'CHECKGOLD') goldCost = Math.max(goldCost, Number(c.params[0]) || 0);
          else if (cmd === 'CHECKLEVEL') minLevel = Math.max(minLevel, Number(c.params[0]) || 0);
          else if (cmd === 'CHECKLEVELEX') {
            const op = c.params[0];
            const lv = Number(c.params[1]) || 0;
            if (op === '>') minLevel = Math.max(minLevel, lv + 1);
            else if (op === '>=') minLevel = Math.max(minLevel, lv);
            else condOk = false;
          }
        }
        if (!condOk) continue;
        for (const act of proc.actions) {
          const acmd = act.cmd.toUpperCase();
          let dstMap = '';
          let dx = NaN;
          let dy = NaN;
          if (acmd === 'MAPMOVE' && act.params.length >= 3) {
            dstMap = act.params[0];
            dx = Number(act.params[1]);
            dy = Number(act.params[2]);
          } else if (acmd === 'MAP' && act.params.length >= 1) {
            dstMap = act.params[0];
            const land = MAP_LANDINGS.get(dstMap);
            if (!land) continue;
            dx = land.x;
            dy = land.y;
          } else {
            continue;
          }
          if (!dstMap || dstMap === srcMap || dstMap.includes('<')) continue;
          if (!Number.isInteger(dx) || !Number.isInteger(dy)) continue;
          if (!data.mapInfo.maps.has(dstMap)) continue;
          const key = `${srcMap}:${sx}:${sy}>${dstMap}:${dx}:${dy}:${minLevel}`;
          const prev = best.get(key);
          if (!prev || goldCost < (prev.goldCost ?? 0)) {
            best.set(key, { srcMap, sx, sy, dstMap, dx, dy, npcTeleport: true, minLevel, goldCost });
          }
        }
      }
    }
  };
  for (const n of data.npcs) scan(n.map, n.x, n.y, data.npcScripts.get(`${n.name}-${n.map}`.toLowerCase()), false);
  for (const m of data.merchants) scan(m.map, m.x, m.y, data.marketScripts.get(`${m.script}-${m.map}`.toLowerCase()), true);
  return [...best.values()];
}
