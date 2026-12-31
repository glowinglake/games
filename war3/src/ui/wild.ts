import { type WildSide } from '../factions/wild/rosters.ts'
import { type Kind, type UpgradeId, UPGRADE_DEFS } from '../game.ts'
import { t } from '../preferences.ts'
export function guide(side: WildSide) {
  return side === 'orc'
    ? t(
        '<p>F8 选搬运工，右键采集。每次运回木材获得一点战意。攻击敌方建筑掠夺两枚金币和一点战意。</p><p>B → A 建誓火祭坛，免费召唤第一位英雄。B → B 建战斧营，B → F 建兽皮帐增加人口。</p><p>劈斧兵、狼骑兵或营地按 V 消耗两点战意加速身边友军。巫医或祭坛按 V 消耗三点召唤焰狼。摧毁东岸星枝古树。</p>',
        '<p>F8 selects a Hauler. Right-click a mine or grove. Each timber delivery earns 1 Fury. Each troop hit on an enemy building earns 2 gold and 1 Fury.</p><p>B → A builds an Oath Pyre for your first free hero. B → B builds an Axe Lodge. B → F adds food with a Hide Tent.</p><p>Press V on Cleavers, Wolf Riders or the Camp to spend 2 Fury on War Drums. Spend 3 at a Pyre or Bonemender to call wolves. Destroy the eastern Starbough Tree.</p>',
      )
    : t(
        '<p>F8 选星火灵。右键林场原地采木，右键金矿运金。星枝古树与月露池会积攒月露。夜晚积攒更快，视野扩大，未锁定目标的部队恢复生命。</p><p>B → A 建月辉祭坛，免费召唤第一位英雄。B → B 建棘叶庭，B → F 建月露池。</p><p>在古树、月露池或花语者按 V 消耗两点月露恢复生命与法力。长弓手或星术师按 V 消耗三点束缚敌人。摧毁东岸烬牙营地。</p>',
        '<p>F8 selects a Spark. Right-click a grove to gather in place or a mine to carry gold. Trees and Dew Pools collect Dew faster after dusk. At night troops see farther and regenerate while disengaged.</p><p>B → A builds a Moon Dais for a free hero. B → B builds a Thorn Hall. B → F grows a Dew Pool.</p><p>Press V on the Tree, Pool or a Bloomkeeper to spend 2 Dew on healing and mana. Longbows and Starseers spend 3 to bind a group. Destroy the eastern Cinderjaw Camp.</p>',
      )
}
export function wildInfo(side: WildSide, k: Kind) {
  const orc = side === 'orc'
  switch (k) {
    case 'worker':
      return orc
        ? t('运回木材获得战意 · B 建造', 'Timber earns Fury · B builds')
        : t('在林场原地采木 · B 建造', 'Channel groves for lumber · B builds')
    case 'keep':
      return orc
        ? t('训练搬运工 · V 战鼓', 'Train Haulers · V War Drums')
        : t('训练星火灵 · V 月露涌泉', 'Train Sparks · V Dewspring')
    case 'altar':
      return t('召唤或复活英雄。首位免费。', 'Summon or revive heroes. First hero free.')
    case 'farm':
      return orc
        ? t('增加六点人口', 'Adds 6 food')
        : t('人口 +6 · 收集月露 · V 治疗', '+6 food · Collect Dew · V to heal')
    case 'barracks':
      return t('训练步兵、射手、骑兵与弩车', 'Infantry, ranged troops, cavalry and siege')
    case 'mill':
      return orc
        ? t('木材交付与升级', 'Drop off timber and research upgrades')
        : t('采木与建筑强化', 'Lumber and building upgrades')
    case 'blacksmith':
      return t('强化武器与护甲', 'Research weapons and armor')
    case 'vault':
      return t('为英雄购买物品', 'Purchase hero items')
    case 'sanctum':
      return t('训练施法者与反魔法部队 · 需要二阶', 'Casters and anti-magic troops · Tier 2')
    case 'workshop':
      return t('侦察与攻城 · 需要二阶和锻造建筑', 'Scouts and siege · Tier 2 and forge')
    case 'aviary':
      return t('训练空军 · 需要三阶和伐木建筑', 'Flying troops · Tier 3 and mill')
    case 'scout_tower':
      return t('侦察并升级为三种防御塔', 'Scout and upgrade to one of three defenses')
    case 'knight':
      return t('重骑兵 · 需要三阶和锻造建筑', 'Heavy cavalry · Tier 3 and forge')
    case 'tank':
      return t('魔免攻城兽 · 需要三阶', 'Spell-immune siege beast · Tier 3')
    case 'guard':
      return orc
        ? t('前排战士 · V 战鼓', 'Frontline · V War Drums')
        : t('长柄武器守卫', 'Long-reach infantry')
    case 'archer':
      return orc
        ? t('投矛对空与对地', 'Ground and air attacker')
        : t('长射程 · V 棘网', 'Long range · V Briar Net')
    default:
      return ''
  }
}

export function researchInfo(side: WildSide, id: UpgradeId, name: (k: Kind) => string) {
  const byRole = (roles: Kind[], bonus: string) => roles.map((k) => name(k)).join(' · ') + ' ' + bonus
  switch (id) {
    case 'lumber':
      return side === 'nightelf'
        ? t('每次采木额外获得3木材', '+3 lumber per grove harvest')
        : t('每次运回额外获得5木材', '+5 lumber per trip')
    case 'longRifles':
      return byRole(['archer'], t('射程 +45', '+45 range'))
    case 'animalWar':
      return byRole(['knight', 'gryphon', 'dragonhawk'], t('生命 +120', '+120 HP'))
    case 'defend':
      return byRole(['guard'], t('可防御，穿刺伤害减半', 'can block half of piercing damage'))
    case 'controlMagic':
      return byRole(['breaker'], t('增强法术窃取', 'stronger Spell Steal'))
    case 'flak':
      return byRole(['copter'], t('对空溅射', 'splash damage against flyers'))
    case 'barrage':
      return byRole(['tank'], t('攻击时伤害周围敌人', 'damages nearby enemies on hit'))
    case 'siegecraft':
      return t('解锁 ', 'Unlock ') + name('ballista')
    case 'stormHammers':
      return byRole(['gryphon'], t('攻击弹射', 'bouncing attacks'))
    case 'meleeAtk':
      return byRole(['guard', 'militia', 'knight'], t('攻击 +3', '+3 attack'))
    case 'rangedAtk':
      return byRole(['archer', 'mortar', 'tank', 'copter'], t('攻击 +3', '+3 attack'))
    case 'plateArmor':
      return t('重甲与近战部队护甲 +2', '+2 armor for heavy and melee troops')
    case 'leatherArmor':
      return t('轻甲与飞行部队护甲 +2', '+2 armor for light and flying troops')
    default:
      return t(UPGRADE_DEFS[id].descZh, UPGRADE_DEFS[id].descEn)
  }
}
