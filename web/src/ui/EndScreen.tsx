import type { Campaign } from '../core/campaign';
import type { CampaignResult } from '../core/campaign';
import type { EndData } from './App';
import { ITEMS_BY_ID, UNITS_BY_ID } from '../data';

interface EndScreenProps {
  campaign: Campaign;
  endData: EndData | null;
  onRestart: () => void;
  onTitle: () => void;
}

export function EndScreen({ campaign, endData, onRestart, onTitle }: EndScreenProps) {
  const result: CampaignResult | undefined = endData?.result;
  const ambition = endData?.ambition ?? campaign.state.ambition;
  const band =
    ambition <= 15 ? '蓝（忠臣 / 神话）' : ambition >= 85 ? '红（奸雄 / 称帝）' : '金（中间 / 史实）';
  const stageName = endData?.stageName ?? '战役';

  return (
    <div className="end-screen">
      <div className="end-card">
        <p className="title-kicker">CHAPTER CLEAR</p>
        <h1>{stageName} · 平定</h1>
        <p className="end-sub">本章战斗全部完成——后续章节与整备系统将在下一阶段交付。</p>

        <div className="end-grid">
          <section>
            <h3>战利品</h3>
            {result?.loot.length ? (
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
              本战获得 <strong>{result?.gold ?? 0}</strong> 金，现有{' '}
              <strong>{campaign.state.gold}</strong> 金。
            </p>
            <h3>加入武将</h3>
            {result?.recruits.length ? (
              <ul>
                {result.recruits.map((id) => (
                  <li key={id}>{UNITS_BY_ID[id]?.name ?? id}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">无</p>
            )}
            <h3>成长</h3>
            {result?.levelUps.length ? (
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
          </section>
          <section>
            <h3>曹操的野心</h3>
            <p>
              {ambition} / 100 · <strong>{band}</strong>
            </p>
            <p className="muted">
              野心 ≤15 → 蓝线（魔王孔明）；16–84 → 金线（曹丕称帝，史实）；≥85 →
              红线（曹操称帝）。分线点在第 31 关「马超迎击战」之后。
            </p>
            <h3>下一阶段计划</h3>
            <ul>
              <li>第二章·群雄割据（濮阳、宛城、下邳）</li>
              <li>整备界面：商店、装备、印绶转职、果子</li>
              <li>野心值 22 选项与三线全关卡</li>
            </ul>
          </section>
        </div>

        <div className="end-actions">
          <button className="menu-button primary" onClick={onRestart}>
            重新开始
          </button>
          <button className="menu-button" onClick={onTitle}>
            返回标题
          </button>
        </div>
      </div>
    </div>
  );
}
