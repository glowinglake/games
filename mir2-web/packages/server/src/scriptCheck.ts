// Analyzes GeeM2 Market_Def and Npc_def script command coverage for M5 (Spec section 8).
// Usage: npm run scripts:check  (override dir with MIR2_DATA_DIR=/path/to/geem2)
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { CLIENT_MAPS } from '@mir2/shared/assets/clientLibraries';
import { parseMerchantTxt, parseNpcsTxt } from '@mir2/shared/game/mapInfo';
import { analyzeScriptCoverage, type ScriptCoverageReport } from '@mir2/shared/game/npcScript';
import { DEFAULT_DATA_DIR, userPath } from './config';
import { resolveEnvirPath, SKIP_NPC_NAMES } from './data/gameData';

interface LoadedScriptFile {
  key: string;
  name: string;
  isMerchant: boolean;
  text: string;
}

function walkScriptFiles(rootDir: string | null, isMerchant: boolean): LoadedScriptFile[] {
  const out: LoadedScriptFile[] = [];
  if (!rootDir || !existsSync(rootDir)) return out;
  const walk = (dir: string, prefix: string): void => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      if (entry.name.endsWith('.part')) continue;
      const rel = prefix ? `${prefix}/${entry.name}` : entry.name;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full, rel);
      } else if (entry.isFile() && entry.name.toLowerCase().endsWith('.txt')) {
        const key = rel.slice(0, -4).toLowerCase();
        out.push({ key, name: rel, isMerchant, text: readFileSync(full, 'utf8') });
      }
    }
  };
  walk(rootDir, '');
  return out;
}

function isHeroScriptName(name: string): boolean {
  return [...SKIP_NPC_NAMES].some((skip) => name.includes(skip)) || name.includes('英雄');
}

function collectTownActiveFiles(
  envirDir: string,
  marketFiles: readonly LoadedScriptFile[],
  npcFiles: readonly LoadedScriptFile[],
): LoadedScriptFile[] {
  const townSet = new Set<string>(CLIENT_MAPS);
  const marketByKey = new Map(marketFiles.map((f) => [f.key, f]));
  const npcByKey = new Map(npcFiles.map((f) => [f.key, f]));
  const picked = new Map<string, LoadedScriptFile>();

  const merchantFile = resolveEnvirPath(envirDir, 'Merchant.txt', 'merchant.txt');
  const npcsFile = resolveEnvirPath(envirDir, 'Npcs.txt', 'npcs.txt');

  if (merchantFile && existsSync(merchantFile)) {
    for (const m of parseMerchantTxt(readFileSync(merchantFile, 'utf8'))) {
      if (!townSet.has(m.map) || SKIP_NPC_NAMES.has(m.name) || SKIP_NPC_NAMES.has(m.script)) continue;
      if (isHeroScriptName(m.name) || isHeroScriptName(m.script)) continue;
      const key = `${m.script}-${m.map}`.toLowerCase();
      const hit = marketByKey.get(key);
      if (hit) picked.set(`m:${key}`, hit);
    }
  }
  if (npcsFile && existsSync(npcsFile)) {
    for (const n of parseNpcsTxt(readFileSync(npcsFile, 'utf8'))) {
      if (!townSet.has(n.map) || SKIP_NPC_NAMES.has(n.name)) continue;
      if (isHeroScriptName(n.name)) continue;
      const key = `${n.name}-${n.map}`.toLowerCase();
      const hit = npcByKey.get(key);
      if (hit) picked.set(`n:${key}`, hit);
    }
  }

  // Fallback when Merchant.txt / Npcs.txt are absent: match top-level `*-<townMap>.txt` non-hero scripts.
  if (picked.size === 0) {
    for (const f of [...marketFiles, ...npcFiles]) {
      if (f.key.includes('/') || isHeroScriptName(f.key)) continue;
      const dash = f.key.lastIndexOf('-');
      if (dash >= 0 && townSet.has(f.key.slice(dash + 1))) {
        picked.set(`${f.isMerchant ? 'm' : 'n'}:${f.key}`, f);
      }
    }
  }
  return [...picked.values()];
}

function printReport(label: string, r: ScriptCoverageReport): void {
  const unsupported = [...r.unsupportedDelphi, ...r.unsupportedNonDelphi].sort((a, b) => b.count - a.count);
  console.log(
    `${label}: ${r.totalFiles} files, ${r.totalCommandLines} command lines, ` +
    `${r.supportedLines} supported (${r.supportedPct.toFixed(1)}%)`,
  );
  if (unsupported.length > 0) {
    const top = unsupported.slice(0, 12).map((c) => `${c.cmd}(${c.count}${c.delphiKnown ? '' : ',non-delphi'})`).join(', ');
    console.log(`  top unsupported: ${top}`);
  }
}

const dir = userPath(process.env.MIR2_DATA_DIR ?? DEFAULT_DATA_DIR);
const envirDir = path.join(dir, 'Envir');
const marketDir = resolveEnvirPath(envirDir, 'Market_Def', 'market_def');
const npcDir = resolveEnvirPath(envirDir, 'Npc_def', 'npc_def');

if (!marketDir && !npcDir) {
  console.log(`scripts:check: no Market_Def or Npc_def found in ${envirDir} (source data not fetched yet)`);
  process.exit(0);
}

const marketFiles = walkScriptFiles(marketDir, true);
const npcFiles = walkScriptFiles(npcDir, false);
const allFiles = [...marketFiles, ...npcFiles];

if (allFiles.length === 0) {
  console.log(`scripts:check: no .txt scripts found under ${envirDir}`);
  process.exit(0);
}

const fullReport = analyzeScriptCoverage(allFiles);
const townFiles = collectTownActiveFiles(envirDir, marketFiles, npcFiles);
const townReport = analyzeScriptCoverage(townFiles);

printReport('ALL scripts     ', fullReport);
printReport('TOWN non-hero   ', townReport);

const activePct = townReport.totalFiles > 0 ? townReport.supportedPct : fullReport.supportedPct;
process.exit(activePct >= 95 ? 0 : 1);
