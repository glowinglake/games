import { describe, expect, it } from 'vitest';
import { libraryPrefix, matchArchiveEntries, SHANDA_DATA_PREFIX } from './archive';

const MIRT_PREFIX = 'Shanda Mir 2/Legend of mirt/data/';

const entries = [
  'Shanda Mir 2/Launcher/Legend.ini',
  `${SHANDA_DATA_PREFIX}Tiles.wzl`,
  `${SHANDA_DATA_PREFIX}Tiles.wzx`,
  `${SHANDA_DATA_PREFIX}smtiles.wzl`,
  `${SHANDA_DATA_PREFIX}Smtiles.wzx`,
  `${SHANDA_DATA_PREFIX}objects10.wzl`,
];

describe('matchArchiveEntries', () => {
  it('matches .wzl and .wzx without case and keeps the archive spelling', () => {
    expect(matchArchiveEntries(entries, ['tiles', 'smtiles'])).toEqual({
      found: [
        `${SHANDA_DATA_PREFIX}Tiles.wzl`, `${SHANDA_DATA_PREFIX}Tiles.wzx`,
        `${SHANDA_DATA_PREFIX}smtiles.wzl`, `${SHANDA_DATA_PREFIX}Smtiles.wzx`,
      ],
      missing: [],
    });
  });

  it('lists missing files', () => {
    expect(matchArchiveEntries(entries, ['hum', 'objects10']).missing).toEqual(['hum.wzl', 'hum.wzx', 'objects10.wzx']);
  });
});

describe('libraryPrefix', () => {
  it('uses the Legend of mirt folder for objects, without case', () => {
    expect(libraryPrefix('objects')).toBe(MIRT_PREFIX);
    expect(libraryPrefix('Objects')).toBe(MIRT_PREFIX);
  });

  it('uses the Legend of mirt folder for objects6, weapon and hair2', () => {
    expect(libraryPrefix('objects6')).toBe(MIRT_PREFIX);
    expect(libraryPrefix('Weapon')).toBe(MIRT_PREFIX);
    expect(libraryPrefix('hair2')).toBe(MIRT_PREFIX);
  });

  it('uses the Legend of mirt folder for the M2 libraries (hum, monsters, dnitems)', () => {
    for (const lib of ['hum', 'Mon1', 'mon3', 'Mon11', 'mon17', 'DnItems']) expect(libraryPrefix(lib)).toBe(MIRT_PREFIX);
  });

  it('uses the Legend of mirt folder for the M4 effect libraries and the skeleton (magic, magic2, mon4)', () => {
    for (const lib of ['Magic', 'magic2', 'Mon4']) expect(libraryPrefix(lib)).toBe(MIRT_PREFIX);
  });

  it('uses the Legend of mirt folder for M5 npc and objects2, and default for objects3', () => {
    for (const lib of ['npc', 'Npc', 'objects2', 'Objects2']) expect(libraryPrefix(lib)).toBe(MIRT_PREFIX);
    expect(libraryPrefix('objects3')).toBe(SHANDA_DATA_PREFIX);
    expect(libraryPrefix('Objects3')).toBe(SHANDA_DATA_PREFIX);
  });

  it('uses mirt for M6 mon2/mon5/mon8/mmap, sec for effect, and default for objects5/7 & remaining mon libs', () => {
    for (const lib of ['mon2', 'Mon5', 'mon8', 'mmap']) expect(libraryPrefix(lib)).toBe(MIRT_PREFIX);
    expect(libraryPrefix('effect')).toBe('Shanda Mir 2/The sec of Legend/data/');
    for (const lib of ['objects5', 'objects7', 'mon6', 'mon7', 'mon9', 'mon10', 'mon16', 'mon23']) {
      expect(libraryPrefix(lib)).toBe(SHANDA_DATA_PREFIX);
    }
  });

  it('uses the Legend of mirt folder for chrsel (mixed-case ChrSel entry)', () => {
    for (const lib of ['chrsel', 'ChrSel']) expect(libraryPrefix(lib)).toBe(MIRT_PREFIX);
    const entries = [`${MIRT_PREFIX}ChrSel.wzl`, `${MIRT_PREFIX}ChrSel.wzx`, `${SHANDA_DATA_PREFIX}chrsel.wzl`];
    expect(matchArchiveEntries(entries, ['chrsel'])).toEqual({
      found: [`${MIRT_PREFIX}ChrSel.wzl`, `${MIRT_PREFIX}ChrSel.wzx`],
      missing: [],
    });
  });

  it('uses the default folder for other libraries', () => {
    expect(libraryPrefix('tiles')).toBe(SHANDA_DATA_PREFIX);
    expect(libraryPrefix('prguse')).toBe(SHANDA_DATA_PREFIX);
    expect(libraryPrefix('magicon')).toBe(SHANDA_DATA_PREFIX);
    expect(libraryPrefix('mon18')).toBe(SHANDA_DATA_PREFIX);
  });

  it('uses the default folder for the M3 libraries items and stateitem (same pixels as Legend of mirt)', () => {
    expect(libraryPrefix('items')).toBe(SHANDA_DATA_PREFIX);
    expect(libraryPrefix('StateItem')).toBe(SHANDA_DATA_PREFIX);
  });

  it('matchArchiveEntries picks the mirt pair for objects', () => {
    const both = [
      `${SHANDA_DATA_PREFIX}objects.wzl`,
      `${SHANDA_DATA_PREFIX}Objects.wzx`,
      `${MIRT_PREFIX}Objects.wzl`,
      `${MIRT_PREFIX}Objects.wzx`,
    ];
    expect(matchArchiveEntries(both, ['objects'])).toEqual({
      found: [`${MIRT_PREFIX}Objects.wzl`, `${MIRT_PREFIX}Objects.wzx`],
      missing: [],
    });
  });
});
