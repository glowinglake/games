import { materializeUnit, recomputeVitals } from './unit';
import { Battle } from './battle';
import type { CampaignState, SaveSlot, StageDef, Unit } from './types';
import { getStage } from '../data/stages';

const SAVE_KEY = 'caocao-legend-save-v1';

export interface CampaignResult {
  levelUps: Array<{ name: string; level: number }>;
  recruits: string[];
  loot: string[];
  gold: number;
  nextStage?: string;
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

  static newGame(): Campaign {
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
      },
      roster,
    );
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

  startBattle(selectedUnitIds?: string[], seed?: number): Battle {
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
    const gold = battle.stage.rewardGold ?? 0;
    this.state.gold += gold;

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
    return { levelUps, recruits, loot, gold, nextStage };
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
