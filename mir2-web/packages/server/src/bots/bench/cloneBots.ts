// Not Delphi: copies a database and clones every bot (BOT_ACCOUNT) `--times` - 1 more times with a digit suffix
// (name + '2', '3', ...), with its items, skills and AI state, so the bench can run 20 000 bots. Read-only on --from.
import path from 'node:path';
import { parseArgs } from 'node:util';
import { DatabaseSync } from 'node:sqlite';
import { REPO_ROOT } from '../../config';
import { BOT_ACCOUNT } from '../botManager';

const { values: a } = parseArgs({
  options: { from: { type: 'string' }, to: { type: 'string' }, times: { type: 'string', default: '4' } },
});
if (!a.from || !a.to) throw new Error('usage: --from <db> --to <copy> [--times 4]');
const to = path.resolve(a.to);
if (to === path.join(REPO_ROOT, 'data', 'mir2.sqlite')) throw new Error('--to must not be the live database');
const src = new DatabaseSync(a.from, { readOnly: true });
src.exec(`VACUUM INTO '${to.replaceAll("'", "''")}'`);
src.close();
const db = new DatabaseSync(to);
const cols = (t: string): string[] => (db.prepare(`PRAGMA table_info(${t})`).all() as { name: string }[]).map((c) => c.name);
const charCols = cols('characters').filter((c) => c !== 'name').join(', ');
db.exec('BEGIN');
db.prepare('CREATE TEMP TABLE orig AS SELECT name FROM characters WHERE account = ?').run(BOT_ACCOUNT);
for (let k = 2; k <= Number(a.times); k++) {
  db.exec(`INSERT INTO characters (name, ${charCols}) SELECT name || '${k}', ${charCols} FROM characters WHERE name IN (SELECT name FROM orig)`);
  db.exec(`INSERT INTO items SELECT make_index + ${k} * 200000000, owner || '${k}', place, slot, std_index, dura, dura_max, bt_value
    FROM items WHERE owner IN (SELECT name FROM orig)`);
  db.exec(`INSERT INTO magics SELECT owner || '${k}', magic_id, slot, level, train, key FROM magics WHERE owner IN (SELECT name FROM orig)`);
  db.exec(`INSERT INTO bot_state SELECT name || '${k}', state FROM bot_state WHERE name IN (SELECT name FROM orig)`);
}
db.exec(`UPDATE meta SET value = (SELECT max(make_index) FROM items) WHERE key = 'item_seq'`);
db.exec('COMMIT');
const count = db.prepare('SELECT count(*) AS n FROM characters WHERE account = ?').get(BOT_ACCOUNT) as { n: number };
console.log(`bots: ${count.n}`);
db.close();
