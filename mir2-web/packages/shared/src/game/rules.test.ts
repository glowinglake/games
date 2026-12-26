import { describe, expect, it } from 'vitest';
import { charNameWidth, isValidAccountName, isValidCharName, isValidPassword } from './rules';

describe('isValidAccountName (LSShare.pas:169-191)', () => {
  it('accepts 1..10 characters in 0..z', () => {
    expect(isValidAccountName('abc123')).toBe(true);
    expect(isValidAccountName('a_b')).toBe(true);
    expect(isValidAccountName('')).toBe(false);
    expect(isValidAccountName('abcdefghijk')).toBe(false);
    expect(isValidAccountName('ab c')).toBe(false);
    expect(isValidAccountName('a{b')).toBe(false);
  });
});

describe('isValidPassword', () => {
  it('accepts 1..10 printable ASCII characters', () => {
    expect(isValidPassword('pw')).toBe(true);
    expect(isValidPassword('')).toBe(false);
    expect(isValidPassword('12345678901')).toBe(false);
    expect(isValidPassword('p w')).toBe(false);
  });
});

describe('isValidCharName (UsrSoc.pas:758-791)', () => {
  it('needs 3..14 bytes (non-ASCII counts 2), trimmed, without the forbidden characters', () => {
    expect(isValidCharName('Ann')).toBe(true);
    expect(isValidCharName('An')).toBe(false);
    expect(isValidCharName('Ann Lee')).toBe(false);
    expect(isValidCharName('abc_')).toBe(false);
    expect(isValidCharName(' Ann')).toBe(false);
    expect(isValidCharName('abcdefghijklmno')).toBe(false);
    expect(isValidCharName('张三丰')).toBe(true);
    expect(isValidCharName('A　B')).toBe(false);
    expect(charNameWidth('张三')).toBe(4);
  });
});
