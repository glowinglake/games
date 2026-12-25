import { describe, expect, it } from 'vitest';
import { Campaign } from './campaign';
import { itemPrice, sellPrice, shopCatalog } from './armory';
import { ITEMS_BY_ID } from '../data';
import { classOf } from './unit';

function richCampaign(gold = 5000): Campaign {
  const campaign = Campaign.newGame();
  campaign.state.gold = gold;
  return campaign;
}

describe('shop catalog and prices', () => {
  it('unlocks gear tiers with chapter progress', () => {
    const early = shopCatalog(0);
    const late = shopCatalog(5);
    expect(early).toContain('short-sword');
    expect(early).not.toContain('gang-jian');
    expect(late).toContain('gang-jian');
    expect(early).toContain('restore-bean');
    expect(late).toContain('yin-shou');
  });

  it('prices scale with gear tier and sell at half', () => {
    const shortSword = ITEMS_BY_ID['short-sword'];
    const steelSword = ITEMS_BY_ID['gang-jian'];
    expect(itemPrice(shortSword)).toBeGreaterThan(0);
    expect(itemPrice(steelSword)).toBeGreaterThan(itemPrice(shortSword));
    expect(sellPrice(shortSword)).toBe(Math.floor(itemPrice(shortSword) / 2));
  });
});

describe('buying and selling', () => {
  it('buys items into inventory and deducts gold', () => {
    const campaign = richCampaign(1000);
    const before = campaign.state.gold;
    const result = campaign.buyItem('short-sword');
    expect(result.ok).toBe(true);
    expect(campaign.state.gold).toBe(before - itemPrice(ITEMS_BY_ID['short-sword']));
    expect(campaign.state.inventory['short-sword']).toBe(1);
  });

  it('rejects purchases outside the shop catalogue and without gold', () => {
    const campaign = richCampaign(0);
    expect(campaign.buyItem('ci-xiong-shuang-jian').ok).toBe(false);
    expect(campaign.buyItem('short-sword').ok).toBe(false);
  });

  it('sells inventory items at half price but not treasures', () => {
    const campaign = richCampaign(0);
    campaign.state.inventory['short-sword'] = 1;
    const result = campaign.sellItem('short-sword');
    expect(result.ok).toBe(true);
    expect(campaign.state.gold).toBe(sellPrice(ITEMS_BY_ID['short-sword']));
    expect(campaign.state.inventory['short-sword']).toBeUndefined();

    campaign.state.inventory['yi-tian-jian'] = 1;
    expect(campaign.sellItem('yi-tian-jian').ok).toBe(false);
  });
});

describe('equipment', () => {
  it('equips compatible weapons and returns them on unequip', () => {
    const campaign = richCampaign();
    campaign.buyItem('short-sword');
    const result = campaign.equipItem('cao-cao', 'short-sword');
    expect(result.ok).toBe(true);
    expect(campaign.roster.find((u) => u.defId === 'cao-cao')!.equip.weapon?.itemId).toBe(
      'short-sword',
    );
    expect(campaign.state.inventory['short-sword']).toBeUndefined();
    expect(campaign.unequipItem('cao-cao', 'weapon').ok).toBe(true);
    expect(campaign.state.inventory['short-sword']).toBe(1);
  });

  it('rejects weapons the class cannot use', () => {
    const campaign = richCampaign();
    campaign.buyItem('short-spear'); // 曹操 is a sword class
    const result = campaign.equipItem('cao-cao', 'short-spear');
    expect(result.ok).toBe(false);
    expect(classOf(campaign.roster[0]).weapon).toBe('sword');
  });

  it('swapping equipment returns the old piece to the inventory', () => {
    const campaign = richCampaign();
    campaign.buyItem('short-sword');
    campaign.equipItem('cao-cao', 'short-sword');
    campaign.buyItem('da-jian'); // not in tier-1 shop; force inventory
    campaign.state.inventory['da-jian'] = 1;
    expect(campaign.equipItem('cao-cao', 'da-jian').ok).toBe(true);
    expect(campaign.state.inventory['short-sword']).toBe(1);
  });
});

describe('promotion and fruit', () => {
  it('consumes a 印绶 and promotes at level 15', () => {
    const campaign = richCampaign();
    const cao = campaign.roster.find((u) => u.defId === 'cao-cao')!;
    cao.level = 15;
    campaign.state.inventory['yin-shou'] = 1;
    const result = campaign.promoteWithSeal('cao-cao');
    expect(result.ok).toBe(true);
    expect(cao.classId).toBe('lord-2');
    expect(cao.promotions).toBe(1);
    expect(campaign.state.inventory['yin-shou']).toBeUndefined();
  });

  it('rejects promotion below the level threshold', () => {
    const campaign = richCampaign();
    campaign.state.inventory['yin-shou'] = 1;
    expect(campaign.promoteWithSeal('cao-cao').ok).toBe(false);
    expect(campaign.state.inventory['yin-shou']).toBe(1);
  });

  it('applies stat fruit and EXP fruit', () => {
    const campaign = richCampaign();
    const cao = campaign.roster.find((u) => u.defId === 'cao-cao')!;
    const strBefore = cao.stats.str;
    campaign.state.inventory['wu-li-guo'] = 1;
    expect(campaign.useStatFruit('cao-cao', 'wu-li-guo').ok).toBe(true);
    expect(cao.stats.str).toBe(strBefore + 2);

    campaign.state.inventory['jing-yan-guo'] = 1;
    const levelBefore = cao.level;
    expect(campaign.useStatFruit('cao-cao', 'jing-yan-guo').ok).toBe(true);
    expect(cao.level).toBeGreaterThan(levelBefore);
    expect(cao.hp).toBe(cao.maxHp);
  });
});
