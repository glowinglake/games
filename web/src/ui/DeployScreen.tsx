import { useEffect, useMemo, useRef, useState } from 'react';
import type { Campaign } from '../core/campaign';
import type { Difficulty, StageDef } from '../core/types';
import { abilities, classOf, moveRangeOf } from '../core/unit';
import { UNITS_BY_ID } from '../data';
import { sfx } from '../render/audio';
import { portraitUrlByDefId, unitPortraitUrl } from './portraits';

const WEATHER_LABEL: Record<string, string> = {
  sunny: '晴',
  cloudy: '阴',
  rain: '雨',
  snow: '雪',
};

const MINIMAP_COLOR: Record<string, string> = {
  plain: '#927e58',
  grass: '#587842',
  forest: '#2e5128',
  mountain: '#6f695d',
  wasteland: '#967c5c',
  shallow: '#6aa4a8',
  river: '#2c5885',
  bridge: '#a67f48',
  city: '#8a8479',
  house: '#8c5d3c',
  camp: '#b08b49',
  tower: '#635c50',
  treasure: '#c2983e',
  wall: '#4d4842',
};

function victoryText(stage: StageDef): string {
  const condition = stage.victory;
  switch (condition.kind) {
    case 'defeatAll':
      return '全灭敌军';
    case 'defeatBosses':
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

function StageMinimap({ stage, selectedCount }: { stage: StageDef; selectedCount: number }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const rows = stage.map.length;
    const cols = stage.map[0]?.length ?? 1;
    const cell = 14;
    canvas.width = cols * cell;
    canvas.height = rows * cell;

    for (let y = 0; y < rows; y++) {
      for (let x = 0; x < cols; x++) {
        const ch = stage.map[y][x];
        const terrainId = stage.legend[ch] ?? 'plain';
        ctx.fillStyle = MINIMAP_COLOR[terrainId] ?? '#887755';
        ctx.fillRect(x * cell, y * cell, cell, cell);
      }
    }

    // Subtle grid
    ctx.strokeStyle = 'rgba(0,0,0,0.16)';
    ctx.lineWidth = 0.5;
    for (let x = 0; x <= cols; x++) {
      ctx.beginPath();
      ctx.moveTo(x * cell, 0);
      ctx.lineTo(x * cell, rows * cell);
      ctx.stroke();
    }
    for (let y = 0; y <= rows; y++) {
      ctx.beginPath();
      ctx.moveTo(0, y * cell);
      ctx.lineTo(cols * cell, y * cell);
      ctx.stroke();
    }

    const drawMarker = (x: number, y: number, fill: string, stroke: string, radius = 4.5) => {
      ctx.fillStyle = fill;
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.arc(x * cell + cell / 2, y * cell + cell / 2, radius, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    };

    for (const ally of stage.allies ?? []) {
      drawMarker(ally.cell.x, ally.cell.y, '#4ac98a', '#0c2416');
    }
    for (const enemy of stage.enemies) {
      const isBoss = enemy.ai === 'boss' || UNITS_BY_ID[enemy.unitId]?.commander;
      drawMarker(enemy.cell.x, enemy.cell.y, isBoss ? '#f0b84a' : '#d94d3f', '#240b08', isBoss ? 5.2 : 4.2);
    }
    stage.deploy.forEach((slot, idx) => {
      const filled = idx < selectedCount;
      drawMarker(
        slot.cell.x,
        slot.cell.y,
        filled ? '#5da8ff' : 'rgba(93,168,255,0.28)',
        '#eef7ff',
        5,
      );
    });
  }, [stage, selectedCount]);

  return (
    <div className="minimap-wrap">
      <canvas ref={canvasRef} className="stage-minimap-canvas" />
      <div className="minimap-legend">
        <span><i className="dot cao" /> 我军出阵</span>
        <span><i className="dot ally" /> 友军</span>
        <span><i className="dot enemy" /> 敌军</span>
        <span><i className="dot boss" /> 主将</span>
      </div>
    </div>
  );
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
  const [difficulty, setDifficulty] = useState<Difficulty>(() => campaign.difficulty);

  function chooseDifficulty(next: Difficulty): void {
    sfx.click();
    campaign.setDifficulty(next);
    setDifficulty(next);
  }

  const enemySummary = useMemo(() => {
    const counts = new Map<string, { unitId: string; name: string; count: number }>();
    for (const spawn of stage.enemies) {
      const name = UNITS_BY_ID[spawn.unitId]?.name ?? spawn.unitId;
      const prev = counts.get(name);
      if (prev) prev.count += 1;
      else counts.set(name, { unitId: spawn.unitId, name, count: 1 });
    }
    return [...counts.values()];
  }, [stage]);

  function toggle(defId: string): void {
    sfx.click();
    setSelected((previous) => {
      if (previous.includes(defId)) return previous.filter((id) => id !== defId);
      if (previous.length >= slots) return previous;
      return [...previous, defId];
    });
  }

  return (
    <div className="deploy-screen with-scene-bg">
      <img
        className="scene-bg-img"
        src={`${import.meta.env.BASE_URL}assets/war-tent-bg.jpg`}
        alt=""
        aria-hidden="true"
      />
      <div className="scene-bg-scrim" aria-hidden="true" />
      <header className="battle-topbar">
        <div className="topbar-title">
          三國志曹操傳
          <span className="topbar-stage">
            {stage.chapter} · {stage.name}
          </span>
        </div>
        <div className="topbar-stats">
          <span className="stat-pill">天气 · {WEATHER_LABEL[stage.weather ?? 'sunny']}</span>
          <span className="stat-pill">目标 · {victoryText(stage)}</span>
          <span className="stat-pill">军资 {campaign.state.gold}</span>
          <span className="stat-pill">野心 {campaign.state.ambition}</span>
        </div>
        <div className="topbar-actions">
          <button type="button" onClick={onArmory}>整备军备</button>
          <button type="button" onClick={onHelp}>说明</button>
          <button type="button" onClick={onTitle}>返回标题</button>
        </div>
      </header>

      <main className="deploy-layout">
        <section className="deploy-panel">
          <h2>出战准备</h2>
          <p className="muted">
            选择不超过 <strong>{slots}</strong> 名武将出战，按编号顺序进入战场阵位。
          </p>

          <StageMinimap stage={stage} selectedCount={selected.length} />

          <div className="deploy-slots">
            {Array.from({ length: slots }).map((_, index) => {
              const defId = selected[index];
              const name = defId ? (UNITS_BY_ID[defId]?.name ?? defId) : '空位';
              return (
                <div key={index} className={`deploy-slot ${defId ? 'filled' : ''}`}>
                  <span className="slot-index">{index + 1}</span>
                  {defId && (
                    <img
                      src={portraitUrlByDefId(defId, 'cao')}
                      alt={name}
                      className="slot-portrait"
                    />
                  )}
                  <span>{name}</span>
                </div>
              );
            })}
          </div>

          <div className="deploy-summary">
            <h3>敌军侦察</h3>
            <div className="enemy-tags">
              {enemySummary.map((entry) => (
                <span key={entry.name} className="enemy-tag">
                  <img
                    src={portraitUrlByDefId(entry.unitId, 'enemy')}
                    alt=""
                    className="enemy-tag-portrait"
                  />
                  {entry.name} ×{entry.count}
                </span>
              ))}
            </div>
            <h3>战场难度与挑战</h3>
            <div className="difficulty-pills" role="group" aria-label="选择难度">
              {(
                [
                  ['normal', '普通'],
                  ['hard', '困难 (敌Lv+1 · 金×1.25)'],
                  ['nightmare', '噩梦 (敌Lv+2 · 金×1.5)'],
                ] as Array<[Difficulty, string]>
              ).map(([key, label]) => (
                <button
                  type="button"
                  key={key}
                  className={`diff-pill ${difficulty === key ? 'active' : ''}`}
                  onClick={() => chooseDifficulty(key)}
                >
                  {label}
                </button>
              ))}
            </div>
            <h3>军令状</h3>
            <ul className="stage-facts">
              <li>胜利条件：{victoryText(stage)}</li>
              <li>失败条件：曹操撤退</li>
              <li>胜利赏金：{stage.rewardGold ?? 0} 金（另含战场宝物格探索奖励）</li>
              <li>三星挑战：通关胜利 · 10 回合内速胜 · 我军零撤退</li>
              {stage.branch && <li>本战后将根据剧情抉择影响进军路线。</li>}
            </ul>
          </div>

          <div className="deploy-actions">
            <button
              type="button"
              className="menu-button primary"
              disabled={selected.length === 0}
              onClick={() => {
                sfx.select();
                onStart(selected);
              }}
            >
              鸣鼓出战（{selected.length}/{slots}）
            </button>
            <button
              type="button"
              className="menu-button"
              onClick={() => {
                sfx.click();
                setSelected(campaign.defaultDeployment(stage));
              }}
            >
              自动编成
            </button>
          </div>
        </section>

        <section className="deploy-panel roster-panel">
          <h2>曹军武将名册</h2>
          <p className="muted">
            点击武将卡片加入或移出出战序列。当前麾下武将：{campaign.roster.length} 名。
          </p>
          <div className="roster-grid">
            {campaign.roster.map((unit) => {
              const order = selected.indexOf(unit.defId);
              const shown = UNITS_BY_ID[unit.defId]?.name ?? unit.name;
              const ab = abilities(unit);
              return (
                <button
                  type="button"
                  key={unit.defId}
                  className={`roster-card ${order >= 0 ? 'selected' : ''}`}
                  onClick={() => toggle(unit.defId)}
                  title={order >= 0 ? '点击移出出战名单' : '点击加入出战名单'}
                >
                  <img
                    src={unitPortraitUrl(unit)}
                    alt={shown}
                    className="roster-portrait"
                  />
                  <div className="roster-info">
                    <div className="roster-head">
                      <span className="roster-name">{shown}</span>
                      <span className="roster-class">{classOf(unit).name}</span>
                    </div>
                    <div className="roster-meta">
                      Lv {unit.level} · HP {unit.maxHp} · 移动 {moveRangeOf(unit)}
                    </div>
                    <div className="roster-meta">
                      攻 {ab.atk} · 精 {ab.mag} · 防 {ab.def}
                    </div>
                  </div>
                  {order >= 0 && <span className="roster-order">{order + 1}</span>}
                </button>
              );
            })}
          </div>
        </section>
      </main>
    </div>
  );
}
