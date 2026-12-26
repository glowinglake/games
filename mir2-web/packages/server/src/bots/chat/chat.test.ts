// The bot chat engine, styles, line memory and replies (user request 2026-12-02: far more varied bot chat).
import { describe, expect, it } from 'vitest';
import { createRng } from '@mir2/shared/util/rng';
import { canUse, compose, expand, LINE_MAX_BYTES, sayBytes, varsOf } from './engine';
import { LINES, PHRASES, type ChatKind } from './lines';
import { answerFor, whisperKind } from './replies';
import { applyStyle, styleOf } from './style';
import { MAP_MEMORY_MS, OWN_MEMORY, RecentLines, Talker } from './talker';

const rng = (seed = 1) => {
  const r = createRng(seed);
  return (n: number) => r.random(n);
};

/** Every variable any template uses, with a long-ish value (so the length checks are real). */
const ALL_VARS = {
  here: '盟重省', map: '祖玛寺庙五层', level: 48, next: 50, item: '天龙神型夺命剑', skill: '烈火剑法', guild: '征战天下', chief: '龙哥',
  name: '张三丰', mon: '祖玛卫士', boss: '祖玛教主', gold: 123, castle: '征战天下', town: '盟重土城', route: '盟重省→幻境一层→…→幻境十层',
  price: 35, potion: '金创药(中量)', time: 21, askMap: '赤月峡谷北入口', speaker: '李四', hp: 12, count: 3, tod: '晚上好',
};

describe('engine', () => {
  it('expands choices, nested choices, optional parts, phrase sets and variables', () => {
    const r = rng();
    const seen = new Set<string>();
    for (let i = 0; i < 200; i++) seen.add(expand('{a|b{c|d}}[e]@x$v', r, { v: 'V' }, { x: ['1', '2'] }));
    expect([...seen].every((s) => /^(a|bc|bd)e?[12]V$/.test(s))).toBe(true);
    expect(seen.size).toBe(12);
  });

  it('uses a template only when all its variables are given', () => {
    expect(varsOf('去$map找$name')).toEqual(['map', 'name']);
    expect(canUse('去$map', { map: '比奇' })).toBe(true);
    expect(canUse('去$map', {})).toBe(false);
    expect(compose(['去$map', '走'], rng(), {}, {})).toBe('走');
    expect(compose(['去$map'], rng(), {}, {})).toBeNull();
  });

  it('every kind writes lines within the say limit, with no syntax or variable left over', () => {
    const r = rng(3);
    for (const kind of Object.keys(LINES) as ChatKind[]) {
      for (const t of LINES[kind]) {
        for (let i = 0; i < 20; i++) {
          const s = expand(t, r, ALL_VARS, PHRASES);
          expect(s, `${kind}: ${t}`).not.toMatch(/[{}[\]|]|\$[A-Za-z]|@[A-Za-z]/);
          expect(sayBytes(s), `${kind}: ${s}`).toBeLessThanOrEqual(LINE_MAX_BYTES);
        }
      }
    }
  });

  it('phrase sets hold no variables', () => {
    for (const [k, set] of Object.entries(PHRASES)) for (const t of set) expect(varsOf(t), k).toEqual([]);
  });

  it('the templates give many different lines: 200 idle lines are mostly different', () => {
    const r = rng(5);
    const lines = new Set<string>();
    for (let i = 0; i < 200; i++) lines.add(compose(LINES.idle, r, ALL_VARS, PHRASES)!);
    expect(lines.size).toBeGreaterThan(120);
  });
});

describe('style', () => {
  it('is fixed per bot name and differs between bots', () => {
    expect(styleOf('甲乙丙')).toBe(styleOf('甲乙丙'));
    const styles = new Set(['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j'].map((n) => JSON.stringify(styleOf(`bot${n}`))));
    expect(styles.size).toBeGreaterThan(5);
  });

  it('a quiet bot writes plain lines; styled lines stay within the say limit', () => {
    const q = styleOf('安静的人', true);
    expect([q.emoticonPct, q.slangPct, q.catchPct, q.fillerPct]).toEqual([0, 0, 0, 0]);
    const r = rng(9);
    for (let i = 0; i < 300; i++) {
      const st = styleOf(`n${i}`);
      const s = applyStyle(compose(LINES.idleChatty, r, ALL_VARS, PHRASES)!, st, r, () => compose(PHRASES.filler, r, {}, PHRASES));
      expect(sayBytes(s)).toBeLessThanOrEqual(LINE_MAX_BYTES + 4);
      expect(s).not.toMatch(/[！!。~…]，/); // no filler after an end mark
    }
  });
});

describe('talker memory', () => {
  it('a bot does not repeat its last lines, and a map does not hear a line again for 10 min', () => {
    const recent = new RecentLines();
    const a = new Talker('甲', false, recent);
    const b = new Talker('乙', false, recent);
    const r = rng(11);
    const said: string[] = [];
    for (let i = 0; i < OWN_MEMORY; i++) {
      const s = a.line('reactLaugh', {}, r, 'm', i);
      if (s === null) break;
      a.said(s, 'm', i);
      said.push(s);
    }
    expect(new Set(said).size).toBe(said.length);
    for (let i = 0; i < 50; i++) {
      const s = b.line('reactLaugh', {}, r, 'm', 100);
      if (s !== null) expect(said).not.toContain(s);
    }
    expect(recent.seen('m', said[0], 100)).toBe(true);
    expect(recent.seen('m', said[0], MAP_MEMORY_MS + 100)).toBe(false);
    expect(recent.seen('other', said[0], 100)).toBe(false);
  });
});

describe('replies', () => {
  const mapIn = (t: string) => (t.includes('祖玛') ? '祖玛寺庙' : undefined);
  it('answers bot lines by kind and human lines by keywords', () => {
    expect(answerFor({ text: '', human: false, kind: 'askRoute', vars: { askMap: '祖玛寺庙' } }, mapIn)?.kind).toBe('answerRoute');
    expect(answerFor({ text: '', human: false, kind: 'levelBig' }, mapIn)?.kind).toBe('reactLevel');
    expect(answerFor({ text: '', human: false, kind: 'hunt' }, mapIn)).toBeNull();
    expect(answerFor({ text: '请问祖玛怎么走', human: true }, mapIn)).toMatchObject({ kind: 'answerRoute', vars: { askMap: '祖玛寺庙' } });
    expect(answerFor({ text: '火星怎么走', human: true }, mapIn)).toBeNull();
    expect(answerFor({ text: '有人组队吗', human: true }, mapIn)?.kind).toBe('answerParty');
    expect(answerFor({ text: '太阳水多少钱', human: true }, mapIn)?.kind).toBe('answerPotion');
    expect(answerFor({ text: '大家好', human: true }, mapIn)?.kind).toBe('reactGreet');
    expect(whisperKind('你好')).toBe('whisperHello');
    expect(whisperKind('卖不卖')).toBe('whisperTrade');
    expect(whisperKind('嗯')).toBe('whisperDefault');
  });
});
