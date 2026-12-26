// Server constants. Delphi/GeeM2 sources in comments.
import path from 'node:path';

export const REPO_ROOT = path.resolve(import.meta.dirname, '..', '..', '..');
/** The server reads GeeM2 maps from the asset source folder (git-ignored; npm run assets:fetch fills it). */
export const DEFAULT_MAP_DIR = path.join(REPO_ROOT, 'packages', 'assets', 'source', 'geem2', 'Map');
/** GeeM2 game data (GEEM2.db, Exps.ini, Envir/mongen.txt, Envir/MonItems/); npm run assets:fetch fills it. */
export const DEFAULT_DATA_DIR = path.join(REPO_ROOT, 'packages', 'assets', 'source', 'geem2');
export const DEFAULT_DB_PATH = path.join(REPO_ROOT, 'data', 'mir2.sqlite');

/**
 * A path from an env variable (MIR2_DB, MIR2_MAP_DIR, MIR2_DATA_DIR). npm runs the server inside packages/server, so a
 * relative path is resolved from the folder where `npm start` was typed (npm's INIT_CWD), not from packages/server
 * (there a relative MIR2_DB made a new, empty save file and the accounts seemed gone).
 */
export function userPath(p: string, env: NodeJS.ProcessEnv = process.env, cwd: string = process.cwd()): string {
  if (p === ':memory:' || path.isAbsolute(p)) return p;
  return path.resolve(env.INIT_CWD ?? cwd, p);
}
export const DEFAULT_PORT = 7000;
/** Fixed 20 ms tick (50 Hz; keeps headroom at high bot counts while timers stay in wall-clock ms). */
export const TICK_MS = 20;
/** m_dwCheckDupObjTick (ObjBase.pas:6446-6449): GetHomePoint runs every 3 s. */
export const HOME_POINT_INTERVAL_MS = 3_000;
export const SERVER_NAME = 'mir2-web';

/** GeeM2 !setup.txt:81-83 HomeMap/HomeX/HomeY (Delphi defaults M2Share.pas:1690-1692 are the same). */
export const HOME = { map: '0', x: 289, y: 618 } as const;

/** GeeM2 !setup.txt:998-1000 (keys read by M2Share.pas:10629-10639). */
export const WALK_INTERVAL_MS = 400;
export const RUN_INTERVAL_MS = 400;
export const TURN_INTERVAL_MS = 100;
/** GeeM2 !setup.txt:985-987 MaxRunMsgCount/MaxWalkMsgCount/MaxTurnMsgCount. */
export const MAX_RUN_MSG_COUNT = 1;
export const MAX_WALK_MSG_COUNT = 1;
export const MAX_TURN_MSG_COUNT = 1;
/** GeeM2 !setup.txt:993 DropOverSpeed. */
export const DROP_OVER_SPEED_MS = 10;

/** GeeM2 !setup.txt:996 HitIntervalTime (Delphi default 900, M2Share.pas:2117). Without items m_nHitSpeed = 0. */
export const HIT_INTERVAL_MS = 520;
/** M2Share.pas:2170 ClientConf.btItemSpeed (ItemSpeedTime; GeeM2 has no key): ms per point of item hit speed. */
export const ITEM_SPEED = 25;
/** GeeM2 !setup.txt:983 MaxHitMsgCount. */
export const MAX_HIT_MSG_COUNT = 1;
/** M2Share.pas:2105 nMaxSpellMsgCount (no GeeM2 key). */
export const MAX_SPELL_MSG_COUNT = 1;
/** GeeM2 !setup.txt:1007-1010 ActionIntervalTime, WalkHitIntervalTime, RunHitIntervalTime: all 200 ms. */
export const ACTION_INTERVAL_MS = 200;
/** GeeM2 !setup.txt:1015 StruckTime (DisableStruck=0): actions wait this long after being struck. */
export const STRUCK_TIME_MS = 100;
/** ObjBase.pas:15291 TPlayObject m_nRunTime; ObjMon.pas:256 TMonster m_nRunTime. */
export const OBJECT_RUN_MS = 250;
/** GeeM2 !setup.txt:134, 139 HealthFillTime 450 and SpellFillTime 800 (units of 20 ms; Delphi 300/800). */
export const HEALTH_FILL_TIME = 450;
export const SPELL_FILL_TIME = 800;

/** ObjBase.pas:15294 player m_nViewRange; GeeM2 !setup.txt:295 SendRefMsgRange=12. */
export const VIEW_RANGE = 12;
/** ObjBase.pas:15292 player search interval. */
export const SEARCH_INTERVAL_MS = 1000;

/** Spec section 6: every character is saved on logout and every 5 minutes (Delphi saves every 10 min). */
export const SAVE_INTERVAL_MS = 5 * 60 * 1000;
/** How often expired floor items are removed on all maps (items near a player also expire in its view scan). */
export const SWEEP_INTERVAL_MS = 10_000;

/** Largest WebSocket frame the server accepts (the largest real batch is a few hundred bytes). */
export const MAX_PAYLOAD_BYTES = 64 * 1024;
/** Most actions waiting in one player's queue; more are dropped (like DropOverSpeed, GeeM2 !setup.txt:993). */
export const MAX_QUEUED_ACTIONS = 32;

/** LoginSrv/LMain.pas:1209-1225: 5 wrong passwords lock the account for 60 s. */
export const LOGIN_LOCK_ERRORS = 5;
export const LOGIN_LOCK_MS = 60000;
