import { useEffect, useMemo, useRef, useState } from 'react';
import { ITEMS_BY_ID, TACTICS_BY_ID } from '../data';
import type { Campaign } from '../core/campaign';
import type { CampaignResult } from '../core/campaign';
import { cellKey } from '../core/grid';
import { effectiveGrade } from '../core/formulas';
import { BattleRenderer, type ActionMode } from '../render/renderer';
import type { Battle } from '../core/battle';
import type {
  Cell,
  DialogueLine,
  StatusId,
  TacticDef,
  Unit,
} from '../core/types';
import {
  abilities,
  attackRangeOf,
  classOf,
  moveRangeOf,
  unitTactics,
} from '../core/unit';
import { DialogueBox } from './DialogueBox';

const AI_STEP_DELAY_MS = 680;

const WEATHER_LABEL: Record<string, string> = {
  sunny: '晴',
  cloudy: '阴',
  rain: '雨',
  snow: '雪',
};

const STATUS_LABEL: Record<StatusId, string> = {
  poison: '毒',
  confuse: '乱',
  paralyze: '痹',
  seal: '封',
};

const FACTION_LABEL: Record<string, string> = {
  cao: '曹军',
  enemy: '敌军',
  ally: '友军',
};

const STAT_ROWS: Array<{
  label: string;
  base: keyof Unit['stats'];
  grade: keyof ReturnType<typeof classOf>['grades'];
  ability: 'atk' | 'mag' | 'def' | 'spd' | 'mor';
}> = [
  { label: '武力', base: 'str', grade: 'atk', ability: 'atk' },
  { label: '智力', base: 'int', grade: 'mag', ability: 'mag' },
  { label: '统率', base: 'lead', grade: 'def', ability: 'def' },
  { label: '敏捷', base: 'agi', grade: 'spd', ability: 'spd' },
  { label: '运气', base: 'luck', grade: 'mor', ability: 'mor' },
];

interface BattleScreenProps {
  campaign: Campaign;
  deployIds?: string[];
  onVictory: (result: CampaignResult, battle: Battle) => void;
  onRetry: () => void;
  onTitle: () => void;
  onHelp: () => void;
}

export function BattleScreen({
  campaign,
  deployIds,
  onVictory,
  onRetry,
  onTitle,
  onHelp,
}: BattleScreenProps) {
  const [battle] = useState<Battle>(() => campaign.startBattle(deployIds));
  const battleRef = useRef(battle);
  battleRef.current = battle;
  const [, setVersion] = useState(0);
  const [selectedUid, setSelectedUid] = useState<string | undefined>();
  const [mode, setMode] = useState<ActionMode>('idle');
  const [pendingTacticId, setPendingTacticId] = useState<string | undefined>();
  const [hoverCell, setHoverCell] = useState<Cell | null>(null);
  const [message, setMessage] = useState('');
  const [showTactics, setShowTactics] = useState(false);
  const [showItems, setShowItems] = useState(false);
  const [aiPhaseLabel, setAiPhaseLabel] = useState<string | null>(null);
  const [moving, setMoving] = useState(false);
  const aiTimerRef = useRef<number | undefined>(undefined);
  const aiRunningRef = useRef(false);
  const moveTimerRef = useRef<number | undefined>(undefined);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const rendererRef = useRef<BattleRenderer | null>(null);
  const clickHandlerRef = useRef<(cell: Cell, button: number) => void>(() => {});
  const finishedRef = useRef(false);

  const bump = () => setVersion((version) => version + 1);

  const selected = selectedUid
    ? battle.units.find((unit) => unit.uid === selectedUid && unit.hp > 0)
    : undefined;

  const reachable = useMemo(() => {
    if (mode !== 'move' || !selected) return new Map();
    return battle.reachable(selected);
  }, [battle, mode, selected, battle.version]);

  const attackTargets = useMemo(() => {
    if (!selected || selected.faction !== 'cao' || selected.acted) return [];
    return battle.attackTargets(selected);
  }, [battle, selected, battle.version]);

  const pendingTactic: TacticDef | undefined = pendingTacticId
    ? TACTICS_BY_ID[pendingTacticId]
    : undefined;

  const tacticCells = useMemo(() => {
    if (mode !== 'tactic' || !selected || !pendingTactic) return [];
    return battle.tacticCells(selected, pendingTactic);
  }, [battle, mode, selected, pendingTactic, battle.version]);

  const dialogueLine: DialogueLine | undefined = battle.currentDialogueLine;
  const dialogueActive = !!dialogueLine;
  const victory = battle.phase === 'victory';
  const defeat = battle.phase === 'defeat';
  const showResult = (victory || defeat) && !dialogueActive && !!battle.outcome;

  // Dev-only handle used by the CDP smoke tests.
  useEffect(() => {
    if (!import.meta.env.DEV) return;
    const globalWindow = window as unknown as Record<string, unknown>;
    globalWindow.__battle = battle;
    globalWindow.__campaign = campaign;
    return () => {
      delete globalWindow.__battle;
      delete globalWindow.__campaign;
    };
  }, [battle, campaign]);

  useEffect(() => {
    return () => {
      if (aiTimerRef.current !== undefined) window.clearTimeout(aiTimerRef.current);
      if (moveTimerRef.current !== undefined) window.clearTimeout(moveTimerRef.current);
    };
  }, []);

  // Renderer lifecycle.
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const renderer = new BattleRenderer(canvas, battleRef.current);
    rendererRef.current = renderer;
    renderer.onCellClick = (cell, button) => clickHandlerRef.current(cell, button);
    renderer.onHover = (cell) => setHoverCell(cell);
    return () => {
      renderer.destroy();
      rendererRef.current = null;
    };
  }, []);

  const pathCells = useMemo(() => {
    if (mode !== 'move' || !hoverCell) return [];
    return reachable.get(cellKey(hoverCell))?.path ?? [];
  }, [mode, hoverCell, reachable]);

  // Push view state to the renderer after every render.
  useEffect(() => {
    rendererRef.current?.setView({
      selectedUid,
      mode,
      reachable: new Set(reachable.keys()),
      attackCells: new Set(
        (mode === 'attack' ? attackTargets : []).map((unit) => cellKey(unit.pos)),
      ),
      tacticCells: new Set(tacticCells.map((cell) => cellKey(cell))),
      pathCells,
      hoverCell: hoverCell ?? undefined,
    });
  });

  function waitForMoveAnimation(): void {
    if (moveTimerRef.current !== undefined) {
      window.clearTimeout(moveTimerRef.current);
    }
    const startedAt = performance.now();
    const check = () => {
      const elapsed = performance.now() - startedAt;
      const animating = rendererRef.current?.hasActiveMotions() ?? false;
      if ((animating || elapsed < 260) && elapsed < 1800) {
        moveTimerRef.current = window.setTimeout(check, 90);
        return;
      }
      moveTimerRef.current = undefined;
      setMoving(false);
      setMessage('');
      bump();
    };
    moveTimerRef.current = window.setTimeout(check, 90);
  }

  function selectUnit(unit: Unit): void {
    setSelectedUid(unit.uid);
    setShowTactics(false);
    setShowItems(false);
    setPendingTacticId(undefined);
    const canMove = battle.canActivate(unit) && !unit.moved;
    if (canMove) {
      setMode('move');
      setMessage('点击蓝色格子移动；或选择攻击 / 策略 / 待机');
    } else {
      setMode('idle');
      setMessage('');
    }
  }

  function cancel(): void {
    setMode('idle');
    setPendingTacticId(undefined);
    setMessage('');
  }

  function handleCellClick(cell: Cell, button: number): void {
    if (button === 2) {
      cancel();
      return;
    }
    if (dialogueActive) return;
    if (moving) return;
    if (battle.phase !== 'player') return;

    if (mode === 'move' && selected) {
      const isSelfTile = selected.pos.x === cell.x && selected.pos.y === cell.y;
      if (isSelfTile) {
        setMode('idle');
        setMessage('');
        return;
      }
      if (battle.moveUnit(selected, cell)) {
        setMode('idle');
        setMessage('移动中…');
        setMoving(true);
        bump();
        waitForMoveAnimation();
        return;
      }
      const clicked = battle.unitAt(cell);
      if (clicked) {
        selectUnit(clicked);
      }
      return;
    }

    if (mode === 'attack' && selected) {
      const target = battle.unitAt(cell);
      if (target && battle.attackTargets(selected).some((entry) => entry.uid === target.uid)) {
        battle.attack(selected, target);
        setMode('idle');
        setMessage('');
        bump();
      } else {
        setMode('idle');
      }
      return;
    }

    if (mode === 'tactic' && selected && pendingTactic) {
      if (tacticCells.some((entry) => entry.x === cell.x && entry.y === cell.y)) {
        battle.castTactic(selected, pendingTactic.id, cell);
        bump();
      }
      cancel();
      return;
    }

    const clicked = battle.unitAt(cell);
    if (clicked) {
      selectUnit(clicked);
    } else {
      setSelectedUid(undefined);
      cancel();
    }
  }
  clickHandlerRef.current = handleCellClick;

  function handleDialogueAdvance(choiceIndex?: number): void {
    const line = battle.currentDialogueLine;
    if (line?.choice && choiceIndex !== undefined) {
      const option = line.choice.options[choiceIndex];
      if (option?.ambition) campaign.applyAmbition(option.ambition);
      if (option?.flag) campaign.state.flags.push(option.flag);
    }
    battle.advanceDialogue(choiceIndex);
    if (battle.dialogueIndex >= battle.pendingDialogue.length) {
      battle.clearDialogue();
    }
    bump();
    // Resume the stepped AI phase once mid-battle dialogue is closed.
    if (
      aiRunningRef.current &&
      !battle.currentDialogueLine &&
      (battle.phase === 'ally' || battle.phase === 'enemy')
    ) {
      scheduleAiStep();
    }
  }

  function startTactic(tactic: TacticDef): void {
    if (!selected) return;
    if (selected.mp < tactic.mp) {
      setMessage('MP 不足。');
      return;
    }
    if (tactic.target === 'self' || tactic.target === 'allEnemies') {
      const ok = battle.castTactic(selected, tactic.id, selected.pos);
      if (!ok) setMessage('条件不足，无法施放。');
      else setMessage('');
      bump();
      return;
    }
    const cells = battle.tacticCells(selected, tactic);
    if (!cells.length) {
      setMessage('没有可施放的目标。');
      return;
    }
    setPendingTacticId(tactic.id);
    setMode('tactic');
    setMessage(`选择「${tactic.name}」的目标（紫色范围）`);
  }

  function useItem(itemId: string): void {
    if (!selected) return;
    if (!battle.useConsumable(selected, itemId)) {
      setMessage('无法使用该道具。');
      return;
    }
    const count = campaign.state.inventory[itemId] ?? 0;
    campaign.state.inventory[itemId] = Math.max(0, count - 1);
    bump();
  }

  function stopAiLoop(): void {
    aiRunningRef.current = false;
    setAiPhaseLabel(null);
    if (aiTimerRef.current !== undefined) {
      window.clearTimeout(aiTimerRef.current);
      aiTimerRef.current = undefined;
    }
  }

  function scheduleAiStep(delay = AI_STEP_DELAY_MS): void {
    if (aiTimerRef.current !== undefined) {
      window.clearTimeout(aiTimerRef.current);
    }
    aiTimerRef.current = window.setTimeout(() => {
      aiTimerRef.current = undefined;
      if (!aiRunningRef.current) return;
      const current = battleRef.current;
      // Pause while a dialogue window is open; resume after it closes.
      if (current.currentDialogueLine) return;
      // Never apply the next action while a unit is still walking.
      if (rendererRef.current?.hasActiveMotions()) {
        scheduleAiStep(90);
        return;
      }
      const more = current.stepAi();
      bump();
      if (
        current.outcome ||
        current.phase === 'player' ||
        current.phase === 'victory' ||
        current.phase === 'defeat'
      ) {
        stopAiLoop();
        return;
      }
      setAiPhaseLabel(current.phase === 'ally' ? '友军行动中…' : '敌军行动中…');
      if (more) scheduleAiStep();
      else stopAiLoop();
    }, AI_STEP_DELAY_MS);
  }

  function endTurn(): void {
    if (battle.phase !== 'player') return;
    cancel();
    setSelectedUid(undefined);
    battle.endPlayerTurn();
    bump();
    const nextPhase: string = battle.phase;
    if (nextPhase === 'ally' || nextPhase === 'enemy') {
      aiRunningRef.current = true;
      setAiPhaseLabel(nextPhase === 'ally' ? '友军行动中…' : '敌军行动中…');
      scheduleAiStep();
    }
  }

  function saveGame(): void {
    campaign.save();
    setMessage('进度已保存（localStorage）。');
  }

  function continueAfterVictory(): void {
    if (finishedRef.current) return;
    finishedRef.current = true;
    const result = campaign.finishBattle(battle);
    onVictory(result, battle);
  }

  const cls = selected ? classOf(selected) : undefined;
  const ab = selected ? abilities(selected) : undefined;

  return (
    <div className="battle-screen">
      <header className="battle-topbar">
        <div className="topbar-title">
          三國志曹操傳 <span className="topbar-stage">{battle.stage.chapter} · {battle.stage.name}</span>
          <span className="demo-tag">DEMO</span>
        </div>
        <div className="topbar-stats">
          <span>第 {battle.turn} 回合</span>
          <span>天气 {WEATHER_LABEL[battle.weather]}</span>
          {aiPhaseLabel && <span className="ai-phase">{aiPhaseLabel}</span>}
          <span>金 {campaign.state.gold}</span>
          <span>野心 {campaign.state.ambition}</span>
          <div className="ambition-bar" title="野心值：≤15 蓝线 / 16-84 金线 / ≥85 红线">
            <div
              className={`ambition-fill ${campaign.ambitionBand}`}
              style={{ width: `${campaign.state.ambition}%` }}
            />
          </div>
        </div>
        <div className="topbar-actions">
          <button onClick={endTurn} disabled={battle.phase !== 'player'}>
            结束回合
          </button>
          <button onClick={saveGame}>存档</button>
          <button onClick={onHelp}>说明</button>
        </div>
      </header>

      <div className="battle-layout">
        <div className="canvas-shell">
          <canvas ref={canvasRef} className="pixel-canvas battle-canvas" />
          {message && <div className="battle-toast">{message}</div>}
        </div>

        <aside className="sidebar">
          <section className="sidebar-panel unit-section">
            {selected && cls && ab ? (
              <>
                <div className="unit-head">
                  <span className={`unit-faction faction-${selected.faction}`}>
                    {FACTION_LABEL[selected.faction]}
                  </span>
                  <span className="unit-name">{selected.name}</span>
                  <span className="unit-class">{cls.name}</span>
                </div>
                <div className="unit-sub">
                  Lv {selected.level} · 经验 {selected.exp}/100 · 移动 {moveRangeOf(selected)} ·
                  射程 {attackRangeOf(selected).min}-{attackRangeOf(selected).max}
                  {selected.acted && <span className="acted-tag">已行动</span>}
                </div>

                <div className="vital-row">
                  <span>HP</span>
                  <div className="vital-bar">
                    <div
                      className="vital-fill hp"
                      style={{ width: `${(selected.hp / selected.maxHp) * 100}%` }}
                    />
                  </div>
                  <span className="vital-number">
                    {selected.hp}/{selected.maxHp}
                  </span>
                </div>
                <div className="vital-row">
                  <span>MP</span>
                  <div className="vital-bar">
                    <div
                      className="vital-fill mp"
                      style={{ width: `${selected.maxMp ? (selected.mp / selected.maxMp) * 100 : 0}%` }}
                    />
                  </div>
                  <span className="vital-number">
                    {selected.mp}/{selected.maxMp}
                  </span>
                </div>

                <table className="stat-table">
                  <thead>
                    <tr>
                      <th>能力</th>
                      <th>数值</th>
                      <th>成长</th>
                      <th>面板</th>
                    </tr>
                  </thead>
                  <tbody>
                    {STAT_ROWS.map((row) => {
                      const baseValue = selected.stats[row.base];
                      const grade = effectiveGrade(cls.grades[row.grade], baseValue);
                      return (
                        <tr key={row.label}>
                          <td>{row.label}</td>
                          <td>{baseValue}</td>
                          <td className={`grade grade-${grade}`}>{grade}</td>
                          <td>{ab[row.ability]}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>

                <div className="equip-line">
                  装备：
                  {(['weapon', 'armor', 'accessory'] as const).map((slot) => {
                    const equip = selected.equip[slot];
                    const item = equip ? ITEMS_BY_ID[equip.itemId] : undefined;
                    return (
                      <span key={slot} className="equip-item">
                        {item ? `${item.name} Lv${equip!.level}` : '—'}
                      </span>
                    );
                  })}
                </div>

                {selected.statuses.length > 0 && (
                  <div className="status-line">
                    状态：
                    {selected.statuses.map((status) => (
                      <span key={status} className={`status-tag status-${status}`}>
                        {STATUS_LABEL[status]}
                      </span>
                    ))}
                  </div>
                )}

                {selected.faction === 'cao' &&
                  battle.phase === 'player' &&
                  !selected.acted &&
                  !moving && (
                  <div className="action-menu">
                    <button
                      disabled={selected.moved}
                      onClick={() => {
                        setMode('move');
                        setMessage('点击蓝色格子移动；右键取消');
                      }}
                    >
                      移动
                    </button>
                    <button
                      disabled={attackTargets.length === 0}
                      onClick={() => {
                        setMode('attack');
                        setMessage('点击红色范围内的敌人');
                      }}
                    >
                      攻击{attackTargets.length ? `（${attackTargets.length}）` : ''}
                    </button>
                    <button
                      onClick={() => {
                        setShowTactics((value) => !value);
                        setShowItems(false);
                      }}
                    >
                      策略
                    </button>
                    <button
                      onClick={() => {
                        setShowItems((value) => !value);
                        setShowTactics(false);
                      }}
                    >
                      道具
                    </button>
                    <button
                      onClick={() => {
                        battle.wait(selected);
                        cancel();
                        bump();
                      }}
                    >
                      待机
                    </button>
                    {mode !== 'idle' && <button onClick={cancel}>取消</button>}
                  </div>
                )}

                {showTactics && (
                  <div className="submenu">
                    <div className="submenu-title">策略</div>
                    {unitTactics(selected).length === 0 && (
                      <p className="muted">尚未习得策略。</p>
                    )}
                    {unitTactics(selected).map((tactic) => (
                      <button
                        key={tactic.id}
                        className="submenu-item"
                        disabled={!selected || selected.mp < tactic.mp}
                        onClick={() => startTactic(tactic)}
                      >
                        <span>{tactic.name}</span>
                        <span className="muted">
                          MP {tactic.mp} · 射程 {tactic.range}
                        </span>
                      </button>
                    ))}
                  </div>
                )}

                {showItems && (
                  <div className="submenu">
                    <div className="submenu-title">道具</div>
                    {Object.entries(campaign.state.inventory)
                      .filter(([id, count]) => count > 0 && ITEMS_BY_ID[id]?.consume)
                      .map(([id, count]) => (
                        <button
                          key={id}
                          className="submenu-item"
                          onClick={() => useItem(id)}
                        >
                          <span>{ITEMS_BY_ID[id]?.name ?? id}</span>
                          <span className="muted">×{count}</span>
                        </button>
                      ))}
                    {Object.entries(campaign.state.inventory).filter(
                      ([id, count]) => count > 0 && ITEMS_BY_ID[id]?.consume,
                    ).length === 0 && <p className="muted">没有可用道具。</p>}
                  </div>
                )}
              </>
            ) : (
              <div className="unit-empty">
                <h2>战场情报</h2>
                <p>点击战场上的武将查看详细数据。</p>
                <p className="muted">
                  我方回合中，可依次操作每名未行动武将：移动、攻击、策略、道具或待机。
                </p>
              </div>
            )}
          </section>

          <section className="sidebar-panel log-section">
            <h3>战况</h3>
            <ul>
              {battle.log.slice(-8).reverse().map((line, index) => (
                <li key={`${battle.log.length}-${index}`}>{line}</li>
              ))}
            </ul>
          </section>
        </aside>
      </div>

      {dialogueActive && dialogueLine && (
        <DialogueBox line={dialogueLine} onAdvance={handleDialogueAdvance} />
      )}

      {showResult && (
        <div className="modal-backdrop">
          <div className="result-card">
            <h2>{victory ? '战斗胜利' : '战斗失败'}</h2>
            {victory ? (
              <>
                <p>{battle.stage.name} · 敌军已被击破。</p>
                <p className="muted">
                  战利品：
                  {battle.outcome?.loot.length
                    ? battle.outcome.loot.map((id) => ITEMS_BY_ID[id]?.name ?? id).join('、')
                    : '无'}
                </p>
                <div className="result-actions">
                  <button className="menu-button primary" onClick={continueAfterVictory}>
                    继续
                  </button>
                </div>
              </>
            ) : (
              <>
                <p>曹操撤退，战斗失败。</p>
                <div className="result-actions">
                  <button className="menu-button primary" onClick={onRetry}>
                    重新挑战
                  </button>
                  <button className="menu-button" onClick={onTitle}>
                    返回标题
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
