import { useMemo, useState } from 'react';
import type { Campaign } from '../core/campaign';
import {
  canEquip,
  equipmentSlotFor,
  itemPrice,
  sellPrice,
  shopCatalog,
  type EquipSlot,
} from '../core/armory';
import { abilities, canPromote, classOf } from '../core/unit';
import { CLASSES_BY_ID, ITEMS_BY_ID } from '../data';
import type { ItemDef, Unit } from '../core/types';
import { sfx } from '../render/audio';
import { ItemKindIcon } from './Icons';
import { unitPortraitUrl } from './portraits';

const WEAPON_LABEL: Record<string, string> = {
  sword: '剑',
  spear: '枪',
  bow: '弓',
  staff: '棍',
  fan: '扇',
  cannon: '炮车',
  none: '无',
};

const SLOT_LABEL: Record<EquipSlot, string> = {
  weapon: '武器',
  armor: '防具',
  accessory: '饰品',
};

type Tab = 'shop' | 'equip' | 'promote' | 'fruit';

interface ArmoryScreenProps {
  campaign: Campaign;
  onExit: () => void;
  onHelp: () => void;
}

function itemStatSummary(item: ItemDef): string {
  const parts: string[] = [];
  if (item.bonus?.atk) parts.push(`攻+${item.bonus.atk}`);
  if (item.bonus?.mag) parts.push(`精+${item.bonus.mag}`);
  if (item.bonus?.def) parts.push(`防+${item.bonus.def}`);
  if (item.bonus?.spd) parts.push(`爆+${item.bonus.spd}`);
  if (item.bonus?.mor) parts.push(`士+${item.bonus.mor}`);
  if (item.bonus?.hp) parts.push(`HP+${item.bonus.hp}`);
  if (item.bonus?.mp) parts.push(`MP+${item.bonus.mp}`);
  if (item.consume?.hp) parts.push(`回复HP+${item.consume.hp}`);
  if (item.consume?.mp) parts.push(`回复MP+${item.consume.mp}`);
  if (item.consume?.cureAll) parts.push('解除异常');
  if (item.fruit) parts.push(`永久提升基础能力+${item.fruit.amount}`);
  if (item.kind === 'promotion') parts.push('Lv15/30 兵种晋升');
  return parts.join(' · ') || '军备物资';
}

export function ArmoryScreen({ campaign, onExit, onHelp }: ArmoryScreenProps) {
  const [tab, setTab] = useState<Tab>('shop');
  const [, setVersion] = useState(0);
  const [message, setMessage] = useState('');
  const [selectedUnitId, setSelectedUnitId] = useState<string | undefined>(
    campaign.roster[0]?.defId,
  );

  const refresh = () => setVersion((value) => value + 1);
  const selectedUnit =
    campaign.roster.find((unit) => unit.defId === selectedUnitId) ?? campaign.roster[0];

  function notify(result: { ok: boolean; message: string }): void {
    if (result.ok) sfx.select();
    else sfx.cancel();
    setMessage(result.message);
    refresh();
  }

  const catalog = useMemo(
    () => shopCatalog(campaign.state.stageIndex),
    [campaign.state.stageIndex],
  );

  const sellables = useMemo(
    () =>
      Object.entries(campaign.state.inventory)
        .filter(([id, count]) => count > 0 && ITEMS_BY_ID[id] && !ITEMS_BY_ID[id].treasure)
        .map(([id, count]) => ({ item: ITEMS_BY_ID[id], count })),
    [campaign.state.inventory],
  );

  const yinShou = campaign.state.inventory['yin-shou'] ?? 0;

  const unitInventoryFor = (unit: Unit, slot: EquipSlot): ItemDef[] =>
    Object.entries(campaign.state.inventory)
      .filter(([id, count]) => count > 0 && ITEMS_BY_ID[id])
      .map(([id]) => ITEMS_BY_ID[id])
      .filter((item) => equipmentSlotFor(item) === slot && canEquip(unit, item));

  const fruits = Object.entries(campaign.state.inventory)
    .filter(([id, count]) => count > 0 && ITEMS_BY_ID[id]?.fruit)
    .map(([id, count]) => ({ item: ITEMS_BY_ID[id], count }));

  return (
    <div className="armory-screen with-scene-bg">
      <img
        className="scene-bg-img"
        src={`${import.meta.env.BASE_URL}assets/war-tent-bg.jpg`}
        alt=""
        aria-hidden="true"
      />
      <div className="scene-bg-scrim" aria-hidden="true" />
      <header className="battle-topbar">
        <div className="topbar-title">
          军备整备 <span className="topbar-stage">{campaign.stage.name}</span>
        </div>
        <div className="topbar-stats">
          <span className="stat-pill">军资 {campaign.state.gold} 金</span>
          <span className="stat-pill">印绶 {yinShou}</span>
          <span className="stat-pill">武将 {campaign.roster.length}</span>
          <span className="stat-pill">野心 {campaign.state.ambition}</span>
        </div>
        <div className="topbar-actions">
          <button type="button" onClick={onHelp}>说明</button>
          <button type="button" onClick={onExit}>返回出阵</button>
        </div>
      </header>

      <div className="armory-layout">
        <nav className="armory-tabs">
          {(
            [
              ['shop', '商店买卖'],
              ['equip', '武将装备'],
              ['promote', '印绶转职'],
              ['fruit', '能力果子'],
            ] as Array<[Tab, string]>
          ).map(([key, label]) => (
            <button
              type="button"
              key={key}
              className={`armory-tab ${tab === key ? 'active' : ''}`}
              onClick={() => {
                sfx.click();
                setTab(key);
                setMessage('');
              }}
            >
              {label}
            </button>
          ))}
          {message && <div className="armory-message">{message}</div>}
        </nav>

        <main className="armory-main">
          {tab === 'shop' && (
            <div className="armory-columns">
              <section className="armory-panel">
                <h2>军需商店 · 购入</h2>
                <p className="muted">随章节推进解锁更高阶兵刃、铠甲与补给品。</p>
                <div className="shop-list">
                  {catalog.map((id) => {
                    const item = ITEMS_BY_ID[id];
                    if (!item) return null;
                    const price = itemPrice(item);
                    return (
                      <div key={id} className="shop-row">
                        <div className="shop-name">
                          <span className="shop-item-title">
                            <ItemKindIcon
                              kind={item.kind}
                              weaponType={item.weaponType}
                              isFruit={!!item.fruit}
                              isTreasure={item.treasure}
                              size={26}
                            />
                            {item.name}
                          </span>
                          <span className="muted shop-item-desc">{itemStatSummary(item)}</span>
                        </div>
                        <span className="shop-price">{price} 金</span>
                        <button
                          type="button"
                          disabled={campaign.state.gold < price}
                          onClick={() => notify(campaign.buyItem(item.id))}
                        >
                          购买
                        </button>
                      </div>
                    );
                  })}
                </div>
              </section>

              <section className="armory-panel">
                <h2>军需仓库 · 变卖</h2>
                <p className="muted">出售价为购入价的一半；传世宝物不可出售。</p>
                {sellables.length === 0 && <p className="muted">仓库中暂无可出售物资。</p>}
                <div className="shop-list">
                  {sellables.map(({ item, count }) => (
                    <div key={item.id} className="shop-row">
                      <div className="shop-name">
                        <span className="shop-item-title">
                          <ItemKindIcon kind={item.kind} weaponType={item.weaponType} />
                          {item.name} <em className="muted">×{count}</em>
                        </span>
                        <span className="muted shop-item-desc">{itemStatSummary(item)}</span>
                      </div>
                      <span className="shop-price">{sellPrice(item)} 金</span>
                      <button type="button" onClick={() => notify(campaign.sellItem(item.id))}>
                        卖出
                      </button>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          )}

          {tab === 'equip' && (
            <div className="armory-columns">
              <section className="armory-panel">
                <h2>武将名册</h2>
                <div className="unit-pick-list">
                  {campaign.roster.map((unit) => (
                    <button
                      type="button"
                      key={unit.defId}
                      className={`unit-pick ${unit.defId === selectedUnit?.defId ? 'active' : ''}`}
                      onClick={() => {
                        sfx.click();
                        setSelectedUnitId(unit.defId);
                      }}
                    >
                      <img src={unitPortraitUrl(unit)} alt="" className="unit-pick-portrait" />
                      <span className="unit-pick-name">{unit.name}</span>
                      <span className="muted">
                        {classOf(unit).name} · Lv {unit.level}
                      </span>
                    </button>
                  ))}
                </div>
              </section>

              <section className="armory-panel">
                {selectedUnit && (
                  <>
                    <div className="armory-unit-hero">
                      <img
                        src={unitPortraitUrl(selectedUnit)}
                        alt={selectedUnit.name}
                        className="armory-hero-portrait"
                      />
                      <div>
                        <h2>
                          {selectedUnit.name}
                          <span className="muted">
                            {' '}· {classOf(selectedUnit).name} Lv {selectedUnit.level}
                          </span>
                        </h2>
                        <p className="muted">
                          攻 {abilities(selectedUnit).atk} / 精 {abilities(selectedUnit).mag} / 防{' '}
                          {abilities(selectedUnit).def} / 爆 {abilities(selectedUnit).spd} / 士{' '}
                          {abilities(selectedUnit).mor}
                        </p>
                      </div>
                    </div>

                    <div className="equip-slots">
                      {(['weapon', 'armor', 'accessory'] as EquipSlot[]).map((slot) => {
                        const equipped = selectedUnit.equip[slot];
                        const item = equipped ? ITEMS_BY_ID[equipped.itemId] : undefined;
                        const maxExp = item?.treasure ? 200 : 100;
                        return (
                          <div key={slot} className="equip-slot">
                            <span className="equip-slot-label">
                              <ItemKindIcon
                                kind={slot}
                                weaponType={item?.weaponType}
                                isTreasure={item?.treasure}
                                size={24}
                              />
                              {SLOT_LABEL[slot]}
                            </span>
                            <div className="equip-slot-item">
                              <div>{item ? `${item.name} Lv${equipped!.level}` : '未装备'}</div>
                              {item && equipped && slot !== 'accessory' && equipped.level < item.maxLevel && (
                                <div className="equip-xp-row">
                                  <div className="equip-xp-bar">
                                    <div
                                      className="equip-xp-fill"
                                      style={{ width: `${Math.min(100, (equipped.exp / maxExp) * 100)}%` }}
                                    />
                                  </div>
                                  <span className="muted">熟练 {equipped.exp}/{maxExp}</span>
                                </div>
                              )}
                            </div>
                            {item && (
                              <button
                                type="button"
                                onClick={() => notify(campaign.unequipItem(selectedUnit.defId, slot))}
                              >
                                卸下
                              </button>
                            )}
                          </div>
                        );
                      })}
                    </div>
                    <p className="muted">
                      适用兵刃：{WEAPON_LABEL[classOf(selectedUnit).weapon] ?? '—'}；防具与饰品全兵种通用。
                    </p>

                    {(['weapon', 'armor', 'accessory'] as EquipSlot[]).map((slot) => {
                      const candidates = unitInventoryFor(selectedUnit, slot);
                      return (
                        <div key={slot} className="inventory-group">
                          <h3>可装备的{SLOT_LABEL[slot]}</h3>
                          {candidates.length === 0 && <p className="muted">仓库中暂无可用{SLOT_LABEL[slot]}。</p>}
                          <div className="inventory-list">
                            {candidates.map((item) => (
                              <div key={item.id} className="inventory-row">
                                <div className="shop-name">
                                  <span className="shop-item-title">
                                    <ItemKindIcon kind={item.kind} weaponType={item.weaponType} />
                                    {item.name}
                                  </span>
                                  <span className="muted shop-item-desc">{itemStatSummary(item)}</span>
                                </div>
                                <span className="muted">
                                  持有 {campaign.state.inventory[item.id] ?? 0}
                                </span>
                                <button
                                  type="button"
                                  onClick={() => notify(campaign.equipItem(selectedUnit.defId, item.id))}
                                >
                                  装备
                                </button>
                              </div>
                            ))}
                          </div>
                        </div>
                      );
                    })}
                  </>
                )}
              </section>
            </div>
          )}

          {tab === 'promote' && (
            <section className="armory-panel wide">
              <h2>印绶转职</h2>
              <p className="muted">
                武将等级 ≥15 可消耗印绶晋升二阶，≥30 晋升三阶（上限 Lv50）。现有印绶 {yinShou} 枚。
              </p>
              <div className="inventory-list">
                {campaign.roster.map((unit) => {
                  const cls = classOf(unit);
                  const eligible = canPromote(unit);
                  const target = Object.values(CLASSES_BY_ID).find(
                    (candidate) =>
                      candidate.lineId === cls.lineId && candidate.tier === cls.tier + 1,
                  );
                  return (
                    <div key={unit.defId} className="inventory-row">
                      <span className="unit-pick-name with-avatar">
                        <img src={unitPortraitUrl(unit)} alt="" className="unit-pick-portrait" />
                        {unit.name}
                      </span>
                      <span>
                        {cls.name} Lv {unit.level}
                        {target ? ` → ${target.name}` : '（已达最终形态）'}
                      </span>
                      <button
                        type="button"
                        disabled={!eligible || yinShou <= 0}
                        onClick={() => {
                          setSelectedUnitId(unit.defId);
                          notify(campaign.promoteWithSeal(unit.defId));
                        }}
                      >
                        转职
                      </button>
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          {tab === 'fruit' && (
            <div className="armory-columns">
              <section className="armory-panel">
                <h2>选择武将</h2>
                <div className="unit-pick-list">
                  {campaign.roster.map((unit) => (
                    <button
                      type="button"
                      key={unit.defId}
                      className={`unit-pick ${unit.defId === selectedUnit?.defId ? 'active' : ''}`}
                      onClick={() => {
                        sfx.click();
                        setSelectedUnitId(unit.defId);
                      }}
                    >
                      <img src={unitPortraitUrl(unit)} alt="" className="unit-pick-portrait" />
                      <span className="unit-pick-name">{unit.name}</span>
                      <span className="muted">
                        {classOf(unit).name} · Lv {unit.level}
                      </span>
                    </button>
                  ))}
                </div>
              </section>
              <section className="armory-panel">
                <h2>能力果子</h2>
                {!fruits.length && <p className="muted">仓库中暂无果子。</p>}
                <div className="inventory-list">
                  {fruits.map(({ item, count }) => (
                    <div key={item.id} className="inventory-row">
                      <span>{item.name}</span>
                      <span className="muted">×{count}</span>
                      <button
                        type="button"
                        onClick={() =>
                          selectedUnit && notify(campaign.useStatFruit(selectedUnit.defId, item.id))
                        }
                      >
                        使用
                      </button>
                    </div>
                  ))}
                </div>
                {selectedUnit && (
                  <>
                    <h3>{selectedUnit.name} 的基础能力</h3>
                    <table className="stat-table">
                      <thead>
                        <tr>
                          <th>能力</th>
                          <th>基础值</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr><td>武力</td><td>{selectedUnit.stats.str}</td></tr>
                        <tr><td>智力</td><td>{selectedUnit.stats.int}</td></tr>
                        <tr><td>统率</td><td>{selectedUnit.stats.lead}</td></tr>
                        <tr><td>敏捷</td><td>{selectedUnit.stats.agi}</td></tr>
                        <tr><td>运气</td><td>{selectedUnit.stats.luck}</td></tr>
                      </tbody>
                    </table>
                    <p className="muted">
                      每颗果子永久提升 +2 基础能力值，跨过 90 / 70 / 50 门槛可提升升级成长适性。
                    </p>
                  </>
                )}
              </section>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
