import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ITEMS_BY_ID, TACTICS_BY_ID } from '../data';
import type { Campaign, CampaignResult } from '../core/campaign';
import { cellKey } from '../core/grid';
import { counterMultiplier, effectiveGrade } from '../core/formulas';
import { terrainMods } from '../core/terrain';
import { BattleRenderer, type ActionMode, type Facing } from '../render/renderer';
import { sfx } from '../render/audio';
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
  familyOf,
  moveRangeOf,
  unitTactics,
} from '../core/unit';
import { DialogueBox } from './DialogueBox';
import { DuelOverlay } from './DuelOverlay';
import { ItemKindIcon, TacticIcon, VolumeIcon } from './Icons';
import { unitPortraitUrl } from './portraits';

const SPEED_OPTIONS = [
  { label: '1×', delayMs: 560, animMul: 1 },
  { label: '2×', delayMs: 260, animMul: 2 },
  { label: '快进', delayMs: 110, animMul: 3.2 },
] as const;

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
  skipDialogue?: boolean;
  onVictory: (result: CampaignResult, battle: Battle) => void;
  onRetry: () => void;
  onTitle: () => void;
  onHelp: () => void;
}

export function BattleScreen({
  campaign,
  deployIds,
  skipDialogue = false,
  onVictory,
  onRetry,
  onTitle,
  onHelp,
}: BattleScreenProps) {
  const [battle] = useState<Battle>(() =>
    campaign.startBattle(deployIds, undefined, { skipDialogue }),
  );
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
  const [showThreat, setShowThreat] = useState(false);
  const [showGrid, setShowGrid] = useState(true);
  const [speedIdx, setSpeedIdx] = useState(0);
  const [muted, setMuted] = useState(() => sfx.isMuted);
  const [bgmOn, setBgmOn] = useState(() => sfx.isBgmPlaying);
  const [moveOrigin, setMoveOrigin] = useState<{ uid: string; cell: Cell; facing?: Facing } | null>(null);

  const speedCfg = SPEED_OPTIONS[speedIdx];
  const speedRef = useRef(speedCfg);
  speedRef.current = speedCfg;

  const aiTimerRef = useRef<number | undefined>(undefined);
  const aiRunningRef = useRef(false);
  const moveTimerRef = useRef<number | undefined>(undefined);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const rendererRef = useRef<BattleRenderer | null>(null);
  const clickHandlerRef = useRef<(cell: Cell, button: number) => void>(() => {});
  const finishedRef = useRef(false);

  const bump = useCallback(() => setVersion((version) => version + 1), []);

  const selected = selectedUid
    ? battle.units.find((unit) => unit.uid === selectedUid && unit.hp > 0)
    : undefined;

  const unactedWei = useMemo(
    () => battle.unitsOf('cao').filter((unit) => battle.canActivate(unit)),
    [battle, battle.version],
  );

  const totalWei = useMemo(
    () => battle.unitsOf('cao').length,
    [battle, battle.version],
  );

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

  const tacticFootprint = useMemo(() => {
    if (mode !== 'tactic' || !selected || !pendingTactic || !hoverCell) return [];
    const valid = tacticCells.some((c) => c.x === hoverCell.x && c.y === hoverCell.y);
    if (!valid) return [];
    return battle.tacticFootprint(selected, pendingTactic, hoverCell);
  }, [battle, mode, selected, pendingTactic, hoverCell, tacticCells]);

  const threatCells = useMemo(() => {
    if (!showThreat) return new Set<string>();
    return battle.enemyThreatCells();
  }, [battle, showThreat, battle.version]);

  const dialogueLine: DialogueLine | undefined = battle.currentDialogueLine;
  const dialogueActive = !!dialogueLine;
  const activeDuel = battle.pendingDuel;
  const victory = battle.phase === 'victory';
  const defeat = battle.phase === 'defeat';
  const showResult = (victory || defeat) && !dialogueActive && !activeDuel && !!battle.outcome;

  const canUndoMove =
    !!selected &&
    !!moveOrigin &&
    moveOrigin.uid === selected.uid &&
    selected.moved &&
    !selected.acted &&
    !moving &&
    battle.phase === 'player';

  // Combat forecast when hovering any attackable enemy
  const hoveredUnit = hoverCell ? battle.unitAt(hoverCell) : undefined;
  const hoveredTerrain = hoverCell ? battle.terrainAt(hoverCell) : undefined;

  const combatForecast = useMemo(() => {
    if (!selected || !hoveredUnit || selected.faction !== 'cao' || selected.acted || moving) {
      return null;
    }
    if (hoveredUnit.faction !== 'enemy') return null;
    if (!attackTargets.some((t) => t.uid === hoveredUnit.uid)) return null;
    const preview = battle.preview(selected, hoveredUnit);
    const advantage = counterMultiplier(familyOf(selected), familyOf(hoveredUnit));
    const atkTerrain = battle.terrainAt(selected.pos);
    const defTerrain = battle.terrainAt(hoveredUnit.pos);
    return {
      attacker: selected,
      defender: hoveredUnit,
      preview,
      advantage,
      atkTerrain,
      defTerrain,
      atkTerrainBonus: Math.round((terrainMods(atkTerrain, familyOf(selected)).atkMul - 1) * 100),
      defTerrainBonus: Math.round((terrainMods(defTerrain, familyOf(hoveredUnit)).defMul - 1) * 100),
    };
  }, [battle, selected, hoveredUnit, attackTargets, moving, battle.version]);

  // Dev-only handle used by smoke tests.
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
    const path = reachable.get(cellKey(hoverCell))?.path ?? [];
    if (!path.length || !selected) return [];
    return [selected.pos, ...path];
  }, [mode, hoverCell, reachable, selected, battle.version]);

  // Highlight enemies in attack range both in explicit attack mode AND after moving (1-click attack!)
  const highlightedAttackTargets = useMemo(() => {
    if (!selected || selected.faction !== 'cao' || selected.acted || moving) return [];
    if (mode === 'attack') return attackTargets;
    if (mode === 'idle' && selected.moved) return attackTargets;
    return [];
  }, [selected, mode, attackTargets, moving, battle.version]);

  const reachableSet = useMemo(() => new Set<string>(reachable.keys()), [reachable]);
  const attackCellSet = useMemo(
    () => new Set(highlightedAttackTargets.map((unit) => cellKey(unit.pos))),
    [highlightedAttackTargets],
  );
  const tacticCellSet = useMemo(
    () => new Set(tacticCells.map((cell) => cellKey(cell))),
    [tacticCells],
  );
  const tacticFootprintSet = useMemo(
    () => new Set(tacticFootprint.map((cell) => cellKey(cell))),
    [tacticFootprint],
  );
  const treasureCells = useMemo(
    () => battle.unclaimedTreasureCells(),
    [battle, battle.version],
  );

  // Push view state to renderer only when view inputs actually change.
  useEffect(() => {
    rendererRef.current?.setView({
      selectedUid,
      mode,
      reachable: reachableSet,
      attackCells: attackCellSet,
      tacticCells: tacticCellSet,
      tacticFootprintCells: tacticFootprintSet,
      threatCells,
      treasureCells,
      showThreat,
      showGrid,
      pathCells,
      hoverCell: hoverCell ?? undefined,
      speedMultiplier: speedCfg.animMul,
    });
  }, [
    selectedUid,
    mode,
    reachableSet,
    attackCellSet,
    tacticCellSet,
    tacticFootprintSet,
    threatCells,
    treasureCells,
    showThreat,
    showGrid,
    pathCells,
    hoverCell,
    speedCfg.animMul,
    battle.version,
  ]);

  function waitForMoveAnimation(): void {
    if (moveTimerRef.current !== undefined) {
      window.clearTimeout(moveTimerRef.current);
    }
    const startedAt = performance.now();
    const minWait = Math.round(220 / speedRef.current.animMul);
    const check = () => {
      const elapsed = performance.now() - startedAt;
      const animating = rendererRef.current?.hasActiveMotions() ?? false;
      if ((animating || elapsed < minWait) && elapsed < 1600) {
        moveTimerRef.current = window.setTimeout(check, 60);
        return;
      }
      moveTimerRef.current = undefined;
      setMoving(false);
      setMessage('');
      bump();
    };
    moveTimerRef.current = window.setTimeout(check, 60);
  }

  const selectUnit = useCallback(
    (unit: Unit): void => {
      sfx.select();
      setSelectedUid(unit.uid);
      setShowTactics(false);
      setShowItems(false);
      setPendingTacticId(undefined);
      setMoveOrigin((prev) => (prev && prev.uid === unit.uid ? prev : null));
      const canMove = battle.canActivate(unit) && !unit.moved;
      if (canMove) {
        setMode('move');
        setMessage('点击蓝色格子移动；或直接点击红框敌人攻击');
      } else {
        setMode('idle');
        setMessage('');
      }
    },
    [battle],
  );

  const cycleNextUnit = useCallback((): void => {
    if (battle.phase !== 'player' || moving || dialogueActive) return;
    if (!unactedWei.length) return;
    const idx = unactedWei.findIndex((u) => u.uid === selectedUid);
    const next = unactedWei[(idx + 1) % unactedWei.length];
    if (next) selectUnit(next);
  }, [battle.phase, moving, dialogueActive, unactedWei, selectedUid, selectUnit]);

  const handleUndoMove = useCallback((): void => {
    if (!selected || !moveOrigin || moveOrigin.uid !== selected.uid) return;
    if (battle.undoMove(selected, moveOrigin.cell)) {
      sfx.cancel();
      rendererRef.current?.snapUnitPosition(selected, moveOrigin.facing);
      setMoveOrigin(null);
      setShowTactics(false);
      setShowItems(false);
      setPendingTacticId(undefined);
      setMode('move');
      setMessage('已撤回移动，请重新选择落点');
      bump();
    }
  }, [battle, selected, moveOrigin, bump]);

  const handleStandby = useCallback((): void => {
    if (
      !selected ||
      selected.faction !== 'cao' ||
      selected.acted ||
      moving ||
      battle.phase !== 'player'
    ) {
      return;
    }
    sfx.click();
    battle.wait(selected);
    commitActionCleanup();
    setSelectedUid(undefined);
    bump();
  }, [battle, selected, moving, bump]);

  const cancel = useCallback((): void => {
    if (mode !== 'idle' || showTactics || showItems) {
      sfx.cancel();
      setMode('idle');
      setPendingTacticId(undefined);
      setShowTactics(false);
      setShowItems(false);
      setMessage('');
      return;
    }
    if (canUndoMove) {
      handleUndoMove();
      return;
    }
    setSelectedUid(undefined);
    setMessage('');
  }, [mode, showTactics, showItems, canUndoMove, handleUndoMove]);

  function commitActionCleanup(): void {
    setMoveOrigin(null);
    setMode('idle');
    setPendingTacticId(undefined);
    setShowTactics(false);
    setShowItems(false);
    setMessage('');
  }

  function handleCellClick(cell: Cell, button: number): void {
    if (button === 2) {
      cancel();
      return;
    }
    if (dialogueActive || activeDuel || moving || battle.phase !== 'player') return;

    // 1. Move mode (also supports direct 1-click attack on adjacent/in-range enemy!)
    if (mode === 'move' && selected) {
      const isSelfTile = selected.pos.x === cell.x && selected.pos.y === cell.y;
      if (isSelfTile) {
        setMode('idle');
        setMessage('');
        return;
      }
      const clickedEnemy = battle.unitAt(cell);
      if (
        clickedEnemy &&
        clickedEnemy.faction === 'enemy' &&
        attackTargets.some((t) => t.uid === clickedEnemy.uid)
      ) {
        battle.attack(selected, clickedEnemy);
        commitActionCleanup();
        bump();
        return;
      }
      const prevPos = { ...selected.pos };
      const prevFacing = rendererRef.current?.getUnitFacing(selected.uid);
      if (battle.moveUnit(selected, cell)) {
        setMoveOrigin({ uid: selected.uid, cell: prevPos, facing: prevFacing });
        setMode('idle');
        setMessage('移动中…');
        setMoving(true);
        bump();
        waitForMoveAnimation();
        return;
      }
      if (clickedEnemy) {
        selectUnit(clickedEnemy);
      }
      return;
    }

    // 2. Attack mode (or direct post-move click on an enemy in range!)
    if ((mode === 'attack' || (mode === 'idle' && selected?.moved)) && selected && !selected.acted) {
      const target = battle.unitAt(cell);
      if (target && target.faction === 'enemy' && attackTargets.some((entry) => entry.uid === target.uid)) {
        battle.attack(selected, target);
        commitActionCleanup();
        bump();
        return;
      }
      if (mode === 'attack') {
        setMode('idle');
        setMessage('');
        return;
      }
    }

    // 3. Tactic mode
    if (mode === 'tactic' && selected && pendingTactic) {
      if (tacticCells.some((entry) => entry.x === cell.x && entry.y === cell.y)) {
        battle.castTactic(selected, pendingTactic.id, cell);
        commitActionCleanup();
        bump();
      } else {
        cancel();
      }
      return;
    }

    const clicked = battle.unitAt(cell);
    if (clicked) {
      selectUnit(clicked);
    } else {
      setSelectedUid(undefined);
      setMoveOrigin(null);
      setMode('idle');
      setShowTactics(false);
      setShowItems(false);
      setMessage('');
    }
  }
  clickHandlerRef.current = handleCellClick;

  // Keyboard shortcuts
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (dialogueActive || activeDuel || showResult) return;
      if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) {
        return;
      }
      if (event.key === 'Tab') {
        event.preventDefault();
        cycleNextUnit();
      } else if (event.key === 'Escape') {
        event.preventDefault();
        cancel();
      } else if (event.key === 'e' || event.key === 'E') {
        setShowThreat((v) => !v);
        sfx.click();
      } else if (event.key === 'g' || event.key === 'G') {
        setShowGrid((v) => !v);
        sfx.click();
      } else if (event.key === 'm' || event.key === 'M') {
        setMuted(sfx.toggleMute());
      } else if (
        selected &&
        selected.faction === 'cao' &&
        !selected.acted &&
        !moving &&
        battle.phase === 'player'
      ) {
        if (event.key === '1' && attackTargets.length > 0) {
          sfx.click();
          setMode('attack');
          setShowTactics(false);
          setShowItems(false);
          setMessage('点击红框敌人发动攻击');
        } else if (event.key === '2') {
          sfx.click();
          setShowTactics((v) => !v);
          setShowItems(false);
        } else if (event.key === '3') {
          sfx.click();
          setShowItems((v) => !v);
          setShowTactics(false);
        } else if (event.key === '4') {
          handleStandby();
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    dialogueActive,
    activeDuel,
    showResult,
    cycleNextUnit,
    cancel,
    handleStandby,
    selected,
    attackTargets,
    moving,
    battle,
  ]);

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
      else commitActionCleanup();
      bump();
      return;
    }
    const cells = battle.tacticCells(selected, tactic);
    if (!cells.length) {
      setMessage('射程或地形条件不满足，没有可施放的目标。');
      return;
    }
    sfx.click();
    setPendingTacticId(tactic.id);
    setShowTactics(false);
    setMode('tactic');
    setMessage(`选择「${tactic.name}」施放目标（悬停预览效果范围）`);
  }

  function useItem(itemId: string): void {
    if (!selected) return;
    if (!battle.useConsumable(selected, itemId)) {
      setMessage('无法使用该道具。');
      return;
    }
    sfx.tactic('heal');
    const count = campaign.state.inventory[itemId] ?? 0;
    campaign.state.inventory[itemId] = Math.max(0, count - 1);
    commitActionCleanup();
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

  function scheduleAiStep(customDelay?: number): void {
    if (aiTimerRef.current !== undefined) {
      window.clearTimeout(aiTimerRef.current);
    }
    const delay = customDelay ?? speedRef.current.delayMs;
    aiTimerRef.current = window.setTimeout(() => {
      aiTimerRef.current = undefined;
      if (!aiRunningRef.current) return;
      const current = battleRef.current;
      if (current.currentDialogueLine || current.pendingDuel) return;
      if (rendererRef.current?.hasActiveMotions()) {
        scheduleAiStep(70);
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
    }, delay);
  }

  function endTurn(): void {
    if (battle.phase !== 'player' || moving) return;
    sfx.click();
    commitActionCleanup();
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
    sfx.click();
    campaign.save();
    setMessage('进度已保存至本地存档。');
  }

  function continueAfterVictory(): void {
    if (finishedRef.current) return;
    finishedRef.current = true;
    sfx.click();
    const result = campaign.finishBattle(battle);
    onVictory(result, battle);
  }

  // Anchor floating action menu near selected active Wei unit when standing ready.
  // Computed directly (no stale useMemo over mutable Unit fields like selected.acted / selected.pos).
  const floatingMenuPos =
    !selected ||
    selected.faction !== 'cao' ||
    selected.acted ||
    moving ||
    dialogueActive ||
    activeDuel ||
    battle.phase !== 'player' ||
    mode === 'attack' ||
    mode === 'tactic'
      ? null
      : {
          leftPct: ((selected.pos.x + 0.5) * 100) / battle.grid.cols,
          topPct: ((selected.pos.y + 0.5) * 100) / battle.grid.rows,
          placeLeft: selected.pos.x > battle.grid.cols * 0.65,
          placeUp: selected.pos.y > battle.grid.rows * 0.62,
        };

  const cls = selected ? classOf(selected) : undefined;
  const ab = selected ? abilities(selected) : undefined;
  const allActed = battle.phase === 'player' && unactedWei.length === 0 && !moving;

  return (
    <div className="battle-screen">
      <header className="battle-topbar">
        <div className="topbar-title">
          三國志曹操傳
          <span className="topbar-stage">
            {battle.stage.chapter} · {battle.stage.name}
          </span>
        </div>

        <div className="topbar-stats">
          <span className="stat-pill">第 {battle.turn} 回合</span>
          <span className="stat-pill">天气 · {WEATHER_LABEL[battle.weather]}</span>
          {aiPhaseLabel ? (
            <span className="ai-phase">{aiPhaseLabel}</span>
          ) : (
            <button
              type="button"
              className={`topbar-chip ${unactedWei.length > 0 ? 'highlight' : ''}`}
              onClick={cycleNextUnit}
              disabled={unactedWei.length === 0 || battle.phase !== 'player'}
              title="切换至下一名待行动武将（快捷键 Tab）"
            >
              待行动 {unactedWei.length}/{totalWei}
            </button>
          )}
          <span className="stat-pill">军资 {campaign.state.gold}</span>
          <div className="ambition-wrap" title="野心值：≤15 蓝线 / 16-84 金线 / ≥85 红线">
            <span>野心 {campaign.state.ambition}</span>
            <div className="ambition-bar">
              <div
                className={`ambition-fill ${campaign.ambitionBand}`}
                style={{ width: `${campaign.state.ambition}%` }}
              />
            </div>
          </div>
        </div>

        <div className="topbar-actions">
          <button
            type="button"
            className={`topbar-chip ${showThreat ? 'active-danger' : ''}`}
            onClick={() => {
              sfx.click();
              setShowThreat((v) => !v);
            }}
            title="显示敌军下回合威胁范围（快捷键 E）"
          >
            威胁
          </button>
          <button
            type="button"
            className={`topbar-chip ${showGrid ? 'active' : ''}`}
            onClick={() => {
              sfx.click();
              setShowGrid((v) => !v);
            }}
            title="显示/隐藏战术网格（快捷键 G）"
          >
            网格
          </button>
          <button
            type="button"
            className="topbar-chip"
            onClick={() => {
              sfx.click();
              setSpeedIdx((i) => (i + 1) % SPEED_OPTIONS.length);
            }}
            title="切换战斗演武速度"
          >
            速度 {speedCfg.label}
          </button>
          <button
            type="button"
            className={`topbar-chip ${bgmOn ? 'active' : ''}`}
            onClick={() => setBgmOn(sfx.toggleBgm())}
            title="开关古风五声背景音乐"
          >
            乐
          </button>
          <button
            type="button"
            className="topbar-chip icon-chip"
            onClick={() => {
              const m = sfx.toggleMute();
              setMuted(m);
              setBgmOn(sfx.isBgmPlaying);
            }}
            title="开关音效（快捷键 M）"
            aria-label={muted ? '开启音效' : '静音'}
          >
            <VolumeIcon muted={muted} />
          </button>
          <button
            type="button"
            className={allActed ? 'btn-end-turn-ready' : ''}
            onClick={endTurn}
            disabled={battle.phase !== 'player' || moving}
          >
            结束回合
          </button>
          <button type="button" onClick={saveGame}>
            存档
          </button>
          <button type="button" onClick={onHelp}>
            说明
          </button>
        </div>
      </header>

      <div className="battle-layout">
        <div className="canvas-shell">
          <canvas ref={canvasRef} className="battle-canvas" />

          {/* Floating Contextual Tactical Command Menu next to active unit */}
          {floatingMenuPos && selected && (
            <div
              className={`floating-cmd-menu ${floatingMenuPos.placeLeft ? 'flip-left' : ''} ${
                floatingMenuPos.placeUp ? 'flip-up' : ''
              }`}
              style={{
                left: `${floatingMenuPos.leftPct}%`,
                top: `${floatingMenuPos.topPct}%`,
              }}
              onClick={(e) => e.stopPropagation()}
            >
              <div className="floating-cmd-title">{selected.name}</div>
              <button
                type="button"
                disabled={attackTargets.length === 0}
                onClick={() => {
                  sfx.click();
                  setMode('attack');
                  setShowTactics(false);
                  setShowItems(false);
                  setMessage('点击红框敌人发动攻击');
                }}
              >
                <span>攻击{attackTargets.length ? ` (${attackTargets.length})` : ''}</span>
                <kbd>1</kbd>
              </button>
              <button
                type="button"
                onClick={() => {
                  sfx.click();
                  setShowTactics((v) => !v);
                  setShowItems(false);
                }}
              >
                <span>策略</span>
                <kbd>2</kbd>
              </button>
              <button
                type="button"
                onClick={() => {
                  sfx.click();
                  setShowItems((v) => !v);
                  setShowTactics(false);
                }}
              >
                <span>道具</span>
                <kbd>3</kbd>
              </button>
              <button type="button" onClick={handleStandby}>
                <span>待机</span>
                <kbd>4</kbd>
              </button>
              {canUndoMove && (
                <button type="button" className="cmd-undo" onClick={handleUndoMove}>
                  <span>撤回移动</span>
                  <kbd>Esc</kbd>
                </button>
              )}
            </div>
          )}

          {/* Side-by-side Classical Combat Forecast Card */}
          {combatForecast && (
            <div className="combat-forecast" aria-live="polite">
              <div className="forecast-side left">
                <img
                  className="forecast-portrait"
                  src={unitPortraitUrl(combatForecast.attacker)}
                  alt={combatForecast.attacker.name}
                />
                <div className="forecast-info">
                  <div className="forecast-name">
                    {combatForecast.attacker.name}
                    <span className="forecast-terrain">
                      {combatForecast.atkTerrain.name}
                      {combatForecast.atkTerrainBonus !== 0 &&
                        ` ${combatForecast.atkTerrainBonus > 0 ? '+' : ''}${combatForecast.atkTerrainBonus}%`}
                    </span>
                  </div>
                  <div className="forecast-hp-bar">
                    <div
                      className="forecast-hp-remain cao"
                      style={{
                        width: `${Math.max(
                          0,
                          ((combatForecast.attacker.hp -
                            (combatForecast.preview.canCounter
                              ? combatForecast.preview.counterDamageMax
                              : 0)) /
                            combatForecast.attacker.maxHp) *
                            100,
                        )}%`,
                      }}
                    />
                    <div
                      className="forecast-hp-loss"
                      style={{
                        width: `${Math.min(
                          100,
                          ((combatForecast.preview.canCounter
                            ? combatForecast.preview.counterDamageMax
                            : 0) /
                            combatForecast.attacker.maxHp) *
                            100,
                        )}%`,
                      }}
                    />
                  </div>
                  <div className="forecast-hp-num">
                    HP {combatForecast.attacker.hp}
                    {combatForecast.preview.canCounter
                      ? ` → ${Math.max(0, combatForecast.attacker.hp - combatForecast.preview.counterDamageMax)}`
                      : '（无反击）'}
                  </div>
                </div>
              </div>

              <div className="forecast-center">
                <div className="forecast-dmg">
                  {combatForecast.preview.damageMin}–{combatForecast.preview.damageMax}
                </div>
                <div className="forecast-meta">
                  <span>命中 {combatForecast.preview.hitChance}%</span>
                  <span>会心 {combatForecast.preview.critChance}%</span>
                </div>
                <div className="forecast-badges">
                  {combatForecast.advantage > 1.05 && (
                    <span className="forecast-badge adv">克制 ×{combatForecast.advantage.toFixed(1)}</span>
                  )}
                  {combatForecast.advantage < 0.95 && (
                    <span className="forecast-badge disadv">不利 ×{combatForecast.advantage.toFixed(1)}</span>
                  )}
                  {combatForecast.preview.lethal && (
                    <span className="forecast-badge lethal">可击破</span>
                  )}
                </div>
              </div>

              <div className="forecast-side right">
                <div className="forecast-info">
                  <div className="forecast-name">
                    <span className="forecast-terrain">
                      {combatForecast.defTerrain.name}
                      {combatForecast.defTerrainBonus !== 0 &&
                        ` ${combatForecast.defTerrainBonus > 0 ? '+' : ''}${combatForecast.defTerrainBonus}%`}
                    </span>
                    {combatForecast.defender.name}
                  </div>
                  <div className="forecast-hp-bar">
                    <div
                      className="forecast-hp-remain enemy"
                      style={{
                        width: `${Math.max(
                          0,
                          ((combatForecast.defender.hp - combatForecast.preview.damageMax) /
                            combatForecast.defender.maxHp) *
                            100,
                        )}%`,
                      }}
                    />
                    <div
                      className="forecast-hp-loss"
                      style={{
                        width: `${Math.min(
                          (combatForecast.defender.hp / combatForecast.defender.maxHp) * 100,
                          (combatForecast.preview.damageMax / combatForecast.defender.maxHp) * 100,
                        )}%`,
                      }}
                    />
                  </div>
                  <div className="forecast-hp-num">
                    HP {combatForecast.defender.hp} →{' '}
                    {Math.max(0, combatForecast.defender.hp - combatForecast.preview.damageMax)}
                  </div>
                </div>
                <img
                  className="forecast-portrait"
                  src={unitPortraitUrl(combatForecast.defender)}
                  alt={combatForecast.defender.name}
                />
              </div>
            </div>
          )}

          {/* Terrain / Hover Readout Strip (bottom-left) */}
          {hoveredTerrain && !combatForecast && (
            <div className="terrain-hud-strip">
              <strong>{hoveredTerrain.name}</strong>
              <span>
                攻×{hoveredTerrain.atkMul.toFixed(2)} · 防×{hoveredTerrain.defMul.toFixed(2)}
              </span>
              {hoveredTerrain.healHp ? (
                <span className="terrain-heal">每回合回复 +{hoveredTerrain.healHp}HP</span>
              ) : null}
              {hoveredUnit && (
                <span className="terrain-unit">
                  · {hoveredUnit.name} Lv{hoveredUnit.level} ({hoveredUnit.hp}/{hoveredUnit.maxHp})
                </span>
              )}
            </div>
          )}

          {message && <div className="battle-toast">{message}</div>}
        </div>

        <aside className="sidebar">
          <section className="sidebar-panel unit-section">
            {selected && cls && ab ? (
              <>
                <div className="unit-profile">
                  <div className={`portrait-frame faction-border-${selected.faction}`}>
                    <img
                      src={unitPortraitUrl(selected)}
                      alt={selected.name}
                      className="unit-portrait-img"
                    />
                  </div>
                  <div className="unit-profile-meta">
                    <div className="unit-head">
                      <span className={`unit-faction faction-${selected.faction}`}>
                        {FACTION_LABEL[selected.faction]}
                      </span>
                      <span className="unit-name">{selected.name}</span>
                    </div>
                    <div className="unit-class-line">
                      <span>{cls.name}</span>
                      <span>Lv {selected.level}</span>
                      {selected.acted && <span className="acted-tag">已行动</span>}
                    </div>
                    <div className="unit-sub">
                      移动 {moveRangeOf(selected)} · 射程 {attackRangeOf(selected).min}–
                      {attackRangeOf(selected).max} · 经验 {selected.exp}/100
                    </div>
                  </div>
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
                      style={{
                        width: `${selected.maxMp ? (selected.mp / selected.maxMp) * 100 : 0}%`,
                      }}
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
                      <th>基础</th>
                      <th>适性</th>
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
                  {(['weapon', 'armor', 'accessory'] as const).map((slot) => {
                    const equip = selected.equip[slot];
                    const item = equip ? ITEMS_BY_ID[equip.itemId] : undefined;
                    const maxExp = item?.treasure ? 200 : 100;
                    const showXp = equip && item && slot !== 'accessory' && equip.level < item.maxLevel;
                    return (
                      <div key={slot} className="equip-pill-card">
                        <ItemKindIcon
                          kind={slot}
                          weaponType={item?.weaponType}
                          isTreasure={item?.treasure}
                          size={22}
                        />
                        <div className="equip-pill-text">
                          <span>{item ? `${item.name} Lv${equip!.level}` : '未装备'}</span>
                          {showXp && (
                            <div className="equip-xp-bar" title={`装备熟练度 ${equip.exp}/${maxExp}`}>
                              <div
                                className="equip-xp-fill"
                                style={{ width: `${Math.min(100, (equip.exp / maxExp) * 100)}%` }}
                              />
                            </div>
                          )}
                        </div>
                      </div>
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
                        type="button"
                        disabled={selected.moved}
                        onClick={() => {
                          sfx.click();
                          setMode('move');
                          setMessage('点击蓝色格子移动；右键取消');
                        }}
                      >
                        移动
                      </button>
                      <button
                        type="button"
                        disabled={attackTargets.length === 0}
                        onClick={() => {
                          sfx.click();
                          setMode('attack');
                          setShowTactics(false);
                          setShowItems(false);
                          setMessage('点击红框敌人攻击');
                        }}
                      >
                        攻击{attackTargets.length ? `（${attackTargets.length}）` : ''}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          sfx.click();
                          setShowTactics((value) => !value);
                          setShowItems(false);
                        }}
                      >
                        策略
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          sfx.click();
                          setShowItems((value) => !value);
                          setShowTactics(false);
                        }}
                      >
                        道具
                      </button>
                      <button type="button" onClick={handleStandby}>
                        待机
                      </button>
                      {canUndoMove ? (
                        <button type="button" className="btn-undo" onClick={handleUndoMove}>
                          撤回移动
                        </button>
                      ) : mode !== 'idle' ? (
                        <button type="button" onClick={cancel}>
                          取消
                        </button>
                      ) : null}
                    </div>
                  )}

                {showTactics && (
                  <div className="submenu">
                    <div className="submenu-title">策略（悬停地图预览范围）</div>
                    {unitTactics(selected).length === 0 && (
                      <p className="muted">尚未习得策略。</p>
                    )}
                    {unitTactics(selected).map((tactic) => (
                      <button
                        type="button"
                        key={tactic.id}
                        className="submenu-item"
                        disabled={!selected || selected.mp < tactic.mp}
                        onClick={() => startTactic(tactic)}
                      >
                        <span className="submenu-item-main">
                          <TacticIcon category={tactic.category} size={22} />
                          <span>{tactic.name}</span>
                        </span>
                        <span className="muted">
                          MP {tactic.mp} · 射程 {tactic.range}
                        </span>
                      </button>
                    ))}
                  </div>
                )}

                {showItems && (
                  <div className="submenu">
                    <div className="submenu-title">消耗道具</div>
                    {Object.entries(campaign.state.inventory)
                      .filter(([id, count]) => count > 0 && ITEMS_BY_ID[id]?.consume)
                      .map(([id, count]) => (
                        <button
                          type="button"
                          key={id}
                          className="submenu-item"
                          onClick={() => useItem(id)}
                        >
                          <span className="submenu-item-main">
                            <ItemKindIcon
                              kind={ITEMS_BY_ID[id]?.kind ?? 'consumable'}
                              isFruit={!!ITEMS_BY_ID[id]?.fruit}
                              size={22}
                            />
                            <span>{ITEMS_BY_ID[id]?.name ?? id}</span>
                          </span>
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
                <p>点击战场上的武将查看详细数据，或按 Tab 切换下一名待行动武将。</p>
                <p className="muted">
                  快捷键：Tab 切人 · E 敌军威胁范围 · G 网格 · Esc 取消/撤回移动 · M 音效
                </p>
              </div>
            )}
          </section>

          <section className="sidebar-panel log-section">
            <h3>战况记录</h3>
            <ul>
              {battle.log.slice(-8).reverse().map((line, index) => (
                <li key={`${battle.log.length}-${index}`}>{line}</li>
              ))}
            </ul>
          </section>
        </aside>
      </div>

      {activeDuel && (
        <DuelOverlay
          activeDuel={activeDuel}
          onClose={() => {
            battle.clearDuel();
            bump();
            if (
              aiRunningRef.current &&
              !battle.currentDialogueLine &&
              (battle.phase === 'ally' || battle.phase === 'enemy')
            ) {
              scheduleAiStep();
            }
          }}
        />
      )}

      {dialogueActive && dialogueLine && !activeDuel && (
        <DialogueBox line={dialogueLine} onAdvance={handleDialogueAdvance} />
      )}

      {showResult && (
        <div className="modal-backdrop">
          <div className="result-card">
            <p className="title-kicker">{victory ? 'VICTORY' : 'DEFEAT'}</p>
            <h2>{victory ? '战斗胜利' : '战斗失败'}</h2>
            {victory ? (
              <>
                <p>{battle.stage.name} · 敌军已被击破（用时 {battle.turn} 回合）。</p>
                <p className="muted">
                  战利品：
                  {battle.outcome?.loot.length
                    ? battle.outcome.loot.map((id) => ITEMS_BY_ID[id]?.name ?? id).join('、')
                    : '无'}
                </p>
                <div className="result-actions">
                  <button
                    type="button"
                    className="menu-button primary"
                    onClick={continueAfterVictory}
                  >
                    领取封赏
                  </button>
                </div>
              </>
            ) : (
              <>
                <p>曹操撤退，战斗失败。</p>
                <div className="result-actions">
                  <button type="button" className="menu-button primary" onClick={onRetry}>
                    重新挑战
                  </button>
                  <button type="button" className="menu-button" onClick={onTitle}>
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
