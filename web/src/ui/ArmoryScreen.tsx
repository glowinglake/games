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

const FRUIT_LABEL: Record<string, string> = {
  str: '武力',
  int: '智力',
  lead: '统率',
  agi: '敏捷',
  luck: '运气',
};

type Tab = 'shop' | 'equip' | 'promote' | 'fruit';

interface ArmoryScreenProps {
  campaign: Campaign;
  onExit: () => void;
  onHelp: () => void;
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

  function buy(item: ItemDef): void {
    notify(campaign.buyItem(item.id));
  }

  function sell(item: ItemDef): void {
    notify(campaign.sellItem(item.id));
  }

  function equip(item: ItemDef): void {
    if (!selectedUnit) return;
    notify(campaign.equipItem(selectedUnit.defId, item.id));
  }

  function unequip(slot: EquipSlot): void {
    if (!selectedUnit) return;
    notify(campaign.unequipItem(selectedUnit.defId, slot));
  }

  function useFruit(item: ItemDef): void {
    if (!selectedUnit) return;
    notify(campaign.useStatFruit(selectedUnit.defId, item.id));
  }

  function promote(): void {
    if (!selectedUnit) return;
    notify(campaign.promoteWithSeal(selectedUnit.defId));
  }

  const unitInventoryFor = (unit: Unit, slot: EquipSlot): ItemDef[] =>
    Object.entries(campaign.state.inventory)
      .filter(([id, count]) => count > 0 && ITEMS_BY_ID[id])
      .map(([id]) => ITEMS_BY_ID[id])
      .filter((item) => {
        if (equipmentSlotFor(item) !== slot) return false;
        return canEquip(unit, item);
      });

  const fruits = Object.entries(campaign.state.inventory)
    .filter(([id, count]) => count > 0 && ITEMS_BY_ID[id]?.fruit)
    .map(([id, count]) => ({ item: ITEMS_BY_ID[id], count }));

  const nextClass = selectedUnit
    ? Object.values(CLASSES_BY_ID).find(
        (candidate) =>
          candidate.lineId === classOf(selectedUnit).lineId &&
          candidate.tier === classOf(selectedUnit).tier + 1,
      )
    : undefined;

  return (
    <div className="armory-screen">
      <header className="battle-topbar">
        <div className="topbar-title">
          整备 <span className="topbar-stage">{campaign.stage.name}</span>
        </div>
        <div className="topbar-stats">
          <span>金 {campaign.state.gold}</span>
          <span>印绶 {yinShou}</span>
          <span>武将 {campaign.roster.length}</span>
          <span>野心 {campaign.state.ambition}</span>
        </div>
        <div className="topbar-actions">
          <button onClick={onHelp}>说明</button>
          <button onClick={onExit}>返回</button>
        </div>
      </header>

      <div className="armory-layout">
        <nav className="armory-tabs">
          {(
            [
              ['shop', '商店'],
              ['equip', '装备'],
              ['promote', '转职'],
              ['fruit', '果子'],
            ] as Array<[Tab, string]>
          ).map(([key, label]) => (
            <button
              key={key}
              className={`armory-tab ${tab === key ? 'active' : ''}`}
              onClick={() => {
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
                <h2>商店 · 购买</h2>
                <p className="muted">
                  随章节推进解锁更高阶装备。价格为近似值（原版价目未公开）。
                </p>
                <div className="shop-list">
                  {catalog.map((id) => {
                    const item = ITEMS_BY_ID[id];
                    if (!item) return null;
                    const price = itemPrice(item);
                    return (
                      <div key={id} className="shop-row">
                        <div className="shop-name">
                          <span>{item.name}</span>
                          <span className="muted">
                            {item.kind === 'weapon' && item.weaponType
                              ? WEAPON_LABEL[item.weaponType]
                              : item.kind === 'armor'
                                ? '防具'
                                : item.kind === 'accessory'
                                  ? '饰品'
                                  : item.kind === 'promotion'
                                    ? '转职'
                                    : '消耗品'}
                          </span>
                        </div>
                        <span className="shop-price">{price} 金</span>
                        <button
                          disabled={campaign.state.gold < price}
                          onClick={() => buy(item)}
                        >
                          购买
                        </button>
                      </div>
                    );
                  })}
                </div>
              </section>

              <section className="armory-panel">
                <h2>仓库 · 出售</h2>
                <p className="muted">出售价为买入价的一半；宝物不可出售。</p>
                {sellables.length === 0 && <p className="muted">仓库为空。</p>}
                <div className="shop-list">
                  {sellables.map(({ item, count }) => (
                    <div key={item.id} className="shop-row">
                      <div className="shop-name">
                        <span>{item.name}</span>
                        <span className="muted">×{count}</span>
                      </div>
                      <span className="shop-price">{sellPrice(item)} 金</span>
                      <button onClick={() => sell(item)}>卖出</button>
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
                      key={unit.defId}
                      className={`unit-pick ${unit.defId === selectedUnit?.defId ? 'active' : ''}`}
                      onClick={() => setSelectedUnitId(unit.defId)}
                    >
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
                    <h2>
                      {selectedUnit.name}
                      <span className="muted"> · {classOf(selectedUnit).name} Lv {selectedUnit.level}</span>
                    </h2>
                    <div className="equip-slots">
                      {(['weapon', 'armor', 'accessory'] as EquipSlot[]).map((slot) => {
                        const equipped = selectedUnit.equip[slot];
                        const item = equipped ? ITEMS_BY_ID[equipped.itemId] : undefined;
                        return (
                          <div key={slot} className="equip-slot">
                            <span className="equip-slot-label">{SLOT_LABEL[slot]}</span>
                            <span className="equip-slot-item">
                              {item ? `${item.name} Lv${equipped!.level}` : '—'}
                            </span>
                            {item && (
                              <button onClick={() => unequip(slot)}>卸下</button>
                            )}
                          </div>
                        );
                      })}
                    </div>
                    <p className="muted">
                      可用武器类型：{WEAPON_LABEL[classOf(selectedUnit).weapon] ?? '—'}；防具/饰品无限制。
                    </p>

                    {(['weapon', 'armor', 'accessory'] as EquipSlot[]).map((slot) => {
                      const candidates = unitInventoryFor(selectedUnit, slot);
                      return (
                        <div key={slot} className="inventory-group">
                          <h3>可装备的{SLOT_LABEL[slot]}</h3>
                          {candidates.length === 0 && <p className="muted">无。</p>}
                          <div className="inventory-list">
                            {candidates.map((item) => (
                              <div key={item.id} className="inventory-row">
                                <span>{item.name}</span>
                                <span className="muted">
                                  持有 {campaign.state.inventory[item.id] ?? 0}
                                </span>
                                <button onClick={() => equip(item)}>装备</button>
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
              <h2>转职 · 印绶</h2>
              <p className="muted">
                等级 ≥15 可用印绶转第 2 阶段，≥30 转第 3 阶段（上限 Lv50）。现有印绶 {yinShou} 枚。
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
                      <span className="unit-pick-name">{unit.name}</span>
                      <span>
                        {cls.name} Lv {unit.level}
                        {target ? ` → ${target.name}` : '（最终形态）'}
                      </span>
                      <button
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
              {nextClass && selectedUnit && (
                <p className="muted">
                  当前选中：{selectedUnit.name} → {nextClass.name}
                </p>
              )}
            </section>
          )}

          {tab === 'fruit' && (
            <div className="armory-columns">
              <section className="armory-panel">
                <h2>选择武将</h2>
                <div className="unit-pick-list">
                  {campaign.roster.map((unit) => (
                    <button
                      key={unit.defId}
                      className={`unit-pick ${unit.defId === selectedUnit?.defId ? 'active' : ''}`}
                      onClick={() => setSelectedUnitId(unit.defId)}
                    >
                      <span className="unit-pick-name">{unit.name}</span>
                      <span className="muted">
                        {classOf(unit).name} · Lv {unit.level}
                      </span>
                    </button>
                  ))}
                </div>
              </section>
              <section className="armory-panel">
                <h2>果子</h2>
                {!fruits.length && <p className="muted">仓库中没有果子。</p>}
                <div className="inventory-list">
                  {fruits.map(({ item, count }) => (
                    <div key={item.id} className="inventory-row">
                      <span>{item.name}</span>
                      <span className="muted">×{count}</span>
                      <button onClick={() => useFruit(item)}>使用</button>
                    </div>
                  ))}
                </div>
                {selectedUnit && (
                  <>
                    <h3>{selectedUnit.name} 的能力</h3>
                    <table className="stat-table">
                      <thead>
                        <tr>
                          <th>能力</th>
                          <th>数值</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          <td>武力</td>
                          <td>{selectedUnit.stats.str}</td>
                        </tr>
                        <tr>
                          <td>智力</td>
                          <td>{selectedUnit.stats.int}</td>
                        </tr>
                        <tr>
                          <td>统率</td>
                          <td>{selectedUnit.stats.lead}</td>
                        </tr>
                        <tr>
                          <td>敏捷</td>
                          <td>{selectedUnit.stats.agi}</td>
                        </tr>
                        <tr>
                          <td>运气</td>
                          <td>{selectedUnit.stats.luck}</td>
                        </tr>
                      </tbody>
                    </table>
                    <p className="muted">
                      果子 +{FRUIT_LABEL.str === '武力' ? 2 : 2} 基础值，可跨过 90/70/50 成长阈值。
                      当前面板：攻 {abilities(selectedUnit).atk} / 精 {abilities(selectedUnit).mag} / 防{' '}
                      {abilities(selectedUnit).def} / 爆 {abilities(selectedUnit).spd} / 士{' '}
                      {abilities(selectedUnit).mor}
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
