import { useEffect, useMemo, useState, type CSSProperties } from 'react';
import { useGameStore } from '../store/useGameStore';
import type { AttackAnimation, MovementAnimation } from '../types/Game';
import type { Unit } from '../types/Unit';
import { maxHpFor, maxMpFor, statPercent, tileClassName, unitClassName, unitPieceStyle } from './gameBoardPresentation';
import { defaultFacingFor, facingFromPath, facingToward, unitVisualStyle } from './unitVisuals';

const formatSavedAt = (isoDate: string): string => new Date(isoDate).toLocaleString();
const TILE_SIZE = 50;
const UNIT_INSET = 5;
const STEP_MS = 95;
const DEATH_FLASH_MS = 820;

type RenderedUnit = Unit & { isDying?: boolean };

const UnitPanel = ({ title, unit }: { title: string; unit: Unit }) => (
    <section className="panel unit-panel">
        <h3>{title}</h3>
        <strong>{unit.name}</strong>
        <dl>
            <div><dt>Class</dt><dd>{unit.classType}</dd></div>
            <div><dt>HP</dt><dd>{unit.stats.hp}/{maxHpFor(unit)}</dd></div>
            <div><dt>MP</dt><dd>{unit.stats.mp}/{maxMpFor(unit)}</dd></div>
            <div><dt>Attack</dt><dd>{unit.stats.attack}</dd></div>
            <div><dt>Defense</dt><dd>{unit.stats.defense}</dd></div>
            <div><dt>Move</dt><dd>{unit.stats.move}</dd></div>
        </dl>
    </section>
);

const UnitHpBar = ({ unit }: { unit: Unit }) => (
    <div className="unit-hp-bar" aria-label={`${unit.name} HP ${unit.stats.hp} of ${maxHpFor(unit)}`}>
        <div className="unit-hp-bar-current" style={{ width: `${statPercent(unit.stats.hp, maxHpFor(unit))}%` }} />
    </div>
);

const isSameTile = (first: [number, number], second: [number, number]) =>
    first[0] === second[0] && first[1] === second[1];

const finalMovementTile = (movement: MovementAnimation): [number, number] | null =>
    movement.path[movement.path.length - 1] ?? null;

const UnitPiece = ({
    unit,
    selectedUnitId,
    movementAnimation,
    attackAnimation,
    isDying = false,
}: {
    unit: RenderedUnit;
    selectedUnitId: string | null;
    movementAnimation: MovementAnimation | null;
    attackAnimation: AttackAnimation | null;
    isDying?: boolean;
}) => {
    const [animatedTile, setAnimatedTile] = useState<{ movementId: number; tile: [number, number] }>({
        movementId: 0,
        tile: unit.position,
    });
    const activeMovement = movementAnimation?.unitId === unit.id ? movementAnimation : null;
    const activeMovementId = activeMovement?.id;

    useEffect(() => {
        if (!activeMovement || activeMovement.path.length === 0) return undefined;

        const timers = activeMovement.path.map((tile, index) =>
            window.setTimeout(() => setAnimatedTile({ movementId: activeMovement.id, tile }), index * STEP_MS),
        );
        return () => timers.forEach(window.clearTimeout);
    }, [activeMovement, activeMovementId]);

    const visualTile = activeMovement
        ? animatedTile.movementId === activeMovement.id
            ? animatedTile.tile
            : activeMovement.path[0] ?? unit.position
        : unit.position;
    const visualUnit: Unit = { ...unit, position: visualTile };
    const movementFacing = activeMovement
        ? facingFromPath(activeMovement.path, visualTile, defaultFacingFor(unit))
        : defaultFacingFor(unit);
    const isAttacker = attackAnimation?.attackerId === unit.id;
    const isDefender = attackAnimation?.defenderId === unit.id;
    const activeMovementFinalTile = activeMovement ? finalMovementTile(activeMovement) : null;
    const actionTargetTile = isAttacker ? attackAnimation?.to : null;
    const shouldFaceActionTarget = Boolean(actionTargetTile) && (
        !activeMovementFinalTile || isSameTile(visualTile, activeMovementFinalTile)
    );
    const unitFacing = shouldFaceActionTarget && actionTargetTile
        ? facingToward(visualTile, actionTargetTile, movementFacing)
        : movementFacing;
    const attackDelayStyle = (isAttacker || isDefender) && attackAnimation?.delayMs
        ? ({ '--attack-delay-ms': `${attackAnimation.delayMs}ms` } as CSSProperties)
        : {};

    return (
        <div
            className={[
                unitClassName(unit, selectedUnitId),
                activeMovement ? 'unit-moving' : '',
                isAttacker ? 'unit-attacking' : '',
                isDefender ? 'unit-hit' : '',
                isDying ? 'unit-dying' : '',
            ].filter(Boolean).join(' ')}
            data-testid={`unit-${unit.id}`}
            style={{ ...unitPieceStyle(visualUnit, TILE_SIZE, UNIT_INSET), ...unitVisualStyle(unit, unitFacing), ...attackDelayStyle }}
        >
            <UnitHpBar unit={unit} />
            <div className="unit-sprite" aria-hidden="true" />
            <span className="unit-nameplate">{unit.name.substring(0, 2)}</span>
        </div>
    );
};

export const GameUI = () => {
    const mode = useGameStore((state) => state.mode);
    const chapters = useGameStore((state) => state.chapters);
    const currentChapterId = useGameStore((state) => state.currentChapterId);
    const currentMap = useGameStore((state) => state.currentMap);
    const coins = useGameStore((state) => state.coins);
    const visitedChapters = useGameStore((state) => state.visitedChapters);
    const unlockedChapters = useGameStore((state) => state.unlockedChapters);
    const playerUnits = useGameStore((state) => state.playerUnits);
    const enemyUnits = useGameStore((state) => state.enemyUnits);
    const selectedUnitId = useGameStore((state) => state.selectedUnitId);
    const reachableTiles = useGameStore((state) => state.reachableTiles);
    const attackableTiles = useGameStore((state) => state.attackableTiles);
    const attackPreviewTiles = useGameStore((state) => state.attackPreviewTiles);
    const hoveredTile = useGameStore((state) => state.hoveredTile);
    const turnPhase = useGameStore((state) => state.turnPhase);
    const gridCurrentTurn = useGameStore((state) => state.gridCurrentTurn);
    const gridMaxTurns = useGameStore((state) => state.gridMaxTurns);
    const contextMenu = useGameStore((state) => state.contextMenu);
    const movementAnimation = useGameStore((state) => state.movementAnimation);
    const attackAnimation = useGameStore((state) => state.attackAnimation);
    const battleOutcome = useGameStore((state) => state.battleOutcome);
    const message = useGameStore((state) => state.message);
    const saveSlots = useGameStore((state) => state.saveSlots);
    const startNewGame = useGameStore((state) => state.startNewGame);
    const loadSave = useGameStore((state) => state.loadSave);
    const saveGame = useGameStore((state) => state.saveGame);
    const refreshSaveSlots = useGameStore((state) => state.refreshSaveSlots);
    const enterGrid = useGameStore((state) => state.enterGrid);
    const exitGrid = useGameStore((state) => state.exitGrid);
    const endTurn = useGameStore((state) => state.endTurn);
    const selectUnit = useGameStore((state) => state.selectUnit);
    const moveSelectedUnit = useGameStore((state) => state.moveSelectedUnit);
    const chooseAction = useGameStore((state) => state.chooseAction);
    const confirmAttackAt = useGameStore((state) => state.confirmAttackAt);
    const cancelAction = useGameStore((state) => state.cancelAction);
    const confirmBattleOutcome = useGameStore((state) => state.confirmBattleOutcome);
    const handleHoverTile = useGameStore((state) => state.handleHoverTile);
    const clearHover = useGameStore((state) => state.clearHover);

    const [saveName, setSaveName] = useState('autosave');
    const [renderedUnits, setRenderedUnits] = useState<RenderedUnit[]>([]);
    const [revealedBattleOutcomeAttack, setRevealedBattleOutcomeAttack] = useState<AttackAnimation | null>(null);

    useEffect(() => {
        refreshSaveSlots();
    }, [refreshSaveSlots]);

    const currentChapter = chapters.find((chapter) => chapter.id === currentChapterId);
    const allUnits = useMemo(() => [...playerUnits, ...enemyUnits], [playerUnits, enemyUnits]);
    const selectedUnit = allUnits.find((unit) => unit.id === selectedUnitId);
    const hoveredUnit = hoveredTile
        ? allUnits.find((unit) => unit.position[0] === hoveredTile[0] && unit.position[1] === hoveredTile[1])
        : undefined;
    const allPlayerUnitsDone = playerUnits.length > 0 && playerUnits.every((unit) => unit.actionState === 'done');
    const outcomeConfirmLabel = battleOutcome?.result === 'victory'
        ? `Continue to ${battleOutcome.nextChapterTitle}`
        : `Return to ${battleOutcome?.nextChapterTitle ?? 'Chapter Status'}`;
    const shouldShowBattleOutcome = Boolean(
        battleOutcome && (!attackAnimation || revealedBattleOutcomeAttack === attackAnimation),
    );
    const gridTiles = Array.from({ length: currentMap.width * currentMap.height }, (_, index) => {
        const x = index % currentMap.width;
        const y = Math.floor(index / currentMap.width);
        return [x, y] as [number, number];
    });
    const boardWidth = currentMap.width * TILE_SIZE;
    const boardHeight = currentMap.height * TILE_SIZE;
    const boardUnits = mode === 'grid' ? renderedUnits : allUnits;

    useEffect(() => {
        const timer = window.setTimeout(() => {
            if (mode !== 'grid') {
                setRenderedUnits(allUnits);
                return;
            }

            setRenderedUnits((previousUnits) => {
                const currentIds = new Set(allUnits.map((unit) => unit.id));
                const currentUnits = allUnits.map((unit) => ({ ...unit, isDying: false }));
                const newlyDefeatedUnits = previousUnits
                    .filter((unit) => !currentIds.has(unit.id) && !unit.isDying)
                    .map((unit) => ({
                        ...unit,
                        stats: { ...unit.stats, hp: 0 },
                        actionState: 'done' as const,
                        isDying: true,
                    }));

                return [...currentUnits, ...newlyDefeatedUnits];
            });
        }, 0);

        return () => window.clearTimeout(timer);
    }, [allUnits, mode]);

    useEffect(() => {
        if (!renderedUnits.some((unit) => unit.isDying)) return undefined;

        const timer = window.setTimeout(() => {
            setRenderedUnits((units) => units.filter((unit) => !unit.isDying));
        }, DEATH_FLASH_MS);

        return () => window.clearTimeout(timer);
    }, [renderedUnits]);

    useEffect(() => {
        if (!battleOutcome || !attackAnimation) return undefined;

        const timer = window.setTimeout(() => {
            setRevealedBattleOutcomeAttack(attackAnimation);
        }, (attackAnimation.delayMs ?? 0) + DEATH_FLASH_MS);

        return () => window.clearTimeout(timer);
    }, [attackAnimation, battleOutcome]);

    const handleTileClick = (x: number, y: number) => {
        const clickedUnit = allUnits.find((unit) => unit.position[0] === x && unit.position[1] === y);

        if (selectedUnit?.actionState === 'attack_pending') {
            confirmAttackAt(x, y);
            return;
        }

        if (clickedUnit) {
            selectUnit(clickedUnit.id);
            return;
        }

        if (selectedUnitId) {
            moveSelectedUnit(x, y);
        }
    };

    return (
        <div
            className="ui-layer"
            onContextMenu={(event) => {
                if (mode !== 'grid') return;
                event.preventDefault();
                cancelAction();
            }}
        >
            {mode === 'menu' && (
                <main className="screen menu-screen">
                    <section className="panel menu-panel">
                        <p className="eyebrow">Cao Cao's Conquest</p>
                        <h1>War Chess</h1>
                        <p>{message}</p>
                        <div className="button-row">
                            <button type="button" onClick={startNewGame}>New Game</button>
                        </div>
                        <div className="save-list">
                            <h2>Saved Games</h2>
                            {saveSlots.length === 0 ? (
                                <p className="muted">No browser saves yet.</p>
                            ) : (
                                saveSlots.map((slot) => (
                                    <button type="button" key={slot.name} onClick={() => loadSave(slot.name)}>
                                        <span>{slot.name}</span>
                                        <small>{formatSavedAt(slot.savedAt)}</small>
                                    </button>
                                ))
                            )}
                        </div>
                    </section>
                </main>
            )}

            {mode === 'play' && (
                <>
                    {currentMap.backgroundImage && (
                        <div
                            className="battlefield-art-layer"
                            aria-hidden="true"
                            style={{
                                width: `${boardWidth}px`,
                                height: `${boardHeight}px`,
                                backgroundImage: `url("${currentMap.backgroundImage}")`,
                            }}
                        />
                    )}

                    <div
                        className="unit-piece-layer"
                        style={{
                            width: `${boardWidth}px`,
                            height: `${boardHeight}px`,
                        }}
                    >
                        {boardUnits.map((unit) => (
                            <UnitPiece
                                key={unit.id}
                                unit={unit}
                                selectedUnitId={selectedUnitId}
                                movementAnimation={null}
                                attackAnimation={null}
                                isDying={false}
                            />
                        ))}
                    </div>

                    <main className="screen status-screen">
                        <section className="panel status-panel">
                            <p className="eyebrow">Chapter Status</p>
                            <h1>{currentChapter?.title ?? currentChapterId}</h1>
                            <p>{currentChapter?.description}</p>
                            <div className="status-grid">
                                <span>Coins</span><strong>{coins}</strong>
                                <span>Visited</span><strong>{visitedChapters.length}</strong>
                                <span>Unlocked</span><strong>{unlockedChapters.length}</strong>
                                <span>Units</span><strong>{playerUnits.length}</strong>
                            </div>
                            <p className="message">{message}</p>
                            <div className="button-row">
                                <button type="button" onClick={enterGrid}>Enter Grid</button>
                                <button type="button" onClick={() => useGameStore.setState({ mode: 'save' })}>Save</button>
                                <button type="button" onClick={() => useGameStore.setState({ mode: 'menu' })}>Main Menu</button>
                            </div>
                        </section>
                    </main>
                </>
            )}

            {mode === 'save' && (
                <main className="screen save-screen">
                    <section className="panel save-panel">
                        <p className="eyebrow">Save Game</p>
                        <h1>Named Save Slot</h1>
                        <form
                            onSubmit={(event) => {
                                event.preventDefault();
                                saveGame(saveName);
                            }}
                        >
                            <label htmlFor="save-name">Save name</label>
                            <input
                                id="save-name"
                                value={saveName}
                                onChange={(event) => setSaveName(event.target.value)}
                                autoFocus
                            />
                            <div className="button-row">
                                <button type="submit">Save</button>
                                <button type="button" onClick={() => useGameStore.setState({ mode: 'play' })}>Cancel</button>
                            </div>
                        </form>
                        <div className="save-list compact">
                            {saveSlots.map((slot) => (
                                <button type="button" key={slot.name} onClick={() => setSaveName(slot.name)}>
                                    <span>{slot.name}</span>
                                    <small>{formatSavedAt(slot.savedAt)}</small>
                                </button>
                            ))}
                        </div>
                    </section>
                </main>
            )}

            {mode === 'grid' && (
                <>
                    {currentMap.backgroundImage && (
                        <div
                            className="battlefield-art-layer"
                            aria-hidden="true"
                            style={{
                                width: `${currentMap.width * TILE_SIZE}px`,
                                height: `${currentMap.height * TILE_SIZE}px`,
                                backgroundImage: `url("${currentMap.backgroundImage}")`,
                            }}
                        />
                    )}

                    <div
                        className="grid-hit-layer"
                        style={{
                            gridTemplateColumns: `repeat(${currentMap.width}, ${TILE_SIZE}px)`,
                            gridTemplateRows: `repeat(${currentMap.height}, ${TILE_SIZE}px)`,
                        }}
                    >
                        {gridTiles.map(([x, y]) => (
                            <button
                                type="button"
                                key={`${x}-${y}`}
                                className={tileClassName(x, y, {
                                    reachableTiles,
                                    attackPreviewTiles,
                                    attackableTiles,
                                    selectedUnit,
                                })}
                                aria-label={`Tile ${x}, ${y}`}
                                tabIndex={-1}
                                onClick={() => handleTileClick(x, y)}
                                onMouseEnter={() => handleHoverTile(x, y)}
                                onMouseLeave={clearHover}
                                onContextMenu={(event) => event.preventDefault()}
                            />
                        ))}
                    </div>

                    <div
                        className="unit-piece-layer"
                        style={{
                            width: `${boardWidth}px`,
                            height: `${boardHeight}px`,
                        }}
                    >
                        {boardUnits.map((unit) => (
                            <UnitPiece
                                key={unit.id}
                                unit={unit}
                                selectedUnitId={selectedUnitId}
                                movementAnimation={movementAnimation}
                                attackAnimation={attackAnimation}
                                isDying={'isDying' in unit ? Boolean(unit.isDying) : false}
                            />
                        ))}
                        {attackAnimation && (
                            <div
                                key={attackAnimation.id}
                                className="attack-effect"
                                style={{
                                    left: `${attackAnimation.to[0] * TILE_SIZE + TILE_SIZE / 2}px`,
                                    top: `${attackAnimation.to[1] * TILE_SIZE + TILE_SIZE / 2}px`,
                                    animationDelay: `${attackAnimation.delayMs ?? 0}ms`,
                                }}
                            />
                        )}
                    </div>

                    <header className="hud">
                        <section className="panel hud-panel">
                            <strong>{currentChapter?.title ?? currentChapterId}</strong>
                            <span>{currentMap.width} x {currentMap.height}</span>
                            <span>Turn {gridCurrentTurn}/{gridMaxTurns}</span>
                            <span>{turnPhase === 'player' ? 'Player Turn' : 'Enemy Turn'}</span>
                            <span>Coins {coins}</span>
                        </section>
                        <section className="panel hud-message">
                            <span>{message}</span>
                            {turnPhase === 'player' && allPlayerUnitsDone && <strong>All player units are done.</strong>}
                        </section>
                        <div className="hud-actions">
                            <button type="button" onClick={endTurn}>End Turn</button>
                            <button type="button" onClick={exitGrid}>Exit Grid</button>
                        </div>
                    </header>

                    <aside className="info-stack">
                        {selectedUnit && <UnitPanel title="Selected Unit" unit={selectedUnit} />}
                        {hoveredUnit && hoveredUnit.id !== selectedUnit?.id && <UnitPanel title="Hovered Unit" unit={hoveredUnit} />}
                    </aside>

                    {contextMenu.visible && contextMenu.tile && selectedUnit && (
                        <div
                            className="action-menu"
                            style={{
                                left: `${contextMenu.tile[0] * TILE_SIZE + 56}px`,
                                top: `calc(var(--grid-top-offset) + ${contextMenu.tile[1] * TILE_SIZE + 8}px)`,
                            }}
                        >
                            <button type="button" disabled={!contextMenu.canAttack} onClick={() => chooseAction('attack')}>
                                Attack
                            </button>
                            <button type="button" disabled onClick={() => chooseAction('cast')}>
                                Cast
                            </button>
                            <button type="button" onClick={() => chooseAction('stay')}>
                                Stay
                            </button>
                            <button type="button" onClick={() => chooseAction('cancel')}>
                                Cancel
                            </button>
                        </div>
                    )}

                    {battleOutcome && shouldShowBattleOutcome && (
                        <div className="battle-outcome-overlay" role="dialog" aria-modal="true" aria-labelledby="battle-outcome-title">
                            <section className={`panel battle-outcome-banner battle-outcome-${battleOutcome.result}`}>
                                <p className="eyebrow">Battle Result</p>
                                <h1 id="battle-outcome-title">{battleOutcome.title}</h1>
                                <p className="message">{battleOutcome.message}</p>
                                <dl>
                                    <div><dt>Chapter</dt><dd>{currentChapter?.title ?? battleOutcome.chapterId}</dd></div>
                                    <div><dt>Next</dt><dd>{battleOutcome.nextChapterTitle}</dd></div>
                                </dl>
                                <div className="button-row">
                                    <button type="button" onClick={confirmBattleOutcome}>
                                        {outcomeConfirmLabel}
                                    </button>
                                </div>
                            </section>
                        </div>
                    )}
                </>
            )}
        </div>
    );
};
