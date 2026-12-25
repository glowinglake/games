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


describe('orthogonal movement and action sequencing', () => {
  it('every movement step is horizontal or vertical (no diagonal shortcuts)', () => {
    const { battle } = freshBattle();
    const cao = battle.unitsOf('cao').find((unit) => unit.defId === 'cao-cao')!;
    const reachable = battle.reachable(cao);
    // A diagonal tile is reachable but costs two orthogonal steps.
    expect(reachable.get('3,10')?.cost).toBe(2);
    for (const reach of reachable.values()) {
      let previous = { ...cao.pos };
      for (const step of reach.path) {
        const distance = Math.abs(step.x - previous.x) + Math.abs(step.y - previous.y);
        expect(distance).toBe(1);
        previous = step;
      }
    }
  });

  it('AI moves first and applies its action only on the next AI step', () => {
    const { battle } = freshBattle(3);
    // Isolate a single enemy; allies act first so remove them for this test.
    for (const ally of battle.unitsOf('ally')) ally.hp = 0;
    for (const enemy of battle.unitsOf('enemy')) {
      if (enemy.defId !== 'huangjin-soldier') enemy.hp = 0;
    }
    const enemy = battle.unitsOf('enemy')[0];
    const cao = battle.playerCommander!;
    enemy.pos = { x: cao.pos.x, y: cao.pos.y - 2 };
    enemy.acted = false;
    const originalPos = { ...enemy.pos };
    const hpBefore = cao.hp;

    // The bosses are removed above, so switch the victory check for this test only.
    const originalVictory = battle.stage.victory;
    battle.stage.victory = { kind: 'defeatAll' };
    try {
      battle.endPlayerTurn();
      expect(battle.phase).toBe('enemy');

      const firstStep = battle.stepAi();
      expect(firstStep).toBe(true);
      expect(enemy.pos).not.toEqual(originalPos);
      expect(enemy.acted).toBe(false);
      expect(cao.hp).toBe(hpBefore);

      battle.stepAi();
      expect(enemy.acted).toBe(true);
      expect(
        cao.hp < hpBefore || battle.log.some((line) => line.includes('黄巾兵 攻击')),
      ).toBe(true);
    } finally {
      battle.stage.victory = originalVictory;
    }
  });
});


describe('tile occupancy invariants', () => {
  it('nudges a spawn to a free neighbour when its tile is occupied', () => {
    const { battle } = freshBattle();
    const occupied = battle.unitsOf('cao')[0];
    const target = { x: 10, y: 10 };
    occupied.pos = { ...target };
    const spawned = battle.spawnUnit('huangjin-soldier', target);
    expect(spawned.pos).not.toEqual(target);
    expect(battle.unitAt(target)?.uid).toBe(occupied.uid);
    battle.assertUniquePositions();
  });

  it('refuses to move onto a tile occupied by another unit', () => {
    const { battle } = freshBattle();
    const [first, second] = battle.unitsOf('cao');
    second.pos = { x: first.pos.x + 1, y: first.pos.y };
    first.moved = false;
    first.acted = false;
    first.lastPath = undefined;
    expect(battle.moveUnit(first, { ...second.pos })).toBe(false);
    battle.assertUniquePositions();
  });

  it('keeps unique positions across simulated AI rounds', () => {
    const { battle } = freshBattle(11);
    for (let round = 0; round < 10; round += 1) {
      if (battle.outcome) break;
      for (const unit of battle.unitsOf('cao')) {
        if (!unit.acted) battle.wait(unit);
      }
      battle.endPlayerTurn();
      let phase: string = battle.phase;
      let guard = 0;
      while ((phase === 'ally' || phase === 'enemy') && !battle.outcome && guard < 300) {
        battle.stepAi();
        guard += 1;
        battle.assertUniquePositions();
        phase = battle.phase;
      }
      if (battle.outcome) break;
    }
  });

  it('allows undoing a move before an action is committed, and refuses after acting', () => {
    const { battle } = freshBattle();
    const cao = battle.unitsOf('cao')[0];
    const origin = { ...cao.pos };
    const reach = [...battle.reachable(cao).values()].find(
      (r) => r.cell.x !== origin.x || r.cell.y !== origin.y,
    );
    expect(reach).toBeDefined();
    expect(battle.moveUnit(cao, reach!.cell)).toBe(true);
    expect(cao.moved).toBe(true);
    expect(cao.pos).toEqual(reach!.cell);

    expect(battle.undoMove(cao, origin)).toBe(true);
    expect(cao.moved).toBe(false);
    expect(cao.pos).toEqual(origin);

    // Move again and commit wait -> undo must be rejected
    expect(battle.moveUnit(cao, reach!.cell)).toBe(true);
    battle.wait(cao);
    expect(battle.undoMove(cao, origin)).toBe(false);
    expect(cao.pos).toEqual(reach!.cell);
  });

  it('computes non-empty enemyThreatCells and tacticFootprint cells', () => {
    const { battle } = freshBattle();
    const threat = battle.enemyThreatCells();
    expect(threat.size).toBeGreaterThan(0);

    const cao = battle.unitsOf('cao')[0];
    const crossTactic = {
      id: 'test-cross',
      name: '测试十字计',
      category: 'fire' as const,
      mp: 8,
      range: 3,
      area: 'cross' as const,
      target: 'enemy' as const,
      accuracy: 0.9,
      effect: { kind: 'damage' as const, power: 1 },
      desc: '测试用十字火计',
    };
    const footprint = battle.tacticFootprint(cao, crossTactic, { x: 5, y: 5 });
    expect(footprint.length).toBe(5);
  });

  it('claims hidden battlefield supply tiles once and triggers Chapter 1 duels once', () => {
    const { battle } = freshBattle();
    const spots = battle.unclaimedTreasureCells();
    expect(spots.size).toBeGreaterThan(0);

    const [firstKey] = [...spots];
    const [tx, ty] = firstKey.split(',').map(Number);
    const cao = battle.unitsOf('cao')[0];
    const beforeLoot = battle.loot.length + battle.bonusGold;
    cao.pos = { x: tx, y: ty };
    battle.wait(cao);
    expect(battle.unclaimedTreasureCells().has(firstKey)).toBe(false);
    expect(battle.loot.length + battle.bonusGold).toBeGreaterThan(beforeLoot);

    // Historical duel: Cao Cao vs Zhang Liang in Yingchuan
    const zhangLiang = battle.units.find((u) => u.defId === 'zhang-liang')!;
    cao.acted = false;
    cao.pos = { x: zhangLiang.pos.x, y: zhangLiang.pos.y + 1 };
    const hpBefore = zhangLiang.hp;
    battle.attack(cao, zhangLiang);
    expect(battle.pendingDuel?.duel.id).toBe('yingchuan-zhangliang');
    expect(zhangLiang.hp).toBeLessThan(hpBefore);
    battle.clearDuel();
    expect(battle.pendingDuel).toBeNull();
  });

  it('launches debug quick-battles directly with skipDialogue enabled across stages', () => {
    for (const stageId of ['yingchuan', 'sishui', 'hulao', 'dongzhuo-chase', 'qingzhou', 'xuzhou']) {
      const campaign = Campaign.newDebugBattle(stageId);
      const battle = campaign.startBattle(undefined, 123, { skipDialogue: true });
      expect(battle.stage.id).toBe(stageId);
      expect(battle.currentDialogueLine).toBeUndefined();
      expect(battle.pendingDialogue).toHaveLength(0);
      expect(battle.unitsOf('cao').length).toBeGreaterThanOrEqual(2);
      expect(battle.phase).toBe('player');
    }
  });
});
