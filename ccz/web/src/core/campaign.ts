import {
  canPromote,
  gainExp,
  materializeUnit,
  promoteUnit,
  recomputeVitals,
} from './unit';
import { Battle, type BattleStarSummary } from './battle';
import { ITEMS_BY_ID } from '../data';
import {
  canEquip,
  equipmentSlotFor,
  itemPrice,
  sellPrice,
  shopCatalog,
  type ActionResult,
  type EquipSlot,
} from './armory';
import type { CampaignState, Difficulty, SaveSlot, StageDef, Unit } from './types';
import { getStage, getStageIndex } from '../data/stages';

const SAVE_KEY = 'caocao-legend-save-v1';

export interface CampaignResult {
  levelUps: Array<{ name: string; level: number }>;
  recruits: string[];
  loot: string[];
  gold: number;
  nextStage?: string;
  stars?: BattleStarSummary;
}

function storageAvailable(): boolean {
  return typeof window !== 'undefined' && !!window.localStorage;
}

export class Campaign {
  state: CampaignState;
  roster: Unit[];

  constructor(state: CampaignState, roster: Unit[]) {
    this.state = state;
    this.roster = roster;
  }

  static newGame(difficulty: Difficulty = 'normal'): Campaign {
    const roster = [
      materializeUnit('cao-cao', { level: 3, faction: 'cao' }),
      materializeUnit('xiahou-dun', { level: 3, faction: 'cao' }),
    ];
    roster[0].commander = true;
    return new Campaign(
      {
        ambition: 50,
        roster: roster.map((unit) => unit.defId),
        inventory: { 'restore-bean': 3, 'mystery-water': 1 },
        gold: 0,
        stageIndex: 0,
        stageId: 'yingchuan',
        flags: [],
        difficulty,
        stageStars: {},
      },
      roster,
    );
  }

  /** Build a ready-to-play campaign positioned directly at `stageId` for debug quick-battle. */
  static newDebugBattle(stageId = 'yingchuan', difficulty: Difficulty = 'normal'): Campaign {
    const stage = getStage(stageId);
    const stageIndex = Math.max(0, getStageIndex(stage.id));
    const level = 3 + stageIndex * 2;
    const ids = new Set<string>(['cao-cao', 'xiahou-dun']);
    for (const slot of stage.deploy) {
      if (slot.unitId) ids.add(slot.unitId);
    }
    const roster = [...ids].map((defId) => {
      const unit = materializeUnit(defId, { level, faction: 'cao' });
      if (defId === 'cao-cao') unit.commander = true;
      return unit;
    });
    return new Campaign(
      {
        ambition: 50,
        roster: roster.map((unit) => unit.defId),
        inventory: { 'restore-bean': 5, 'mystery-water': 3 },
        gold: 1000,
        stageIndex,
        stageId: stage.id,
        flags: [],
        difficulty,
        stageStars: {},
      },
      roster,
    );
  }

  get difficulty(): Difficulty {
    return this.state.difficulty ?? 'normal';
  }

  setDifficulty(difficulty: Difficulty): void {
    this.state.difficulty = difficulty;
  }

  get stage(): StageDef {
    return getStage(this.state.stageId ?? 'yingchuan');
  }

  get averageLevel(): number {
    if (!this.roster.length) return 3;
    const total = this.roster.reduce((sum, unit) => sum + unit.level, 0);
    return total / this.roster.length;
  }

  applyAmbition(delta: number): void {
    this.state.ambition = Math.max(0, Math.min(100, this.state.ambition + delta));
  }

  get ambitionBand(): 'blue' | 'gold' | 'red' {
    if (this.state.ambition <= 15) return 'blue';
    if (this.state.ambition >= 85) return 'red';
    return 'gold';
  }

  /** Default deployment: suggested stage units first, then roster order, up to slot count. */
  defaultDeployment(stage: StageDef = this.stage): string[] {
    const slots = stage.deploy.length;
    const result: string[] = [];
    for (const slot of stage.deploy) {
      if (!slot.unitId) continue;
      if (result.length >= slots) break;
      if (this.roster.some((unit) => unit.defId === slot.unitId) && !result.includes(slot.unitId)) {
        result.push(slot.unitId);
      }
    }
    for (const unit of this.roster) {
      if (result.length >= slots) break;
      if (!result.includes(unit.defId)) result.push(unit.defId);
    }
    return result.slice(0, slots);
  }

  startBattle(
    selectedUnitIds?: string[],
    seed?: number,
    options?: { skipDialogue?: boolean },
  ): Battle {
    const stage = this.stage;
    const slots = stage.deploy;
    const ids = selectedUnitIds?.length ? selectedUnitIds : this.defaultDeployment(stage);
    const chosen = ids
      .map((id) => this.roster.find((unit) => unit.defId === id))
      .filter((unit): unit is Unit => !!unit)
      .slice(0, slots.length);
    if (!chosen.length) {
      throw new Error(`No roster unit selected for stage ${stage.id}`);
    }
    const deployments = chosen.map((unit, index) => {
      // Restore deployed units to full health for a fresh attempt.
      recomputeVitals(unit);
      unit.hp = unit.maxHp;
      unit.mp = unit.maxMp;
      unit.statuses = [];
      unit.buffs = [];
      unit.acted = false;
      unit.moved = false;
      return { unit, cell: { ...slots[index].cell } };
    });
    return new Battle({
      stage,
      deployments,
      seed,
      ambition: this.state.ambition,
      difficulty: this.difficulty,
      skipDialogue: options?.skipDialogue,
    });
  }

  /** Resolve the next stage id, honouring branch flags. */
  resolveNextStage(stage: StageDef = this.stage): string | undefined {
    if (stage.branch) {
      return this.state.flags.includes(stage.branch.flag)
        ? stage.branch.ifSet
        : stage.branch.ifUnset;
    }
    return stage.next;
  }

  finishBattle(battle: Battle): CampaignResult {
    const levelUps: Array<{ name: string; level: number }> = [];
    for (const unit of battle.units.filter((entry) => entry.faction === 'cao')) {
      const existing = this.roster.find((entry) => entry.defId === unit.defId);
      if (!existing) continue;
      if (unit.level !== existing.level) {
        levelUps.push({ name: unit.name, level: unit.level });
      }
      existing.level = unit.level;
      existing.exp = unit.exp;
      existing.promotions = unit.promotions;
      existing.classId = unit.classId;
      existing.equip = unit.equip;
      existing.hp = unit.hp;
      existing.maxHp = unit.maxHp;
      existing.mp = unit.mp;
      existing.maxMp = unit.maxMp;
    }

    const loot = [...battle.loot];
    for (const item of loot) {
      this.state.inventory[item] = (this.state.inventory[item] ?? 0) + 1;
    }
    const diffGoldMul =
      this.difficulty === 'nightmare' ? 1.5 : this.difficulty === 'hard' ? 1.25 : 1;
    const gold = Math.round((battle.stage.rewardGold ?? 0) * diffGoldMul) + battle.bonusGold;
    this.state.gold += gold;

    const stars = battle.starSummary();
    if (!this.state.stageStars) this.state.stageStars = {};
    this.state.stageStars[battle.stage.id] = Math.max(
      this.state.stageStars[battle.stage.id] ?? 0,
      stars.stars,
    );

    const recruits: string[] = [];
    for (const defId of battle.stage.recruits ?? []) {
      if (this.roster.some((unit) => unit.defId === defId)) continue;
      if (this.state.roster.includes(defId)) continue;
      const unit = materializeUnit(defId, {
        level: Math.max(1, Math.round(this.averageLevel)),
        faction: 'cao',
      });
      this.roster.push(unit);
      this.state.roster.push(defId);
      recruits.push(defId);
    }

    const nextStage = this.resolveNextStage(battle.stage);
    this.state.stageId = nextStage;
    this.state.stageIndex += 1;
    this.save();
    return { levelUps, recruits, loot, gold, nextStage, stars };
  }


  // -------------------------------------------------------------------------
  // Armory / shop / promotion / fruit
  // -------------------------------------------------------------------------

  private unitByDefId(defId: string): Unit | undefined {
    return this.roster.find((unit) => unit.defId === defId);
  }

  buyItem(itemId: string): ActionResult {
    const item = ITEMS_BY_ID[itemId];
    if (!item) return { ok: false, message: '未知物品。' };
    if (!shopCatalog(this.state.stageIndex).includes(itemId)) {
      return { ok: false, message: '商店不出售该物品。' };
    }
    const price = itemPrice(item);
    if (this.state.gold < price) {
      return { ok: false, message: `金钱不足（需要 ${price} 金）。` };
    }
    this.state.gold -= price;
    this.state.inventory[itemId] = (this.state.inventory[itemId] ?? 0) + 1;
    this.save();
    return { ok: true, message: `购入「${item.name}」，花费 ${price} 金。` };
  }

  sellItem(itemId: string): ActionResult {
    const item = ITEMS_BY_ID[itemId];
    if (!item) return { ok: false, message: '未知物品。' };
    if (item.treasure) return { ok: false, message: '宝物不可出售。' };
    if ((this.state.inventory[itemId] ?? 0) <= 0) {
      return { ok: false, message: '没有可出售的该物品。' };
    }
    const price = sellPrice(item);
    this.state.inventory[itemId] -= 1;
    if (this.state.inventory[itemId] <= 0) delete this.state.inventory[itemId];
    this.state.gold += price;
    this.save();
    return { ok: true, message: `卖出「${item.name}」，获得 ${price} 金。` };
  }

  equipItem(unitDefId: string, itemId: string): ActionResult {
    const unit = this.unitByDefId(unitDefId);
    if (!unit) return { ok: false, message: '没有该武将。' };
    const item = ITEMS_BY_ID[itemId];
    if (!item) return { ok: false, message: '未知物品。' };
    const slot = equipmentSlotFor(item);
    if (!slot) return { ok: false, message: '该物品无法装备。' };
    if ((this.state.inventory[itemId] ?? 0) <= 0) {
      return { ok: false, message: '仓库中没有该装备。' };
    }
    if (!canEquip(unit, item)) {
      return { ok: false, message: `${unit.name} 的兵种无法使用该武器。` };
    }

    const previous = unit.equip[slot];
    if (previous) {
      this.state.inventory[previous.itemId] =
        (this.state.inventory[previous.itemId] ?? 0) + 1;
    }
    this.state.inventory[itemId] -= 1;
    if (this.state.inventory[itemId] <= 0) delete this.state.inventory[itemId];
    unit.equip[slot] = { itemId, level: 1, exp: 0 };
    recomputeVitals(unit, { keepRatio: true });
    this.save();
    return { ok: true, message: `${unit.name} 装备了「${item.name}」。` };
  }

  unequipItem(unitDefId: string, slot: EquipSlot): ActionResult {
    const unit = this.unitByDefId(unitDefId);
    if (!unit) return { ok: false, message: '没有该武将。' };
    const current = unit.equip[slot];
    if (!current) return { ok: false, message: '该槽位没有装备。' };
    this.state.inventory[current.itemId] =
      (this.state.inventory[current.itemId] ?? 0) + 1;
    unit.equip[slot] = undefined;
    recomputeVitals(unit, { keepRatio: true });
    this.save();
    return { ok: true, message: `卸下了「${ITEMS_BY_ID[current.itemId]?.name ?? current.itemId}」。` };
  }

  /** Use a 果子 / 经验果 on a roster unit. */
  useStatFruit(unitDefId: string, itemId: string): ActionResult {
    const unit = this.unitByDefId(unitDefId);
    if (!unit) return { ok: false, message: '没有该武将。' };
    const item = ITEMS_BY_ID[itemId];
    if (!item) return { ok: false, message: '未知物品。' };
    if (!item.fruit && !item.expBoost) {
      return { ok: false, message: '该物品不是成长道具。' };
    }
    if ((this.state.inventory[itemId] ?? 0) <= 0) {
      return { ok: false, message: '仓库中没有该果子。' };
    }

    this.state.inventory[itemId] -= 1;
    if (this.state.inventory[itemId] <= 0) delete this.state.inventory[itemId];

    if (item.fruit) {
      unit.stats[item.fruit.stat] += item.fruit.amount;
      recomputeVitals(unit, { keepRatio: true });
      this.save();
      const labels: Record<string, string> = {
        str: '武力',
        int: '智力',
        lead: '统率',
        agi: '敏捷',
        luck: '运气',
      };
      return {
        ok: true,
        message: `${unit.name} 的${labels[item.fruit.stat]} +${item.fruit.amount}。`,
      };
    }

    if (item.expBoost) {
      gainExp(unit, item.expBoost);
      unit.hp = unit.maxHp;
      unit.mp = unit.maxMp;
      this.save();
      return { ok: true, message: `${unit.name} 获得 ${item.expBoost} 经验。` };
    }
    return { ok: true, message: '使用成功。' };
  }

  promoteWithSeal(unitDefId: string): ActionResult {
    const unit = this.unitByDefId(unitDefId);
    if (!unit) return { ok: false, message: '没有该武将。' };
    if (!canPromote(unit)) {
      return { ok: false, message: '等级不足，或已到达最终兵种。' };
    }
    if ((this.state.inventory['yin-shou'] ?? 0) <= 0) {
      return { ok: false, message: '没有印绶。' };
    }
    this.state.inventory['yin-shou'] -= 1;
    if (this.state.inventory['yin-shou'] <= 0) delete this.state.inventory['yin-shou'];
    const ok = promoteUnit(unit);
    this.save();
    return ok
      ? { ok: true, message: `${unit.name} 晋升成功。` }
      : { ok: false, message: '转职失败。' };
  }

  save(): void {
    if (!storageAvailable()) return;
    const slot: SaveSlot = {
      version: 1,
      savedAt: Date.now(),
      campaign: this.state,
      rosterUnits: this.roster.map((unit) => ({
        defId: unit.defId,
        level: unit.level,
        exp: unit.exp,
        promotions: unit.promotions,
        equip: unit.equip,
      })),
    };
    window.localStorage.setItem(SAVE_KEY, JSON.stringify(slot));
  }

  static hasSave(): boolean {
    if (!storageAvailable()) return false;
    return !!window.localStorage.getItem(SAVE_KEY);
  }

  static load(): Campaign | null {
    if (!storageAvailable()) return null;
    const raw = window.localStorage.getItem(SAVE_KEY);
    if (!raw) return null;
    try {
      const slot = JSON.parse(raw) as SaveSlot;
      if (slot.version !== 1) return null;
      const roster = slot.rosterUnits.map((entry) =>
        materializeUnit(entry.defId, {
          level: entry.level,
          faction: 'cao',
          promotions: entry.promotions,
          equip: entry.equip,
        }),
      );
      const commander = roster.find((unit) => unit.defId === 'cao-cao');
      if (commander) commander.commander = true;
      return new Campaign(slot.campaign, roster);
    } catch {
      return null;
    }
  }

  static clearSave(): void {
    if (!storageAvailable()) return;
    window.localStorage.removeItem(SAVE_KEY);
  }
}
