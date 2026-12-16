import type { DialogueLine } from '../core/types';

interface DialogueBoxProps {
  line: DialogueLine;
  onAdvance: (choiceIndex?: number) => void;
}

export function DialogueBox({ line, onAdvance }: DialogueBoxProps) {
  return (
    <div className="dialogue-backdrop">
      <div
        className="dialogue-box"
        onClick={() => {
          if (!line.choice) onAdvance();
        }}
        role="presentation"
      >
        {line.speaker && <div className="dialogue-speaker">{line.speaker}</div>}
        <p className="dialogue-text">{line.text}</p>
        {line.choice ? (
          <div className="dialogue-choices">
            {line.choice.options.map((option, index) => (
              <button
                key={option.text}
                className="choice-button"
                onClick={(event) => {
                  event.stopPropagation();
                  onAdvance(index);
                }}
              >
                {option.text}
              </button>
            ))}
          </div>
        ) : (
          <div className="dialogue-hint">点击继续 ▼</div>
        )}
      </div>
    </div>
  );
}
