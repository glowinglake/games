// Password hashing with scrypt from node:crypto (deviation from the spec's argon2id: no native package).
import { randomBytes, scrypt, timingSafeEqual } from 'node:crypto';

const KEY_LENGTH = 32;
const SALT_LENGTH = 16;
const PARAMS = { N: 16384, r: 8, p: 1, maxmem: 64 * 1024 * 1024 };

function derive(password: string, salt: Uint8Array): Promise<Uint8Array> {
  return new Promise((resolve, reject) => {
    scrypt(password, salt, KEY_LENGTH, PARAMS, (err, key) => (err ? reject(err) : resolve(new Uint8Array(key))));
  });
}

export async function hashPassword(password: string): Promise<{ salt: Uint8Array; hash: Uint8Array }> {
  const salt = new Uint8Array(randomBytes(SALT_LENGTH));
  return { salt, hash: await derive(password, salt) };
}

export async function verifyPassword(password: string, salt: Uint8Array, hash: Uint8Array): Promise<boolean> {
  const key = await derive(password, salt);
  return key.length === hash.length && timingSafeEqual(key, hash);
}
