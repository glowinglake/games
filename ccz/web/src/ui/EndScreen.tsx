import type { Campaign, CampaignResult } from '../core/campaign';
import type { EndData } from './App';
import { ITEMS_BY_ID, UNITS_BY_ID } from '../data';
import { portraitUrlByDefId } from './portraits';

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
  const stageName = endData?.stageName ?? '第一章';

  return (
    <div className="end-screen with-scene-bg">
      <img
        className="scene-bg-img"
        src={`${import.meta.env.BASE_URL}assets/victory-hall-bg.jpg`}
        alt=""
        aria-hidden="true"
      />
      <div className="scene-bg-scrim" aria-hidden="true" />
      <div className="end-card">
        <p className="title-kicker">CHAPTER 1 CLEAR</p>
        <h1>{stageName} · 凯旋</h1>
        <p className="end-sub">第一章·霸王诞生（六关战役）全数平定，建安霸业自此开启。</p>

        <div className="end-grid">
          <section>
            <h3>本战战利品</h3>
            {result?.loot.length ? (
              <ul>
                {result.loot.map((item, index) => (
                  <li key={`${item}-${index}`}>{ITEMS_BY_ID[item]?.name ?? item}</li>
                ))}
              </ul>
            ) : (
              <p className="muted">无</p>
            )}
            <h3>军资结余</h3>
            <p>
              本战获得 <strong>{result?.gold ?? 0}</strong> 金，现有 <strong>{campaign.state.gold}</strong> 金。
            </p>
            <h3>麾下阵容</h3>
            <div className="recruit-portraits">
              {campaign.roster.map((u) => (
                <div key={u.defId} className="recruit-chip">
                  <img src={portraitUrlByDefId(u.defId, 'cao')} alt={UNITS_BY_ID[u.defId]?.name ?? u.name} />
                  <span>{u.name} Lv{u.level}</span>
                </div>
              ))}
            </div>
          </section>
          <section>
            <h3>曹操的野心</h3>
            <p>
              {ambition} / 100 · <strong>{band}</strong>
            </p>
            <p className="muted">
              野心 ≤15 → 蓝线（魔王孔明）；16–84 → 金线（曹丕称帝，史实）；≥85 →
              红线（曹操称帝）。
            </p>
            <h3>后续章节预告</h3>
            <ul>
              <li>第二章·群雄割据（濮阳之战、宛城之战、吕布包围战）</li>
              <li>单挑演出与宝物图鉴系统</li>
              <li>三线分歧全战役与结局</li>
            </ul>
          </section>
        </div>

        <div className="end-actions">
          <button type="button" className="menu-button primary" onClick={onRestart}>
            再战一局
          </button>
          <button type="button" className="menu-button" onClick={onTitle}>
            返回标题
          </button>
        </div>
      </div>
    </div>
  );
}
