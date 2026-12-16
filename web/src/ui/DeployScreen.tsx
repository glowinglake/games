import { useMemo, useState } from 'react';
import type { Campaign } from '../core/campaign';
import type { StageDef } from '../core/types';
import { classOf, moveRangeOf } from '../core/unit';
import { UNITS_BY_ID } from '../data';

const WEATHER_LABEL: Record<string, string> = {
  sunny: '晴',
  cloudy: '阴',
  rain: '雨',
  snow: '雪',
};

function victoryText(stage: StageDef): string {
  const condition = stage.victory;
  switch (condition.kind) {
    case 'defeatAll':
      return '全灭敌军';
    case 'defeatBosses':
      return `击破 ${(condition.unitIds ?? []).map((id) => UNITS_BY_ID[id]?.name ?? id).join('、')}`;
    case 'defeatUnit':
      return `击破 ${(condition.unitIds ?? []).map((id) => UNITS_BY_ID[id]?.name ?? id).join('、')}`;
    case 'surviveTurns':
      return `坚守 ${condition.turns ?? 0} 回合`;
    case 'escape':
      return '曹操抵达指定地点';
    default:
      return '达成胜利条件';
  }
}

interface DeployScreenProps {
  campaign: Campaign;
  onStart: (unitIds: string[]) => void;
  onArmory: () => void;
  onTitle: () => void;
  onHelp: () => void;
}

export function DeployScreen({ campaign, onStart, onArmory, onTitle, onHelp }: DeployScreenProps) {
  const stage = campaign.stage;
  const slots = stage.deploy.length;
  const [selected, setSelected] = useState<string[]>(() => campaign.defaultDeployment(stage));

  const selectedNames = useMemo(
    () => selected.map((id) => UNITS_BY_ID[id]?.name ?? id),
    [selected],
  );

  const enemySummary = useMemo(() => {
    const counts = new Map<string, number>();
    for (const spawn of stage.enemies) {
      const name = UNITS_BY_ID[spawn.unitId]?.name ?? spawn.unitId;
      counts.set(name, (counts.get(name) ?? 0) + 1);
    }
    return [...counts.entries()];
  }, [stage]);

  function toggle(defId: string): void {
    setSelected((previous) => {
      if (previous.includes(defId)) return previous.filter((id) => id !== defId);
      if (previous.length >= slots) return previous;
      return [...previous, defId];
    });
  }

  return (
    <div className="deploy-screen">
      <header className="battle-topbar">
        <div className="topbar-title">
          三國志曹操傳
          <span className="topbar-stage">
            {stage.chapter} · {stage.name}
          </span>
        </div>
        <div className="topbar-stats">
          <span>天气 {WEATHER_LABEL[stage.weather ?? 'sunny']}</span>
          <span>目标 {victoryText(stage)}</span>
          <span>金 {campaign.state.gold}</span>
          <span>野心 {campaign.state.ambition}</span>
        </div>
        <div className="topbar-actions">
          <button onClick={onArmory}>整备</button>
          <button onClick={onHelp}>说明</button>
          <button onClick={onTitle}>返回标题</button>
        </div>
      </header>

      <main className="deploy-layout">
        <section className="deploy-panel">
          <h2>出战准备</h2>
          <p className="muted">
            选择不超过 <strong>{slots}</strong> 名武将出战。按选择顺序部署到战场。
          </p>

          <div className="deploy-slots">
            {Array.from({ length: slots }).map((_, index) => {
              const defId = selected[index];
              return (
                <div key={index} className={`deploy-slot ${defId ? 'filled' : ''}`}>
                  <span className="slot-index">{index + 1}</span>
                  <span>{defId ? (UNITS_BY_ID[defId]?.name ?? defId) : '空位'}</span>
                </div>
              );
            })}
          </div>

          <div className="deploy-summary">
            <h3>敌军情报</h3>
            <div className="enemy-tags">
              {enemySummary.map(([name, count]) => (
                <span key={name} className="enemy-tag">
                  {name} ×{count}
                </span>
              ))}
            </div>
            <h3>战场情报</h3>
            <ul className="stage-facts">
              <li>胜利条件：{victoryText(stage)}</li>
              <li>失败条件：曹操撤退</li>
              <li>胜利奖励：{stage.rewardGold ?? 0} 金</li>
              {stage.branch && (
                <li>本战后将根据剧情选择决定进军路线。</li>
              )}
            </ul>
          </div>

          <div className="deploy-actions">
            <button
              className="menu-button primary"
              disabled={selected.length === 0}
              onClick={() => onStart(selected)}
            >
              出战（{selected.length}/{slots}）
            </button>
            <button
              className="menu-button"
              onClick={() => setSelected(campaign.defaultDeployment(stage))}
            >
              自动编成
            </button>
          </div>
        </section>

        <section className="deploy-panel roster-panel">
          <h2>武将名册</h2>
          <p className="muted">点击武将加入/移出出战名单。已有武将：{campaign.roster.length} 名。</p>
          <div className="roster-grid">
            {campaign.roster.map((unit) => {
              const order = selected.indexOf(unit.defId);
              const shown = UNITS_BY_ID[unit.defId]?.name ?? unit.name;
              return (
                <button
                  key={unit.defId}
                  className={`roster-card ${order >= 0 ? 'selected' : ''}`}
                  onClick={() => toggle(unit.defId)}
                  title={order >= 0 ? '点击移出出战名单' : '点击加入出战名单'}
                >
                  <div className="roster-head">
                    <span className="roster-name">{shown}</span>
                    <span className="roster-class">{classOf(unit).name}</span>
                  </div>
                  <div className="roster-meta">
                    Lv {unit.level} · HP {unit.maxHp} · 移动 {moveRangeOf(unit)}
                  </div>
                  {order >= 0 && <span className="roster-order">{order + 1}</span>}
                </button>
              );
            })}
          </div>
          {selectedNames.length > 0 && (
            <p className="deploy-selected-line">已选：{selectedNames.join('、')}</p>
          )}
        </section>
      </main>
    </div>
  );
}
