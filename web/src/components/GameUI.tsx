import { useEffect, useMemo, useState } from 'react';
import { useGameStore } from '../store/useGameStore';
import type { Unit } from '../types/Unit';
import { tileClassName, unitClassName, unitPieceStyle } from './gameBoardPresentation';

const formatSavedAt = (isoDate: string): string => new Date(isoDate).toLocaleString();

const UnitPanel = ({ title, unit }: { title: string; unit: Unit }) => (
    <section className="panel unit-panel">
        <h3>{title}</h3>
        <strong>{unit.name}</strong>
        <dl>
            <div><dt>Class</dt><dd>{unit.classType}</dd></div>
            <div><dt>HP</dt><dd>{unit.stats.hp}</dd></div>
            <div><dt>MP</dt><dd>{unit.stats.mp}</dd></div>
            <div><dt>Attack</dt><dd>{unit.stats.attack}</dd></div>
            <div><dt>Defense</dt><dd>{unit.stats.defense}</dd></div>
            <div><dt>Move</dt><dd>{unit.stats.move}</dd></div>
        </dl>
    </section>
);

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
    const handleHoverTile = useGameStore((state) => state.handleHoverTile);
    const clearHover = useGameStore((state) => state.clearHover);

    const [saveName, setSaveName] = useState('autosave');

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
    const gridTiles = Array.from({ length: currentMap.width * currentMap.height }, (_, index) => {
        const x = index % currentMap.width;
        const y = Math.floor(index / currentMap.width);
        return [x, y] as [number, number];
    });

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
                    <div
                        className="grid-hit-layer"
                        style={{
                            gridTemplateColumns: `repeat(${currentMap.width}, 50px)`,
                            gridTemplateRows: `repeat(${currentMap.height}, 50px)`,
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
                            width: `${currentMap.width * 50}px`,
                            height: `${currentMap.height * 50}px`,
                        }}
                    >
                        {allUnits.map((unit) => (
                            <div
                                key={unit.id}
                                className={unitClassName(unit, selectedUnitId)}
                                data-testid={`unit-${unit.id}`}
                                style={unitPieceStyle(unit)}
                            >
                                <span>{unit.name.substring(0, 2)}</span>
                            </div>
                        ))}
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
                                left: `${contextMenu.tile[0] * 50 + 56}px`,
                                top: `${contextMenu.tile[1] * 50 + 8}px`,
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
                </>
            )}
        </div>
    );
};
