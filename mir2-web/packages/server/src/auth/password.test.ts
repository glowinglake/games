import { describe, expect, it } from 'vitest';
import { hashPassword, verifyPassword } from './password';

describe('password hashing (scrypt)', () => {
  it('verifies the right password and rejects a wrong one', async () => {
    const { salt, hash } = await hashPassword('secret1');
    expect(salt.length).toBe(16);
    expect(hash.length).toBe(32);
    expect(await verifyPassword('secret1', salt, hash)).toBe(true);
    expect(await verifyPassword('secret2', salt, hash)).toBe(false);
  });

  it('uses a new salt each time', async () => {
    const a = await hashPassword('same');
    const b = await hashPassword('same');
    expect(Buffer.from(a.salt).equals(Buffer.from(b.salt))).toBe(false);
    expect(Buffer.from(a.hash).equals(Buffer.from(b.hash))).toBe(false);
  });
});
