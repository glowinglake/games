// On-disk locations used by the asset CLIs. `source/` is git-ignored.
import path from 'node:path';
import { libraryPrefix } from './archive';

export const ASSETS_PKG = path.resolve(import.meta.dirname, '..');
export const REPO_ROOT = path.resolve(ASSETS_PKG, '..', '..');
export const SOURCE_DIR = path.join(ASSETS_PKG, 'source');
export const RAR_PATH = path.join(SOURCE_DIR, 'shanda.rar');
export const RAR_LIST_PATH = path.join(SOURCE_DIR, 'shanda-list.txt');
export const SHANDA_DIR = path.join(SOURCE_DIR, 'shanda');
export function libraryDataDir(lib: string): string {
  return path.join(SHANDA_DIR, libraryPrefix(lib));
}
export const GEEM2_DIR = path.join(SOURCE_DIR, 'geem2');
export const GEEM2_MAP_DIR = path.join(GEEM2_DIR, 'Map');
export const PUBLIC_ASSETS = path.join(REPO_ROOT, 'packages', 'client', 'public', 'assets');
