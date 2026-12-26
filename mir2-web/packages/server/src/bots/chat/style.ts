// Not Delphi: each bot's own way of writing (user request 2026-12-02), fixed from its name like personalityOf, so a
// bot keeps one voice: ending marks, particles, emoticons, 2000s net slang, a few catchphrases and rare typos.
import type { Rand } from './engine';
import { LINE_MAX_BYTES, sayBytes } from './engine';

export interface ChatStyle {
  /** The marks this bot ends lines with (picked at random per line). */
  readonly ends: readonly string[];
  /** Chance (0..100) of a sentence particle before the end mark. */
  readonly particlePct: number;
  /** Chance (0..100) of an emoticon after the line. */
  readonly emoticonPct: number;
  readonly emoticons: readonly string[];
  /** Chance (0..100) of each slang swap (我 -> 偶, 没 -> 米, ...). */
  readonly slangPct: number;
  /** Two catchphrases; one opens or closes a line now and then. */
  readonly catchphrases: readonly string[];
  readonly catchPct: number;
  /** Chance (0..1000) of a typo per line (的 <-> 地 <-> 得, 在 <-> 再). */
  readonly typoPermille: number;
  /** Chance (0..100) of saying a filler line after the main one (a second clause). */
  readonly fillerPct: number;
}

function hash(s: string, salt: number): number {
  let h = 2166136261 ^ salt;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

const END_STYLES: readonly (readonly string[])[] = [
  ['', '', '！'], // plain
  ['！', '！！', '!'], // loud
  ['~', '~~', '～'], // soft
  ['。', '。', ''], // proper
  ['...', '。。。', '…'], // trailing
  ['', '?', '！'], // mixed
  ['!!!', '！！！', '！'], // very loud
];
const PARTICLES = ['啊', '呀', '哈', '嘛', '呢', '哦', '啦', '哇', '咯', '滴'];
const EMOTICON_SETS: readonly (readonly string[])[] = [
  ['^_^', '^^', '^o^', ':)'],
  ['T_T', '囧', '=。=', '-_-|||'],
  ['XD', 'hoho', 'hiahia', '嘿嘿'],
  ['orz', 'Orz', '汗', '晕'],
  ['(*^__^*)', '(^_^)v', 'o(∩_∩)o', '(～o～)'],
  ['hhh', '哈哈哈', '233', '嘻嘻'],
];
const CATCHPHRASES = [
  '偶滴神啊', '我晕', '狂汗', '顶', '哎呀妈呀', '兄弟们', '没天理啊', '爽', '有木有', '不是吧', '牛', '稳住',
  '菜鸟飘过', '路过', '没毛病', '老大们', 'MM们', '强烈鄙视', '无语', '飘过~', '冲冲冲', '嗯哼', '哇塞', '服了',
  '好家伙', '惨', '靠谱', '我去', '真行', '不错不错',
];
/** 2000s net slang swaps (only the first match of each, so lines stay readable). */
const SLANG: readonly [RegExp, string][] = [
  [/我/, '偶'], [/没有/, '米有'], [/的/, '滴'], [/不要/, '表'], [/什么/, '神马'], [/这样/, '酱紫'],
  [/厉害/, '牛'], [/谢谢/, '3Q'], [/喜欢/, '稀饭'], [/知道/, '造'], [/是的/, '是滴'], [/好的/, '好滴'],
];
const TYPOS: readonly [RegExp, string][] = [[/的/, '地'], [/的/, '得'], [/在/, '再'], [/再/, '在'], [/已/, '以']];

const styleCache = new Map<string, ChatStyle>();

/** The style of a bot, fixed by its name. A quiet bot writes plainer lines. */
export function styleOf(name: string, quiet = false): ChatStyle {
  const key = `${name}|${quiet ? 1 : 0}`;
  let s = styleCache.get(key);
  if (s) return s;
  const h = (salt: number, n: number): number => hash(name, salt) % n;
  const c1 = CATCHPHRASES[h(7, CATCHPHRASES.length)];
  const c2 = CATCHPHRASES[(h(7, CATCHPHRASES.length) + 1 + h(8, CATCHPHRASES.length - 1)) % CATCHPHRASES.length];
  s = {
    ends: END_STYLES[h(1, END_STYLES.length)],
    particlePct: quiet ? 5 : [0, 10, 25, 40][h(2, 4)],
    emoticonPct: quiet ? 0 : [0, 0, 8, 15, 30][h(3, 5)],
    emoticons: EMOTICON_SETS[h(4, EMOTICON_SETS.length)],
    slangPct: quiet ? 0 : [0, 0, 0, 15, 35][h(5, 5)],
    catchphrases: [c1, c2],
    catchPct: quiet ? 0 : [0, 5, 10, 18][h(6, 4)],
    typoPermille: [0, 0, 20, 50][h(9, 4)],
    fillerPct: quiet ? 0 : [0, 8, 15, 25][h(10, 4)],
  };
  styleCache.set(key, s);
  return s;
}

const END_MARK = /[！!？?。.~～…]+$/;

/** The line written the bot's way. Keeps it within LINE_MAX_BYTES (drops the extras that do not fit). */
export function applyStyle(line: string, st: ChatStyle, rand: Rand, filler?: () => string | null): string {
  let s = line;
  if (st.slangPct > 0) for (const [re, to] of SLANG) if (rand(100) < st.slangPct) s = s.replace(re, to);
  if (st.typoPermille > 0 && rand(1000) < st.typoPermille) {
    const [re, to] = TYPOS[rand(TYPOS.length)];
    s = s.replace(re, to);
  }
  const m = END_MARK.exec(s);
  let mark = m ? m[0] : '';
  let core = m ? s.slice(0, -mark.length) : s;
  if (filler && rand(100) < st.fillerPct) {
    const f = filler()?.replace(END_MARK, '');
    if (f && sayBytes(`${core}，${f}${mark}`) <= LINE_MAX_BYTES) core += `，${f}`;
  }
  if (!m) {
    if (rand(100) < st.particlePct && /[\u4e00-\u9fff]$/.test(core)) core += PARTICLES[rand(PARTICLES.length)];
    mark = st.ends[rand(st.ends.length)];
  }
  s = core + mark;
  const extras: string[] = [];
  if (rand(100) < st.catchPct) {
    const c = st.catchphrases[rand(st.catchphrases.length)];
    const head = c.replace(END_MARK, '');
    if (rand(2) === 0 && sayBytes(`${head}，${s}`) <= LINE_MAX_BYTES + 4) s = `${head}，${s}`;
    else extras.push(` ${c}`);
  }
  if (rand(100) < st.emoticonPct) extras.push(` ${st.emoticons[rand(st.emoticons.length)]}`);
  for (const e of extras) if (sayBytes(s + e) <= LINE_MAX_BYTES + 4) s += e;
  return s;
}
