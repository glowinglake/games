import type { Campaign, CampaignResult } from '../core/campaign';
import { ITEMS_BY_ID, UNITS_BY_ID } from '../data';
import { sfx } from '../render/audio';
import { portraitUrlByDefId } from './portraits';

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
        <p className="end-sub">战后封赏已毕，可前往军备整备强化部队，或直接进军下一关。</p>

        <div className="end-grid">
          <section>
            <h3>缴获战利品</h3>
            {result.loot.length ? (
              <ul>
                {result.loot.map((item, index) => (
                  <li key={`${item}-${index}`}>{ITEMS_BY_ID[item]?.name ?? item}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">无</p>
            )}
            <h3>军资赏赐</h3>
            <p>
              本战获得 <strong>{result.gold}</strong> 金，现有 <strong>{campaign.state.gold}</strong> 金。
            </p>
            <h3>新晋武将</h3>
            {result.recruits.length ? (
              <div className="recruit-portraits">
                {result.recruits.map((id) => (
                  <div key={id} className="recruit-chip">
                    <img src={portraitUrlByDefId(id, 'cao')} alt={UNITS_BY_ID[id]?.name ?? id} />
                    <span>{UNITS_BY_ID[id]?.name ?? id}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="muted">无</p>
            )}
          </section>
          <section>
            <h3>战功成长</h3>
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
            <h3>下一战役</h3>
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
              <button
                type="button"
                className="menu-button primary"
                onClick={() => {
                  sfx.select();
                  onDeploy();
                }}
              >
                出战下一关
              </button>
              <button
                type="button"
                className="menu-button"
                onClick={() => {
                  sfx.click();
                  onArmory();
                }}
              >
                军备整备
              </button>
              <button type="button" className="menu-button" onClick={onTitle}>
                返回标题
              </button>
            </>
          ) : (
            <button type="button" className="menu-button primary" onClick={onTitle}>
              返回标题
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
