import { useEffect, useRef } from 'react';

interface HelpModalProps {
  onClose: () => void;
}

export function HelpModal({ onClose }: HelpModalProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (!dialog.open) {
      dialog.showModal();
    }

    const handleClose = () => {
      dialog.returnValue = '';
      onClose();
    };
    dialog.addEventListener('close', handleClose);

    // Progressive enhancement fallback for browsers without native closedby="any"
    let pressedOutside = false;
    const isOutside = (event: PointerEvent) => {
      const r = dialog.getBoundingClientRect();
      return (
        event.clientX < r.left ||
        event.clientX > r.right ||
        event.clientY < r.top ||
        event.clientY > r.bottom
      );
    };
    const onPointerDown = (event: PointerEvent) => {
      pressedOutside = isOutside(event);
    };
    const onPointerUp = (event: PointerEvent) => {
      if (pressedOutside && isOutside(event)) {
        dialog.close();
      }
    };
    const hasClosedBy = 'closedBy' in HTMLDialogElement.prototype;
    if (!hasClosedBy) {
      dialog.addEventListener('pointerdown', onPointerDown);
      dialog.addEventListener('pointerup', onPointerUp);
    }

    return () => {
      dialog.removeEventListener('close', handleClose);
      if (!hasClosedBy) {
        dialog.removeEventListener('pointerdown', onPointerDown);
        dialog.removeEventListener('pointerup', onPointerUp);
      }
    };
  }, [onClose]);

  return (
    <dialog
      ref={dialogRef}
      className="modal-dialog"
      aria-labelledby="help-dialog-title"
      {...({ closedby: 'any' } as Record<string, string>)}
    >
      <h1 id="help-dialog-title">操作与战棋系统说明</h1>

      <h2>基础操作与快捷键</h2>
      <ul>
        <li>
          <strong>选中与移动：</strong>点击我军武将自动显示蓝色移动范围与金色行军路径箭头；移动后可直接点击红框敌人发动攻击，或使用身旁的悬浮指令菜单。
        </li>
        <li>
          <strong>撤回移动（Esc / 右键）：</strong>移动后、尚未攻击或待机前，按 <kbd>Esc</kbd>、右键或点「撤回移动」可立即回到原位重新布阵。
        </li>
        <li>
          <strong>战前预测与范围预览：</strong>悬停攻击目标显示双人立绘战前预测卡（命中、伤害、会心、克制、反击与击破提示）；施放策略时悬停目标实时预览 AoE 影响范围。
        </li>
        <li>
          <strong>战术工具栏：</strong><kbd>Tab</kbd> 切换下一名待行动武将 · <kbd>E</kbd> 显示敌军威胁范围 · <kbd>G</kbd> 开关网格 · <kbd>M</kbd> 开关音效 · 顶部可切换 1× / 2× / 快进速度。
        </li>
        <li>
          <strong>战前与战后：</strong>在「出战准备」可预览战场小地图并调整编成；在「军备整备」可买卖装备、穿戴卸下、印绶转职、使用能力果子。
        </li>
      </ul>

      <h2>核心原版机制</h2>
      <ul>
        <li>阵营回合制（我军 → 友军 → 敌军）、无 ZOC、4/8 方向攻击与反击（80% 威力）。</li>
        <li>地形攻防乘算与兵种适性（平原/草原/树林/山地/浅滩/大河/城内/兵营/关隘/宝物库）。</li>
        <li>非对称兵种相克：步兵克弓兵 ×1.5、步兵打骑兵 ×0.6、弓兵克骑兵 ×1.5。</li>
        <li>命中、会心、连击分段公式；雨雪禁火系策略；状态异常（毒/混乱/麻痹/禁咒）。</li>
        <li>15/30 级印绶转职、S/A/B/C 成长与 90/70/50 能力果子跨档、野心值三线分歧。</li>
      </ul>

      <h2>关于本作</h2>
      <p>
        本作是《三國志曹操傳》（1998）同人复刻项目：立绘、战场地形与人物美术均为原创绘制，剧本原创重述，核心数值尽量对齐原版。
      </p>

      <form method="dialog" className="modal-actions">
        <button type="submit" autoFocus>
          关闭
        </button>
      </form>
    </dialog>
  );
}
