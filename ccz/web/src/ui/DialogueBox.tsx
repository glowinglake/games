import { useEffect, useState } from 'react';
import type { DialogueLine } from '../core/types';
import { sfx } from '../render/audio';
import { speakerPortraitUrl } from './portraits';

interface DialogueBoxProps {
  line: DialogueLine;
  onAdvance: (choiceIndex?: number) => void;
}

const ENEMY_SPEAKERS = new Set([
  '张梁', '张宝', '华雄', '吕布', '董卓', '李儒', '徐荣', '管亥', '陶谦',
]);

export function DialogueBox({ line, onAdvance }: DialogueBoxProps) {
  const [revealed, setRevealed] = useState(0);
  const fullLength = line.text.length;
  const done = revealed >= fullLength;

  useEffect(() => {
    setRevealed(0);
    if (!fullLength) return;
    const timer = window.setInterval(() => {
      setRevealed((count) => {
        if (count + 2 >= fullLength) {
          window.clearInterval(timer);
          return fullLength;
        }
        return count + 2;
      });
    }, 22);
    return () => window.clearInterval(timer);
  }, [line.text, fullLength]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (line.choice) {
        const idx = Number(event.key) - 1;
        if (idx >= 0 && idx < line.choice.options.length) {
          event.preventDefault();
          sfx.select();
          onAdvance(idx);
        }
        return;
      }
      if (event.key === ' ' || event.key === 'Enter') {
        event.preventDefault();
        if (!done) {
          setRevealed(fullLength);
        } else {
          sfx.click();
          onAdvance();
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [line, done, fullLength, onAdvance]);

  const portraitUrl = speakerPortraitUrl(line.speaker, line.speakerUnit);
  const isEnemy = line.speaker ? ENEMY_SPEAKERS.has(line.speaker) : false;

  return (
    <div className="dialogue-backdrop">
      <div
        className={`dialogue-box ${portraitUrl ? 'has-portrait' : ''} ${isEnemy ? 'enemy-side' : ''}`}
        onClick={() => {
          if (line.choice) return;
          if (!done) {
            setRevealed(fullLength);
          } else {
            sfx.click();
            onAdvance();
          }
        }}
        role="presentation"
      >
        {portraitUrl && (
          <div className={`dialogue-portrait-frame ${isEnemy ? 'enemy' : 'wei'}`}>
            <img src={portraitUrl} alt={line.speaker ?? ''} className="dialogue-portrait-img" />
          </div>
        )}

        <div className="dialogue-body">
          {line.speaker && (
            <div className={`dialogue-speaker ${isEnemy ? 'enemy' : ''}`}>{line.speaker}</div>
          )}
          <p className="dialogue-text">{line.text.slice(0, revealed)}</p>
          {line.choice ? (
            <div className="dialogue-choices">
              {line.choice.options.map((option, index) => (
                <button
                  type="button"
                  key={option.text}
                  className="choice-button"
                  onClick={(event) => {
                    event.stopPropagation();
                    sfx.select();
                    onAdvance(index);
                  }}
                >
                  <span className="choice-index">{index + 1}</span>
                  <span>{option.text}</span>
                </button>
              ))}
            </div>
          ) : (
            <div className="dialogue-hint">{done ? '点击或按空格继续 ▼' : '点击显示全文…'}</div>
          )}
        </div>
      </div>
    </div>
  );
}
