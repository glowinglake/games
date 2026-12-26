import { existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { afterEach, describe, expect, it } from 'vitest';
import { backupDatabase } from './backup';
import { Database } from './database';

let dir = '';
afterEach(() => {
  if (dir) rmSync(dir, { recursive: true, force: true });
});

describe('backupDatabase', () => {
  it('copies the database (WAL included) into backups/ and keeps only the newest `keep` copies', () => {
    dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-backup-'));
    const file = path.join(dir, 'mir2.sqlite');
    const db = new Database(file); // WAL mode; left open, so recent rows may still be in the -wal file
    db.createAccount('acc', new Uint8Array(16), new Uint8Array(32), 0);

    const at = (min: number) => new Date(Date.UTC(2026, 10, 19, 12, min, 0));
    const first = backupDatabase(file, 2, at(0))!;
    expect(path.basename(first)).toBe('mir2-20261119-120000.sqlite');
    const copy = new DatabaseSync(first, { readOnly: true });
    expect(copy.prepare('SELECT COUNT(*) AS n FROM accounts').get()).toEqual({ n: 1 });
    copy.close();

    backupDatabase(file, 2, at(1));
    backupDatabase(file, 2, at(2));
    expect(readdirSync(path.join(dir, 'backups')).sort()).toEqual(['mir2-20261119-120100.sqlite', 'mir2-20261119-120200.sqlite']);
    db.close();
  });

  it('keeps its own new copy when other mir2-* files (mir2-preview-*.sqlite) are in backups/, and leaves them', () => {
    dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-backup-'));
    const file = path.join(dir, 'mir2.sqlite');
    new Database(file).close();
    mkdirSync(path.join(dir, 'backups'));
    const others = ['mir2-preview-20261120-034548.sqlite', 'mir2-previous-default.sqlite'];
    for (const f of others) writeFileSync(path.join(dir, 'backups', f), '');
    const made = backupDatabase(file, 1, new Date(Date.UTC(2026, 11, 1, 22, 52, 47)))!;
    expect(readdirSync(path.join(dir, 'backups')).sort()).toEqual([path.basename(made), ...others].sort());
  });

  it('does nothing for :memory:, a missing file, or keep = 0', () => {
    dir = mkdtempSync(path.join(os.tmpdir(), 'mir2-backup-'));
    expect(backupDatabase(':memory:')).toBeNull();
    expect(backupDatabase(path.join(dir, 'none.sqlite'))).toBeNull();
    new Database(path.join(dir, 'x.sqlite')).close();
    expect(backupDatabase(path.join(dir, 'x.sqlite'), 0)).toBeNull();
    expect(existsSync(path.join(dir, 'backups'))).toBe(false);
  });
});
