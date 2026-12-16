interface HelpModalProps {
  onClose: () => void;
}

export function HelpModal({ onClose }: HelpModalProps) {
  return (
    <div className="modal-backdrop" onClick={onClose} role="presentation">
      <div className="modal" onClick={(event) => event.stopPropagation()}>
        <h2>操作与系统说明</h2>
        <h3>操作</h3>
        <ul>
          <li>左键点击我方单位：选中，<strong>自动显示蓝色移动范围</strong>；点击蓝色格子直接移动（只走上下左右）。</li>
          <li>移动动画播放完、行动菜单出现后，才能攻击/施法；AI 也是先走完再出招。</li>
          <li>「攻击」后点击红色范围内的敌人；移动过也可攻击。</li>
          <li>「策略」后点击紫色范围内的目标；自身增益类策略直接施放。</li>
          <li>右键或「取消」：退出当前操作模式。</li>
          <li>「结束回合」：我方全体行动完毕后进入敌方回合。</li>
          <li>战前「出战准备」选择编成武将；战后「封赏」页领取战利品与金币；「整备」中可买卖装备、装备/卸下、用印绶转职、吃果子提升能力。</li>
          <li>友军与敌军会逐个单位行动：友军先、敌军后，每个单位之间有短暂演出间隔。</li>
          <li>鼠标悬停单位可查看名称/HP；攻击模式下悬停敌人会显示命中率、伤害区间与反击预估。</li>
          <li>我方=蓝色实线底座+「我」，友军=绿色虚线+「友」，敌军=金色+「敌」。</li>
        </ul>
        <h3>已实现的原版机制</h3>
        <ul>
          <li>阵营回合制、无 ZOC、8 方向移动/攻击（4 方向兵种受限制）。</li>
          <li>地形双向乘算攻防；雨雪禁火系；森林/山地/水中各类兵种适性。</li>
          <li>非对称兵种相克：步兵克弓兵 ×1.5、步兵打骑兵 ×0.6、弓兵克骑兵 ×1.5。</li>
          <li>命中/暴击/连击分段函数；反击 80%；玉玺必暴击、黄金铠防暴击、连环铠防连击。</li>
          <li>15/30 级印绶转职（本关暂未开放）、等级上限 50、S/A/B/C 成长与阈值降级。</li>
          <li>装备成长与卖装备换果子（框架已实现，商店/整备界面后续补充）。</li>
          <li>策略命中/伤害系数、四神宝玉天气条件、状态异常（毒/混乱/麻痹/禁咒）。</li>
          <li>野心值（红蓝条）与三结局阈值；本 Demo 仅有开场选择影响野心。</li>
          <li>战斗中可反复存档/读档是原版特性；本 Demo 提供进度存档（localStorage）。</li>
        </ul>
        <h3>说明</h3>
        <p>
          本作是同人复刻研究项目：美术为程序生成，剧本为原创重述，数值尽量
          1:1 参考 1998 年 Windows 原版。原版图像、音乐与文本版权归 KOEI TECMO 所有。
        </p>
        <div className="modal-actions">
          <button onClick={onClose}>关闭</button>
        </div>
      </div>
    </div>
  );
}
