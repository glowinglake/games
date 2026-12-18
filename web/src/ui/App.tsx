import { useState } from 'react';
import type { Battle } from '../core/battle';
import type { CampaignResult } from '../core/campaign';
import { Campaign } from '../core/campaign';
import type { DialogueLine } from '../core/types';
import { ArmoryScreen } from './ArmoryScreen';
import { BattleScreen } from './BattleScreen';
import { DeployScreen } from './DeployScreen';
import { DialogueBox } from './DialogueBox';
import { EndScreen } from './EndScreen';
import { HelpModal } from './HelpModal';
import { InterludeScreen } from './InterludeScreen';
import { TitleScreen } from './TitleScreen';
import '../styles/game.css';

type Screen =
  | 'title'
  | 'prologue'
  | 'deploy'
  | 'battle'
  | 'interlude'
  | 'armory'
  | 'end';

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
  stageName: string;
}

interface InterludeData {
  result: CampaignResult;
  stageName: string;
}

const DEBUG_PARAMS =
  typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : null;
const DEBUG_MODE = DEBUG_PARAMS?.get('debug') ?? null;
const DEBUG_STAGE = DEBUG_PARAMS?.get('stage') ?? 'yingchuan';

export function App() {
  const [screen, setScreen] = useState<Screen>(
    DEBUG_MODE === 'battle'
      ? 'battle'
      : DEBUG_MODE === 'deploy'
        ? 'deploy'
        : 'title',
  );
  const [campaign, setCampaign] = useState<Campaign | null>(() =>
    DEBUG_MODE === 'battle'
      ? Campaign.newDebugBattle(DEBUG_STAGE)
      : DEBUG_MODE
        ? Campaign.newGame()
        : null,
  );
  const [prologueIndex, setPrologueIndex] = useState(0);
  const [battleKey, setBattleKey] = useState(0);
  const [deployIds, setDeployIds] = useState<string[] | undefined>(undefined);
  const [skipDialogue, setSkipDialogue] = useState(DEBUG_MODE === 'battle');
  const [interlude, setInterlude] = useState<InterludeData | null>(null);
  const [endData, setEndData] = useState<EndData | null>(null);
  const [helpOpen, setHelpOpen] = useState(false);

  function openArmory(): void {
    setScreen('armory');
  }

  function closeArmory(): void {
    if (campaign?.state.stageId) setScreen('deploy');
    else setScreen('title');
  }

  function startNewGame(): void {
    const fresh = Campaign.newGame();
    setCampaign(fresh);
    setPrologueIndex(0);
    setDeployIds(undefined);
    setSkipDialogue(false);
    setInterlude(null);
    setEndData(null);
    setScreen('prologue');
  }

  function continueGame(): void {
    const loaded = Campaign.load();
    if (!loaded) return;
    setCampaign(loaded);
    setDeployIds(undefined);
    setSkipDialogue(false);
    setInterlude(null);
    setEndData(null);
    setBattleKey((key) => key + 1);
    setScreen(loaded.state.stageId ? 'deploy' : 'end');
  }

  function startDebugBattle(stageId: string): void {
    const fresh = Campaign.newDebugBattle(stageId);
    setCampaign(fresh);
    setDeployIds(undefined);
    setSkipDialogue(true);
    setInterlude(null);
    setEndData(null);
    setBattleKey((key) => key + 1);
    setScreen('battle');
  }

  function advancePrologue(choiceIndex?: number): void {
    const line = PROLOGUE[prologueIndex];
    if (line?.choice && choiceIndex !== undefined) {
      const delta = line.choice.options[choiceIndex]?.ambition;
      if (delta && campaign) campaign.applyAmbition(delta);
    }
    if (prologueIndex + 1 >= PROLOGUE.length) {
      setScreen('deploy');
    } else {
      setPrologueIndex((index) => index + 1);
    }
  }

  function startBattle(unitIds: string[]): void {
    setDeployIds(unitIds);
    setBattleKey((key) => key + 1);
    setScreen('battle');
  }

  function handleVictory(result: CampaignResult, battle: Battle): void {
    if (!campaign) return;
    if (result.nextStage) {
      setInterlude({ result, stageName: battle.stage.name });
      setScreen('interlude');
    } else {
      setEndData({
        result,
        ambition: campaign.state.ambition,
        stageName: battle.stage.name,
      });
      setScreen('end');
    }
  }

  function handleRetry(): void {
    setBattleKey((key) => key + 1);
    setScreen('battle');
  }

  return (
    <div className="game-root">
      {screen === 'title' && (
        <TitleScreen
          hasSave={Campaign.hasSave()}
          onStart={startNewGame}
          onContinue={continueGame}
          onDebugBattle={startDebugBattle}
          onHelp={() => setHelpOpen(true)}
        />
      )}

      {screen === 'prologue' && campaign && (
        <div className="prologue-screen">
          <img
            className="prologue-bg"
            src={`${import.meta.env.BASE_URL}assets/prologue-bg.jpg`}
            alt=""
            aria-hidden="true"
          />
          <div className="prologue-scrim" aria-hidden="true" />
          <div className="prologue-heading">
            <span className="chapter-tag">序章 · 中平元年</span>
            <h1>乱世之奸雄</h1>
            <p>建安风骨，始于颍川。</p>
          </div>
          <DialogueBox line={PROLOGUE[prologueIndex]} onAdvance={advancePrologue} />
        </div>
      )}

      {screen === 'deploy' && campaign && (
        <DeployScreen
          campaign={campaign}
          onStart={startBattle}
          onArmory={openArmory}
          onTitle={() => setScreen('title')}
          onHelp={() => setHelpOpen(true)}
        />
      )}

      {screen === 'battle' && campaign && (
        <BattleScreen
          key={battleKey}
          campaign={campaign}
          deployIds={deployIds}
          skipDialogue={skipDialogue}
          onVictory={handleVictory}
          onRetry={handleRetry}
          onTitle={() => setScreen('title')}
          onHelp={() => setHelpOpen(true)}
        />
      )}

      {screen === 'interlude' && campaign && interlude && (
        <InterludeScreen
          campaign={campaign}
          result={interlude.result}
          stageName={interlude.stageName}
          onDeploy={() => setScreen('deploy')}
          onArmory={openArmory}
          onTitle={() => setScreen('title')}
        />
      )}

      {screen === 'armory' && campaign && (
        <ArmoryScreen
          campaign={campaign}
          onExit={closeArmory}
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
