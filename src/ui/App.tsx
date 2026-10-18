import { useState } from 'react';
import type { CampaignResult } from '../core/campaign';
import { Campaign } from '../core/campaign';
import type { Battle } from '../core/battle';
import type { DialogueLine } from '../core/types';
import { BattleScreen } from './BattleScreen';
import { DialogueBox } from './DialogueBox';
import { EndScreen } from './EndScreen';
import { HelpModal } from './HelpModal';
import { TitleScreen } from './TitleScreen';
import '../styles/game.css';

type Screen = 'title' | 'prologue' | 'battle' | 'end';

const PROLOGUE: DialogueLine[] = [
  {
    speaker: '旁白',
    text: '中平元年（184 年），黄巾起义，八州震动，汉室倾颓。',
  },
  {
    speaker: '许劭',
    text: '孟德，你可知我如何评你？',
  },
  {
    speaker: '许劭',
    text: '「治世之能臣，乱世之奸雄。」',
  },
  {
    speaker: '许劭',
    text: '那么，你想做哪一种曹操？',
    choice: {
      prompt: '你的回答是……',
      options: [
        { text: '正是吾心所愿（野心 +10）', ambition: 10 },
        { text: '似乎言之过早（野心 −10）', ambition: -10 },
      ],
    },
  },
  {
    speaker: '曹操',
    text: '天下如何评说，我自会走出一条自己的路。',
  },
];

export interface EndData {
  result: CampaignResult;
  ambition: number;
}

const DEBUG_MODE =
  typeof window !== 'undefined'
    ? new URLSearchParams(window.location.search).get('debug')
    : null;

export function App() {
  const [screen, setScreen] = useState<Screen>(
    DEBUG_MODE === 'battle' ? 'battle' : 'title',
  );
  const [campaign, setCampaign] = useState<Campaign | null>(() =>
    DEBUG_MODE === 'battle' ? Campaign.newGame() : null,
  );
  const [prologueIndex, setPrologueIndex] = useState(0);
  const [battleKey, setBattleKey] = useState(0);
  const [endData, setEndData] = useState<EndData | null>(null);
  const [helpOpen, setHelpOpen] = useState(false);

  function startNewGame(): void {
    const fresh = Campaign.newGame();
    setCampaign(fresh);
    setPrologueIndex(0);
    setEndData(null);
    setScreen('prologue');
  }

  function continueGame(): void {
    const loaded = Campaign.load();
    if (!loaded) return;
    setCampaign(loaded);
    setEndData(null);
    setBattleKey((key) => key + 1);
    setScreen(loaded.state.stageId ? 'battle' : 'end');
  }

  function advancePrologue(choiceIndex?: number): void {
    const line = PROLOGUE[prologueIndex];
    if (line?.choice && choiceIndex !== undefined) {
      const delta = line.choice.options[choiceIndex]?.ambition;
      if (delta && campaign) campaign.applyAmbition(delta);
    }
    if (prologueIndex + 1 >= PROLOGUE.length) {
      setBattleKey((key) => key + 1);
      setScreen('battle');
    } else {
      setPrologueIndex((index) => index + 1);
    }
  }

  function handleVictory(result: CampaignResult, _battle: Battle): void {
    if (!campaign) return;
    setEndData({ result, ambition: campaign.state.ambition });
    setScreen('end');
  }

  function handleRetry(): void {
    setBattleKey((key) => key + 1);
  }

  return (
    <div className="game-root">
      {screen === 'title' && (
        <TitleScreen
          hasSave={Campaign.hasSave()}
          onStart={startNewGame}
          onContinue={continueGame}
          onHelp={() => setHelpOpen(true)}
        />
      )}

      {screen === 'prologue' && campaign && (
        <div className="prologue-screen">
          <div className="prologue-heading">
            <span className="chapter-tag">序章</span>
            <h1>乱世之奸雄</h1>
            <p>建安风骨，始于颍川。</p>
          </div>
          <DialogueBox
            line={PROLOGUE[prologueIndex]}
            onAdvance={advancePrologue}
          />
        </div>
      )}

      {screen === 'battle' && campaign && (
        <BattleScreen
          key={battleKey}
          campaign={campaign}
          onVictory={handleVictory}
          onRetry={handleRetry}
          onTitle={() => setScreen('title')}
          onHelp={() => setHelpOpen(true)}
        />
      )}

      {screen === 'end' && campaign && (
        <EndScreen
          campaign={campaign}
          endData={endData}
          onRestart={startNewGame}
          onTitle={() => setScreen('title')}
        />
      )}

      {helpOpen && <HelpModal onClose={() => setHelpOpen(false)} />}
    </div>
  );
}
