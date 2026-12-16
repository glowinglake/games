import { useEffect } from 'react';
import type { ActiveDuel } from '../core/battle';
import { sfx } from '../render/audio';
import { unitPortraitUrl } from './portraits';

interface DuelOverlayProps {
  activeDuel: ActiveDuel;
  onClose: () => void;
}

export function DuelOverlay({ activeDuel, onClose }: DuelOverlayProps) {
  const { duel, weiUnit, enemyUnit } = activeDuel;

  useEffect(() => {
    sfx.duelClash();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === ' ' || event.key === 'Enter' || event.key === 'Escape') {
        event.preventDefault();
        sfx.click();
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div
      className="duel-backdrop"
      onClick={() => {
        sfx.click();
        onClose();
      }}
      role="presentation"
    >
      <div className="duel-banner">
        <div className="duel-header">
          <span className="duel-seal">武将单挑</span>
          <h2>{duel.title}</h2>
        </div>

        <div className="duel-versus">
          <div className="duel-fighter left">
            <div className="duel-portrait-wrap wei">
              <img src={unitPortraitUrl(weiUnit)} alt={weiUnit.name} />
            </div>
            <div className="duel-quote">
              <strong className="fighter-name wei">{weiUnit.name}</strong>
              <p>「{duel.weiLine}」</p>
            </div>
          </div>

          <div className="duel-vs-emblem" aria-hidden="true">
            VS
          </div>

          <div className="duel-fighter right">
            <div className="duel-quote">
              <strong className="fighter-name enemy">{enemyUnit.name}</strong>
              <p>「{duel.enemyLine}」</p>
            </div>
            <div className="duel-portrait-wrap enemy">
              <img src={unitPortraitUrl(enemyUnit)} alt={enemyUnit.name} />
            </div>
          </div>
        </div>

        <div className="duel-outcome">{duel.outcomeNote}</div>
        <div className="dialogue-hint">点击或按空格继续战斗 ▼</div>
      </div>
    </div>
  );
}
