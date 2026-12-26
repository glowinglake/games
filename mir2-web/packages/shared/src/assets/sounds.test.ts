import { describe, expect, it } from 'vitest';
import {
  magicSound, monsterSound, parseSoundList, S_HIT_FIST, S_HIT_SWORD, S_HIT_WOODEN, S_STRUCK_ARMOR_AXE, S_STRUCK_BODY_FIST,
  S_STRUCK_BODY_SWORD, struckBodySound, weaponHitSound,
} from './sounds';

describe('parseSoundList (SoundUtil.pas LoadSoundList)', () => {
  it('reads "id:<tab>file" lines, skips comments, blanks and ids that do not grow; silent ids have no file', () => {
    const text = [
      '; comment', '', '1:\twav\\1.wav', '2:\twav\\2.wav', '130:    wav\\M7-1.wav', '571:', '100:\twav\\old.wav',
      '10010:  wav\\M1-1.wav', 'x:\twav\\bad.wav',
    ].join('\r\n');
    expect([...parseSoundList(text)]).toEqual([[1, 'wav\\1.wav'], [2, 'wav\\2.wav'], [130, 'wav\\M7-1.wav'], [10010, 'wav\\M1-1.wav']]);
  });
});

describe('sound ids (Actor.pas SetSound)', () => {
  it('skill sounds are 10000 + id * 10 + k, monster sounds 200 + appearance * 10 + k', () => {
    expect([magicSound(1, 0), magicSound(33, 2), monsterSound(37, 0), monsterSound(170, 5)]).toEqual([10010, 10332, 570, 1905]);
  });

  it('the weapon look picks the swing sound', () => {
    expect([weaponHitSound(1), weaponHitSound(2), weaponHitSound(0), weaponHitSound(99)]).toEqual([S_HIT_WOODEN, S_HIT_SWORD, S_HIT_FIST, S_HIT_FIST]);
  });

  it('the struck sound depends on the hitter weapon and on heavy armour', () => {
    expect([struckBodySound(1, false), struckBodySound(3, true), struckBodySound(0, false)]).toEqual([
      S_STRUCK_BODY_SWORD, S_STRUCK_ARMOR_AXE, S_STRUCK_BODY_FIST,
    ]);
  });
});
