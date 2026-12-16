import { sfx } from '../render/audio';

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
        className="title-keyart"
        src={`${import.meta.env.BASE_URL}assets/title-keyart.jpg`}
        alt=""
        aria-hidden="true"
        fetchPriority="high"
      />
      <div className="title-scrim" aria-hidden="true" />
      <div className="title-content">
        <div className="title-seal" aria-hidden="true">
          魏武
        </div>
        <p className="title-kicker">SANGOKUSHI SŌSŌDEN · HD REMAKE</p>
        <h1 className="title-main">三國志曹操傳</h1>
        <p className="title-sub">第一章 · 霸王诞生（六关战役）</p>
        <div className="title-divider" />
        <div className="title-menu">
          <button
            type="button"
            className="menu-button primary"
            onClick={() => {
              sfx.select();
              onStart();
            }}
          >
            开始新征程
          </button>
          <button
            type="button"
            className="menu-button"
            onClick={() => {
              sfx.select();
              onContinue();
            }}
            disabled={!hasSave}
          >
            继续征战{hasSave ? '' : '（无存档）'}
          </button>
          <button
            type="button"
            className="menu-button"
            onClick={() => {
              sfx.click();
              onHelp();
            }}
          >
            操作与系统说明
          </button>
        </div>
        <p className="title-note">
          原创重绘美术 · 忠实复刻战棋核心 · 数值参考 1998 原版
        </p>
      </div>
    </div>
  );
}
