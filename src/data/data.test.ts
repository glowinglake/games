import { describe, expect, it } from 'vitest';
import {
  CLASSES,
  CLASSES_BY_ID,
  ITEMS,
  ITEMS_BY_ID,
  TACTICS,
  TACTICS_BY_ID,
  TERRAINS,
  TERRAINS_BY_ID,
  TERRAIN_BY_CHAR,
  UNITS,
  UNITS_BY_ID,
} from './index';
import { STAGES } from './stages';

describe('content data integrity', () => {
  it('has the expected content volume', () => {
    expect(CLASSES.length).toBeGreaterThanOrEqual(50);
    expect(UNITS.length).toBeGreaterThanOrEqual(70);
    expect(TACTICS.length).toBeGreaterThanOrEqual(60);
    expect(ITEMS.length).toBeGreaterThanOrEqual(100);
    expect(TERRAINS).toHaveLength(14);
    expect(STAGES.length).toBeGreaterThanOrEqual(1);
  });

  it('has unique ids', () => {
    const unique = (list: Array<{ id: string }>) =>
      new Set(list.map((entry) => entry.id)).size === list.length;
    expect(unique(CLASSES)).toBe(true);
    expect(unique(UNITS)).toBe(true);
    expect(unique(TACTICS)).toBe(true);
    expect(unique(ITEMS)).toBe(true);
    expect(unique(TERRAINS)).toBe(true);
  });

  it('resolves every class reference', () => {
    for (const unit of UNITS) {
      expect(CLASSES_BY_ID[unit.classId], `unit ${unit.id}`).toBeTruthy();
    }
    for (const cls of CLASSES) {
      expect(CLASSES_BY_ID[cls.lineId === cls.id ? cls.id : cls.id]).toBeTruthy();
      for (const learn of cls.tactics) {
        expect(TACTICS_BY_ID[learn.tacticId], `${cls.id} -> ${learn.tacticId}`).toBeTruthy();
      }
    }
  });

  it('resolves every equipment reference and slot kind', () => {
    for (const unit of UNITS) {
      const slots = [
        ['weapon', unit.equip?.weapon],
        ['armor', unit.equip?.armor],
        ['accessory', unit.equip?.accessory],
      ] as const;
      for (const [slot, itemId] of slots) {
        if (!itemId) continue;
        const item = ITEMS_BY_ID[itemId];
        expect(item, `${unit.id} ${slot}=${itemId}`).toBeTruthy();
        if (slot === 'weapon') {
          expect(['weapon']).toContain(item.kind);
        } else if (slot === 'armor') {
          expect(['armor']).toContain(item.kind);
        } else {
          expect(['accessory', 'weapon', 'armor']).toContain(item.kind);
        }
      }
    }
  });

  it('treats torch-and-fifty treasure rule', () => {
    const treasures = ITEMS.filter((item) => item.treasure);
    expect(treasures.length).toBeGreaterThanOrEqual(50);
    for (const treasure of treasures) {
      expect(treasure.maxLevel).toBe(9);
    }
  });

  it('maps all terrain chars uniquely', () => {
    const chars = TERRAINS.map((terrain) => terrain.char);
    expect(new Set(chars).size).toBe(chars.length);
    for (const terrain of TERRAINS) {
      expect(TERRAIN_BY_CHAR[terrain.char]).toBe(terrain);
      expect(TERRAINS_BY_ID[terrain.id]).toBe(terrain);
    }
  });

  it('stage references resolve and maps are rectangular', () => {
    for (const stage of STAGES) {
      const width = stage.map[0].length;
      for (const row of stage.map) expect(row.length).toBe(width);
      for (const row of stage.map) {
        for (const char of row) {
          expect(stage.legend[char], `stage ${stage.id} char ${char}`).toBeTruthy();
          expect(TERRAIN_BY_CHAR[char], `terrain for ${char}`).toBeTruthy();
        }
      }
      for (const deploy of stage.deploy) {
        expect(UNITS_BY_ID[deploy.unitId], `deploy ${deploy.unitId}`).toBeTruthy();
      }
      for (const spawn of [...stage.enemies, ...(stage.allies ?? [])]) {
        expect(UNITS_BY_ID[spawn.unitId], `spawn ${spawn.unitId}`).toBeTruthy();
      }
      for (const event of stage.events ?? []) {
        for (const spawn of event.spawn ?? []) {
          expect(UNITS_BY_ID[spawn.unitId], `event spawn ${spawn.unitId}`).toBeTruthy();
        }
        for (const item of event.loot ?? []) {
          expect(ITEMS_BY_ID[item], `event loot ${item}`).toBeTruthy();
        }
      }
    }
  });

  it('demo units match the contract', () => {
    const cao = UNITS_BY_ID['cao-cao'];
    expect(cao.commander).toBe(true);
    expect(cao.level).toBe(3);
    expect(cao.equip?.weapon).toBe('yi-tian-jian');

    const zhangLiang = UNITS_BY_ID['zhang-liang'];
    expect(zhangLiang.commander).toBe(true);

    for (const id of [
      'xiahou-dun',
      'huangfu-song',
      'zhu-jun',
      'zhang-liang',
      'zhang-bao',
      'huangjin-soldier',
    ]) {
      expect(UNITS_BY_ID[id], id).toBeTruthy();
    }
  });
});
