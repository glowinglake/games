// A copy of the database at each server start (not Delphi; the Delphi servers keep their own DB tools).
// `VACUUM INTO` writes one consistent file, also while a WAL file exists. Old copies past `keep` are removed.
import { existsSync, mkdirSync, readdirSync, rmSync } from 'node:fs';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';

export const DEFAULT_BACKUP_KEEP = 10;

/** Returns the new backup file, or null when there is nothing to copy (no file yet, `:memory:`, or keep = 0). */
export function backupDatabase(dbPath: string, keep = DEFAULT_BACKUP_KEEP, now = new Date()): string | null {
  if (keep <= 0 || dbPath === ':memory:' || !existsSync(dbPath)) return null;
  const dir = path.join(path.dirname(dbPath), 'backups');
  mkdirSync(dir, { recursive: true });
  const base = path.basename(dbPath, path.extname(dbPath));
  const stamp = now.toISOString().replace(/[-:]/g, '').replace('T', '-').slice(0, 15);
  let file = path.join(dir, `${base}-${stamp}.sqlite`);
  for (let n = 2; existsSync(file); n++) file = path.join(dir, `${base}-${stamp}-${n}.sqlite`);
  const db = new DatabaseSync(dbPath);
  try {
    db.prepare('VACUUM INTO ?').run(file);
  } finally {
    db.close();
  }
  // Only this function's own copies (<base>-YYYYMMDD-HHMMSS[-n].sqlite). Other files such as mir2-preview-*.sqlite sort
  // after them by name and made each new backup the first one deleted (2026-12-01: no backup was kept).
  const own = new RegExp(`^${base.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}-\\d{8}-\\d{6}(-\\d+)?\\.sqlite$`);
  const mine = readdirSync(dir).filter((f) => own.test(f)).sort();
  for (const old of mine.slice(0, Math.max(0, mine.length - keep))) rmSync(path.join(dir, old));
  return file;
}
