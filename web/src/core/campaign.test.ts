import { describe, expect, it } from 'vitest';
import { Campaign } from './campaign';
import { STAGE_01 } from '../data/stages/stage01';
import type { StageDef } from './types';

function winStageOne(campaign: Campaign) {
  const battle = campaign.startBattle(undefined, 7);
  for (const unit of battle.units) {
    if (unit.defId === 'zhang-liang' || unit.defId === 'zhang-bao') unit.hp = 0;
  }
  expect(battle.checkOutcome()).toBe(true);
  expect(battle.phase).toBe('victory');
  return { battle, result: campaign.finishBattle(battle) };
}

describe('campaign deployment', () => {
  it('defaults to the suggested stage units', () => {
    const campaign = Campaign.newGame();
    expect(campaign.defaultDeployment()).toEqual(['cao-cao', 'xiahou-dun']);
  });

  it('starts a battle with only the selected units, up to slot count', () => {
    const campaign = Campaign.newGame();
    const single = campaign.startBattle(['cao-cao'], 1);
    expect(single.unitsOf('cao')).toHaveLength(1);
    expect(single.unitsOf('cao')[0].defId).toBe('cao-cao');

    // More ids than slots are truncated.
    const truncated = campaign.startBattle(
      ['cao-cao', 'xiahou-dun', 'cao-ren'],
      1,
    );
    expect(truncated.unitsOf('cao').length).toBe(STAGE_01.deploy.length);
  });

  it('resets HP and statuses when redeploying', () => {
    const campaign = Campaign.newGame();
    const battle = campaign.startBattle(undefined, 3);
    const commander = battle.playerCommander!;
    commander.hp = 1;
    commander.statuses = ['poison'];
    const retry = campaign.startBattle(undefined, 4);
    expect(retry.playerCommander!.hp).toBe(retry.playerCommander!.maxHp);
    expect(retry.playerCommander!.statuses).toEqual([]);
  });
});

describe('campaign rewards and progression', () => {
  it('grants gold, loot, recruits and advances to the next stage', () => {
    const campaign = Campaign.newGame();
    const beforeGold = campaign.state.gold;
    const { battle, result } = winStageOne(campaign);

    expect(result.gold).toBe(STAGE_01.rewardGold ?? 0);
    expect(campaign.state.gold).toBe(beforeGold + (STAGE_01.rewardGold ?? 0));
    expect(result.nextStage).toBe('sishui');
    expect(campaign.state.stageId).toBe('sishui');

    const recruitNames = result.recruits;
    expect(recruitNames).toEqual(
      expect.arrayContaining(['xiahou-yuan', 'cao-ren', 'cao-hong', 'yue-jin', 'li-dian']),
    );
    expect(campaign.roster.length).toBeGreaterThanOrEqual(7);

    // The completed battle's loot is stored in the campaign inventory.
    for (const item of result.loot) {
      expect(campaign.state.inventory[item]).toBeGreaterThanOrEqual(1);
    }
    expect(battle.phase).toBe('victory');
  });

  it('resolves branch stages from campaign flags', () => {
    const campaign = Campaign.newGame();
    const branchStage: StageDef = {
      ...STAGE_01,
      id: 'hulao-test',
      next: undefined,
      branch: { flag: 'chase-dongzhuo', ifSet: 'dongzhuo-chase', ifUnset: 'qingzhou' },
    };
    expect(campaign.resolveNextStage(branchStage)).toBe('qingzhou');
    campaign.state.flags.push('chase-dongzhuo');
    expect(campaign.resolveNextStage(branchStage)).toBe('dongzhuo-chase');
  });
});


describe('chapter 1 campaign chain', () => {
  function clearCurrentStage(campaign: Campaign, setFlag?: string) {
    const stage = campaign.stage;
    const battle = campaign.startBattle(undefined, 11);
    for (const unit of battle.units) {
      if (unit.faction === 'enemy') unit.hp = 0;
    }
    expect(battle.checkOutcome(), `victory condition for ${stage.id}`).toBe(true);
    expect(battle.phase).toBe('victory');
    if (setFlag) campaign.state.flags.push(setFlag);
    return campaign.finishBattle(battle);
  }

  it('plays 颍川 → 汜水关 → 虎牢关 → 董卓追击 → 青州 → 徐州 with the chase flag', () => {
    const campaign = Campaign.newGame();
    const visited: string[] = [];
    let guard = 0;
    while (campaign.state.stageId && guard < 10) {
      guard += 1;
      visited.push(campaign.state.stageId);
      const stage = campaign.stage;
      clearCurrentStage(campaign, stage.id === 'hulao' ? 'chase-dongzhuo' : undefined);
      expect(campaign.state.stageId).not.toBe(stage.id);
    }
    expect(visited).toEqual([
      'yingchuan',
      'sishui',
      'hulao',
      'dongzhuo-chase',
      'qingzhou',
      'xuzhou',
    ]);
    expect(campaign.state.stageId).toBeUndefined();
    expect(campaign.state.gold).toBe(200 + 250 + 300 + 300 + 300 + 400);
    expect(campaign.roster.length).toBeGreaterThan(10);
    expect(campaign.state.ambition).toBe(50);
  });

  it('skips 董卓追击 without the flag', () => {
    const campaign = Campaign.newGame();
    const visited: string[] = [];
    let guard = 0;
    while (campaign.state.stageId && guard < 10) {
      guard += 1;
      visited.push(campaign.state.stageId);
      clearCurrentStage(campaign);
    }
    expect(visited).toEqual(['yingchuan', 'sishui', 'hulao', 'qingzhou', 'xuzhou']);
    expect(campaign.state.gold).toBe(200 + 250 + 300 + 300 + 400);
  });

  it('deployment for 汜水关 uses four roster units by default', () => {
    const campaign = Campaign.newGame();
    clearCurrentStage(campaign);
    expect(campaign.state.stageId).toBe('sishui');
    const deployment = campaign.defaultDeployment(campaign.stage);
    expect(deployment).toHaveLength(campaign.stage.deploy.length);
    expect(deployment[0]).toBe('cao-cao');
    const battle = campaign.startBattle(deployment, 1);
    expect(battle.unitsOf('cao')).toHaveLength(4);
  });
});
