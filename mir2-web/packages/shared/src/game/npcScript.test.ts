import { describe, expect, it } from 'vitest';
import {
  analyzeScriptCoverage, getQuestFlag, parseNpcScript, QUEST_FLAG_BYTES, setQuestFlag,
} from './npcScript';

describe('npcScript parser & quest flags', () => {
  it('parses merchant headers, SAY, #IF/#ACT/#ELSESAY and trailing [goods]', () => {
    const script = parseNpcScript([
      '; weapon smith',
      '(@buy @sell @repair @s_repair @@sendmsg)',
      '%80',
      '+5',
      '+6',
      '[@main]',
      '欢迎来到书店。\\',
      '<买/@buy>\\',
      '[@secret] TRUE',
      '#IF',
      'checkgold 100',
      '#ACT',
      'take 金币 100',
      'give 木剑 1',
      '#ELSESAY',
      '金币不够。\\',
      '[goods]',
      '木剑 50 1',
    ].join('\n'), true);

    expect(script.priceRate).toBe(80);
    expect(script.itemTypes).toEqual([5, 6]);
    expect(script.perms).toMatchObject({ buy: true, sell: true, repair: true, sRepair: true, sendmsg: true, storage: false });
    expect(script.goods).toEqual([{ itemName: '木剑', count: 50, refillMinutes: 1 }]);
    expect(script.byLabel.get('@main')?.extJmp).toBe(false);
    expect(script.byLabel.get('@main')?.procedures[0].say).toBe('欢迎来到书店。\\<买/@buy>\\');
    const sec = script.byLabel.get('@secret')!;
    expect(sec.extJmp).toBe(true);
    expect(sec.procedures[0].conditions.map((c) => c.cmd)).toEqual(['CHECKGOLD']);
    expect(sec.procedures[0].actions.map((a) => [a.cmd, ...a.params])).toEqual([
      ['TAKE', '金币', '100'],
      ['GIVE', '木剑', '1'],
    ]);
    expect(sec.procedures[0].elseSay).toBe('金币不够。\\');
  });

  it('ignores merchant headers and [goods] when isMerchant is false (Npcs.txt scripts)', () => {
    const script = parseNpcScript([
      '%80',
      '+5',
      '[@main]',
      '#IF',
      'checkpkpoint 2',
      '#SAY',
      '拒绝传送\\',
      '#ELSEACT',
      'goto @go',
    ].join('\n'), false);

    expect(script.priceRate).toBe(100);
    expect(script.itemTypes).toEqual([]);
    const p = script.byLabel.get('@main')!.procedures[0];
    expect(p.conditions[0].cmd).toBe('CHECKPKPOINT');
    expect(p.elseActions[0].params).toEqual(['@go']);
  });

  it('sets and reads MSB-first quest flag bits 1..1024', () => {
    const flags = new Uint8Array(QUEST_FLAG_BYTES);
    expect(getQuestFlag(flags, 1)).toBe(0);
    expect(getQuestFlag(flags, 756)).toBe(0);
    setQuestFlag(flags, 1, 1);
    setQuestFlag(flags, 756, 1);
    expect(flags[0]).toBe(128);
    expect(getQuestFlag(flags, 1)).toBe(1);
    expect(getQuestFlag(flags, 756)).toBe(1);
    setQuestFlag(flags, 756, 0);
    expect(getQuestFlag(flags, 756)).toBe(0);
  });

  it('computes supported vs unsupported coverage across scripts', () => {
    const cov = analyzeScriptCoverage([
      {
        name: 'a.txt',
        isMerchant: false,
        text: '[@main]\n#IF\ncheckgold 10\ncheckonline 测试\n#ACT\ntake 金币 10\nplaydice 1 @next\n',
      },
    ]);
    expect(cov.totalCommandLines).toBe(4);
    expect(cov.supportedLines).toBe(2);
    expect(cov.supportedPct).toBe(50);
    expect(cov.unsupportedDelphi.map((c) => c.cmd)).toEqual(['PLAYDICE']);
    expect(cov.unsupportedNonDelphi.map((c) => c.cmd)).toEqual(['CHECKONLINE']);
  });
});
