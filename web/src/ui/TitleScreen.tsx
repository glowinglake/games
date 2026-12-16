interface TitleScreenProps {
  hasSave: boolean;
  onStart: () => void;
  onContinue: () => void;
  onHelp: () => void;
}

export function TitleScreen({ hasSave, onStart, onContinue, onHelp }: TitleScreenProps) {
  return (
    <div className="title-screen">
      <img
        className="title-bg"
        src={`${import.meta.env.BASE_URL}assets/preview-battlefield.png`}
        alt=""
        aria-hidden="true"
      />
      <div className="title-ink" aria-hidden="true" />
      <div className="title-content">
        <p className="title-kicker">SANGOKUSHI SŌSŌDEN · REMAKE</p>
        <h1 className="title-main">三国志曹操传</h1>
        <p className="title-sub">复刻版 · 第一关「颍川之战」</p>
        <div className="title-divider" />
        <div className="title-menu">
          <button className="menu-button primary" onClick={onStart}>
            开始新游戏
          </button>
          <button className="menu-button" onClick={onContinue} disabled={!hasSave}>
            继续游戏{hasSave ? '' : '（无存档）'}
          </button>
          <button className="menu-button" onClick={onHelp}>
            操作与系统说明
          </button>
        </div>
        <p className="title-note">
          同人复刻 · 自制美术 · 原创重述剧本 · 数值参考原版 1998
        </p>
      </div>
    </div>
  );
}
