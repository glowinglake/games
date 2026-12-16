import type { Campaign } from '../core/campaign';
import type { CampaignResult } from '../core/campaign';
import { ITEMS_BY_ID, UNITS_BY_ID } from '../data';

interface InterludeScreenProps {
  campaign: Campaign;
  result: CampaignResult;
  stageName: string;
  onDeploy: () => void;
  onArmory: () => void;
  onTitle: () => void;
}

export function InterludeScreen({
  campaign,
  result,
  stageName,
  onDeploy,
  onArmory,
  onTitle,
}: InterludeScreenProps) {
  const nextStage = campaign.state.stageId ? campaign.stage : undefined;

  return (
    <div className="interlude-screen">
      <div className="interlude-card">
        <p className="title-kicker">BATTLE CLEAR</p>
        <h1>{stageName} · 平定</h1>
        <p className="end-sub">战后整备与封赏（整备界面将在下一阶段交付）。</p>

        <div className="end-grid">
          <section>
            <h3>战利品</h3>
            {result.loot.length ? (
              <ul>
                {result.loot.map((item, index) => (
                  <li key={`${item}-${index}`}>{ITEMS_BY_ID[item]?.name ?? item}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">无</p>
            )}
            <h3>军资</h3>
            <p>
              本战获得 <strong>{result.gold}</strong> 金，现有 {campaign.state.gold} 金。
            </p>
            <h3>加入武将</h3>
            {result.recruits.length ? (
              <ul>
                {result.recruits.map((id) => (
                  <li key={id}>{UNITS_BY_ID[id]?.name ?? id}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">无</p>
            )}
          </section>
          <section>
            <h3>成长</h3>
            {result.levelUps.length ? (
              <ul>
                {result.levelUps.map((entry) => (
                  <li key={entry.name}>
                    {entry.name} → Lv {entry.level}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">本战无人升级</p>
            )}
            <h3>下一战</h3>
            {nextStage ? (
              <p>
                {nextStage.chapter} · <strong>{nextStage.name}</strong>
              </p>
            ) : (
              <p>本章全部战斗完成。</p>
            )}
            <h3>曹操的野心</h3>
            <p>
              {campaign.state.ambition} / 100 ·{' '}
              <strong>
                {campaign.ambitionBand === 'blue'
                  ? '蓝线（忠臣 / 神话）'
                  : campaign.ambitionBand === 'red'
                    ? '红线（奸雄 / 称帝）'
                    : '金线（中间 / 史实）'}
              </strong>
            </p>
          </section>
        </div>

        <div className="end-actions">
          {nextStage ? (
            <>
              <button className="menu-button primary" onClick={onDeploy}>
                出战下一关
              </button>
              <button className="menu-button" onClick={onArmory}>
                整备
              </button>
              <button className="menu-button" onClick={onTitle}>
                返回标题
              </button>
            </>
          ) : (
            <button className="menu-button primary" onClick={onTitle}>
              返回标题
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
