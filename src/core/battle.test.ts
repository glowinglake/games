import { describe, expect, it } from 'vitest';
import { Campaign } from './campaign';
import { canTargetCell } from './combat';
import { promoteUnit, unitTactics } from './unit';

function freshBattle(seed = 42): { campaign: Campaign; battle: ReturnType<Campaign['startBattle']> } {
  const campaign = Campaign.newGame();
  return { campaign, battle: campaign.startBattle(undefined, seed) };
}

describe('battle setup', () => {
  it('deploys player, ally and enemy forces from stage01', () => {
    const { battle } = freshBattle();
    expect(battle.unitsOf('cao')).toHaveLength(2);
    expect(battle.unitsOf('ally')).toHaveLength(2);
    expect(battle.unitsOf('enemy')).toHaveLength(6);
    expect(battle.turn).toBe(1);
    expect(battle.phase).toBe('player');
    expect(battle.playerCommander?.defId).toBe('cao-cao');
  });

  it('gives 曹操 the 旋风 tactic at level 3', () => {
    const { battle } = freshBattle();
    const cao = battle.unitsOf('cao').find((unit) => unit.defId === 'cao-cao')!;
    expect(unitTactics(cao).map((tactic) => tactic.id)).toContain('xuan-feng');
  });

  it('marks 曹操 and 张梁 as commanders', () => {
    const { battle } = freshBattle();
    expect(battle.units.find((unit) => unit.defId === 'zhang-liang')?.commander).toBe(true);
    expect(battle.playerCommander?.uid).toBeTruthy();
  });
});

describe('combat', () => {
  it('a melee attack deals damage, grants exp and ends the action', () => {
    const { battle } = freshBattle(42);
    const dun = battle.unitsOf('cao').find((unit) => unit.defId === 'xiahou-dun')!;
    const target = battle.units.find((unit) => unit.defId === 'zhang-liang')!;
    dun.pos = { x: target.pos.x - 1, y: target.pos.y };
    dun.acted = false;
    dun.moved = false;
    expect(canTargetCell(dun, target)).toBe(true);
    const hpBefore = target.hp;
    const expBefore = dun.exp;
    const result = battle.attack(dun, target);
    expect(result).not.toBeNull();
    if (result!.hit) expect(target.hp).toBeLessThan(hpBefore);
    expect(dun.exp).toBeGreaterThan(expBefore);
    expect(dun.acted).toBe(true);
  });

  it('casting 旋风 spends MP and ends the action', () => {
    const { battle } = freshBattle(42);
    const cao = battle.unitsOf('cao').find((unit) => unit.defId === 'cao-cao')!;
    const target = battle.units.find((unit) => unit.defId === 'zhang-liang')!;
    cao.pos = { x: target.pos.x - 2, y: target.pos.y };
    cao.acted = false;
    cao.mp = cao.maxMp;
    const mpBefore = cao.mp;
    const ok = battle.castTactic(cao, 'xuan-feng', target.pos);
    expect(ok).toBe(true);
    expect(cao.mp).toBeLessThan(mpBefore);
    expect(cao.acted).toBe(true);
  });
});

describe('turn flow', () => {
  it('ending the player turn runs the AI phases one unit at a time and starts a new round', () => {
    const { battle } = freshBattle(7);
    for (const unit of battle.unitsOf('cao')) battle.wait(unit);
    const turnBefore = battle.turn;
    battle.endPlayerTurn();
    expect(['ally', 'enemy']).toContain(battle.phase);
    let guard = 0;
    while (battle.phase === 'ally' || battle.phase === 'enemy') {
      battle.stepAi();
      guard += 1;
      expect(guard).toBeLessThan(60);
    }
    expect(battle.outcome !== null || battle.turn === turnBefore + 1).toBe(true);
  });

  it('allied NPCs take their turns before enemies', () => {
    const { battle } = freshBattle(7);
    for (const unit of battle.unitsOf('cao')) battle.wait(unit);
    battle.endPlayerTurn();
    expect(battle.phase).toBe('ally');

    const first = battle.stepAi();
    expect(first).toBe(true);
    expect(battle.phase).toBe('ally');

    let guard = 0;
    while (battle.phase === 'ally' && !battle.outcome) {
      battle.stepAi();
      guard += 1;
      expect(guard).toBeLessThan(10);
    }
    expect(['enemy', 'player', 'victory', 'defeat']).toContain(battle.phase);
  });

  it('defeating both bosses wins the stage', () => {
    const { battle } = freshBattle(1);
    for (const unit of battle.units) {
      if (unit.defId === 'zhang-liang' || unit.defId === 'zhang-bao') unit.hp = 0;
    }
    expect(battle.checkOutcome()).toBe(true);
    expect(battle.phase).toBe('victory');
    expect(battle.outcome?.kind).toBe('victory');
  });

  it('曹操 dying loses the stage', () => {
    const { battle } = freshBattle(1);
    const cao = battle.playerCommander!;
    cao.hp = 0;
    expect(battle.checkOutcome()).toBe(true);
    expect(battle.phase).toBe('defeat');
  });
});

describe('promotion', () => {
  it('夏侯惇 can promote to 重骑兵 at level 15', () => {
    const { battle } = freshBattle();
    const dun = battle.unitsOf('cao').find((unit) => unit.defId === 'xiahou-dun')!;
    expect(dun.classId).toBe('cavalry-1');
    dun.level = 15;
    expect(promoteUnit(dun)).toBe(true);
    expect(dun.classId).toBe('cavalry-2');
    expect(dun.promotions).toBe(1);
  });
});
