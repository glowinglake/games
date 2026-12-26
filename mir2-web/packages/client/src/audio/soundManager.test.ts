import { readFileSync } from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import {
  magicSound, monsterSound, S_FIREHIT, S_HIT_SWORD, S_MAN_DIE, S_MAN_STRUCK, S_RUN_GROUND_L,
  S_SPACEMOVE_IN, S_SPACEMOVE_OUT, S_STRUCK_ARMOR_SWORD, S_WALK_GROUND_R, S_WOM_DIE, S_YEDO_WOMAN,
} from '@mir2/shared/assets/sounds';
import {
  MAX_RECENT_SOUNDS, SoundManager, type AudioContextLike, type AudioSourceLike, type SoundManifest,
} from './soundManager';

const REAL_MANIFEST: SoundManifest = JSON.parse(
  readFileSync(path.resolve(import.meta.dirname, '../../public/assets/sounds/manifest.json'), 'utf8'),
) as SoundManifest;

class MockAudioContext implements AudioContextLike {
  state = 'suspended';
  readonly destination = { kind: 'dest' };
  resumed = 0;
  decoded = 0;
  readonly started: AudioBuffer[] = [];

  async resume(): Promise<void> {
    this.resumed++;
    this.state = 'running';
  }

  async decodeAudioData(audioData: ArrayBuffer): Promise<AudioBuffer> {
    this.decoded++;
    return { byteLength: audioData.byteLength } as unknown as AudioBuffer;
  }

  createBufferSource(): AudioSourceLike {
    const started = this.started;
    const source: AudioSourceLike = {
      buffer: null,
      connect() {},
      start() {
        if (source.buffer) started.push(source.buffer);
      },
    };
    return source;
  }
}

describe('SoundManager (SoundUtil.pas + Web Audio)', () => {
  it('records valid sound ids in recentSounds() even without AudioContext, skips unmapped ids, and caps at 64', () => {
    const sm = new SoundManager({ manifest: REAL_MANIFEST, createContext: () => null });

    sm.play(magicSound(1, 0)); // 10010 (present)
    sm.play(999999);           // absent -> ignored
    sm.play(magicSound(8, 2)); // 10082 (Repulsion has no k=2 -> ignored)
    sm.play(S_SPACEMOVE_OUT);  // 109 (present)

    expect(sm.recentSounds()).toEqual([10010, 109]);
    sm.clearRecent();
    expect(sm.recentSounds()).toEqual([]);

    // Ring buffer max 64
    for (let i = 0; i < MAX_RECENT_SOUNDS + 10; i++) {
      sm.play(i % 2 === 0 ? 1 : 2);
    }
    const rec = sm.recentSounds();
    expect(rec).toHaveLength(MAX_RECENT_SOUNDS);
    expect(rec[0]).toBe(1); // 10 shifted -> index 10 was even -> 1
    expect(rec.at(-1)).toBe(2);
  });

  it('loads manifest via fetch, lazily creates/resumes AudioContext on unlock(), caches decoded buffers, and plays', async () => {
    let created = 0;
    const ctx = new MockAudioContext();
    const fetchedUrls: string[] = [];

    const fetchFn = (async (input: string | URL | Request) => {
      const url = String(input);
      fetchedUrls.push(url);
      if (url.endsWith('/manifest.json')) {
        return new Response(JSON.stringify({ '10010': '10010.ogg', '10110': '10110.ogg', '10111': '10110.ogg' }), {
          status: 200,
          headers: { 'content-type': 'application/json' },
        });
      }
      return new Response(new Uint8Array([1, 2, 3, 4]), { status: 200 });
    }) as typeof fetch;

    const sm = new SoundManager({
      createContext: () => {
        created++;
        return ctx;
      },
      fetchFn,
    });

    await sm.load('/assets/sounds');
    expect(created).toBe(0); // lazy: not created during load()!
    expect(sm.has(10010)).toBe(true);
    expect(sm.has(10012)).toBe(false);

    // Before unlock(): recorded in recent, no audio fetched/played
    sm.play(10010);
    expect(sm.recentSounds()).toEqual([10010]);
    expect(fetchedUrls).toEqual(['/assets/sounds/manifest.json']);

    // Unlock creates and resumes AudioContext
    await sm.unlock();
    expect([created, ctx.resumed, ctx.state]).toEqual([1, 1, 'running']);

    // Play 10110 and 10111 (which share 10110.ogg in manifest): fetches & decodes 10110.ogg only once!
    sm.play(10110);
    sm.play(10111);
    await new Promise((r) => setTimeout(r, 10));
    expect(ctx.decoded).toBe(1);
    expect(ctx.started).toHaveLength(2);

    // Subsequent play uses cached AudioBuffer synchronously without fetching again
    sm.play(10110);
    expect(ctx.decoded).toBe(1);
    expect(ctx.started).toHaveLength(3);
    expect(fetchedUrls).toEqual(['/assets/sounds/manifest.json', '/assets/sounds/10110.ogg']);
  });

  it('fails silently when manifest fetch, audio fetch, or decodeAudioData fails', async () => {
    const badFetch = (async () => {
      throw new Error('network down');
    }) as unknown as typeof fetch;

    const sm1 = new SoundManager({ fetchFn: badFetch });
    await expect(sm1.load()).resolves.toBeUndefined();

    const ctx = new MockAudioContext();
    ctx.decodeAudioData = async () => {
      throw new Error('corrupt ogg');
    };
    const sm2 = new SoundManager({
      manifest: { '1': '1.ogg' },
      createContext: () => ctx,
      fetchFn: (async () => new Response(new Uint8Array([0]), { status: 200 })) as typeof fetch,
    });
    await sm2.unlock();
    sm2.play(1);
    await new Promise((r) => setTimeout(r, 10));
    expect(sm2.recentSounds()).toEqual([1]);
    expect(ctx.started).toEqual([]);
  });

  it('provides convenience helpers aligned with @mir2/shared/assets/sounds and public/assets/sounds/manifest.json', () => {
    const sm = new SoundManager({ manifest: REAL_MANIFEST, createContext: () => null });

    sm.playFootstep(false, true);        // S_WALK_GROUND_R = 2
    sm.playFootstep(true, false);        // S_RUN_GROUND_L = 3
    sm.playWeaponHit(2);                 // S_HIT_SWORD = 52
    sm.playWarriorHit('powerHit', 2, 1); // 52 + S_YEDO_WOMAN (131)
    sm.playWarriorHit('fireHit', 2, 0);  // 52 + S_FIREHIT (137)
    sm.playHumanStruck(0, 2, true);      // S_STRUCK_ARMOR_SWORD (80) + S_MAN_STRUCK (138)
    sm.playMonsterStruck(27, 2);         // 70 + monsterSound(27, 4) = 474
    sm.playMonster(27, 2);               // 472
    sm.playHumanDie(0);                  // 144
    sm.playHumanDie(1);                  // 145
    sm.playSpaceMove(true);              // 109
    sm.playSpaceMove(false);             // 110
    sm.playMagicCast(1);                 // 10010
    sm.playMagicFly(1);                  // 10011
    sm.playMagicExplosion(1);            // 10012

    expect(sm.recentSounds()).toEqual([
      S_WALK_GROUND_R,
      S_RUN_GROUND_L,
      S_HIT_SWORD,
      S_HIT_SWORD, S_YEDO_WOMAN,
      S_HIT_SWORD, S_FIREHIT,
      S_STRUCK_ARMOR_SWORD, S_MAN_STRUCK,
      70, monsterSound(27, 4),
      monsterSound(27, 2),
      S_MAN_DIE,
      S_WOM_DIE,
      S_SPACEMOVE_OUT,
      S_SPACEMOVE_IN,
      magicSound(1, 0),
      magicSound(1, 1),
      magicSound(1, 2),
    ]);
  });
});
