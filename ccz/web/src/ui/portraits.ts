/**
 * Portrait asset resolver mapping unit IDs and Chinese speaker names to
 * original historical painted portraits in public/assets/portraits/.
 */
import type { Unit } from '../core/types';

const PORTRAIT_BY_ID: Record<string, string> = {
  'cao-cao': 'cao-cao',
  'xiahou-dun': 'xiahou-dun',
  'xiahou-yuan': 'xiahou-yuan',
  'cao-ren': 'cao-ren',
  'cao-hong': 'cao-hong',
  'yue-jin': 'yue-jin',
  'li-dian': 'li-dian',
  'dian-wei': 'dian-wei',
  'xun-yu': 'xun-yu',
  'xu-shao': 'xu-shao',
  'huangfu-song': 'huangfu-song',
  'zhu-jun': 'zhu-jun',
  'sun-jian': 'sun-jian',
  'liu-bei': 'liu-bei',
  'guan-yu': 'guan-yu',
  'guan-yu-enemy': 'guan-yu',
  'zhang-fei': 'zhang-fei',
  'zhang-liang': 'zhang-liang',
  'zhang-bao': 'zhang-bao',
  'hua-xiong': 'hua-xiong',
  'lv-bu': 'lv-bu',
  'dong-zhuo': 'dong-zhuo',
  'li-ru': 'li-ru',
  'xu-rong': 'xu-rong',
  'guan-hai': 'guan-hai',
  'tao-qian': 'tao-qian',
  'huangjin-soldier': 'zhang-liang',
  'dongzhuo-soldier': 'xu-rong',
  'xiliang-cavalry': 'hua-xiong',
  'xuzhou-soldier': 'soldier-han',
  'li-jue': 'xu-rong',
  'guo-si': 'hua-xiong',
};

const PORTRAIT_BY_SPEAKER: Record<string, string> = {
  曹操: 'cao-cao',
  夏侯惇: 'xiahou-dun',
  夏侯渊: 'xiahou-yuan',
  曹仁: 'cao-ren',
  曹洪: 'cao-hong',
  乐进: 'yue-jin',
  李典: 'li-dian',
  典韦: 'dian-wei',
  荀彧: 'xun-yu',
  许劭: 'xu-shao',
  皇甫嵩: 'huangfu-song',
  朱儁: 'zhu-jun',
  孙坚: 'sun-jian',
  刘备: 'liu-bei',
  关羽: 'guan-yu',
  张飞: 'zhang-fei',
  张梁: 'zhang-liang',
  张宝: 'zhang-bao',
  华雄: 'hua-xiong',
  吕布: 'lv-bu',
  董卓: 'dong-zhuo',
  李儒: 'li-ru',
  徐荣: 'xu-rong',
  管亥: 'guan-hai',
  陶谦: 'tao-qian',
};

function portraitPath(fileId: string): string {
  const base = (import.meta as unknown as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? './';
  return `${base}assets/portraits/${fileId}.jpg`;
}

export function unitPortraitUrl(unit: Pick<Unit, 'defId' | 'faction'>): string {
  const mapped = PORTRAIT_BY_ID[unit.defId];
  if (mapped) return portraitPath(mapped);
  if (unit.faction === 'cao') return portraitPath('soldier-wei');
  if (unit.faction === 'ally') return portraitPath('soldier-han');
  return portraitPath('xu-rong');
}

export function portraitUrlByDefId(defId: string, faction: 'cao' | 'ally' | 'enemy' = 'cao'): string {
  const mapped = PORTRAIT_BY_ID[defId];
  if (mapped) return portraitPath(mapped);
  if (faction === 'cao') return portraitPath('soldier-wei');
  if (faction === 'ally') return portraitPath('soldier-han');
  return portraitPath('xu-rong');
}

export function speakerPortraitUrl(speaker?: string, speakerUnit?: string): string | null {
  if (speakerUnit && PORTRAIT_BY_ID[speakerUnit]) {
    return portraitPath(PORTRAIT_BY_ID[speakerUnit]);
  }
  if (speaker && PORTRAIT_BY_SPEAKER[speaker]) {
    return portraitPath(PORTRAIT_BY_SPEAKER[speaker]);
  }
  return null;
}
